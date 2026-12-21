"""Produce the optical time series with the course engine. Run routine_qc.py separately."""

import argparse
import uuid
from datetime import datetime

from eo_processing import database as db
from eo_processing import planning, runner
from eo_processing.acquisition import make_plan
from eo_processing.common import canonical, now, read_json, safe_name, write_json
from project import DATABASE, PRODUCT, ROOT, SERIES, SETTINGS, SITE, SQL, WORK


def process(year):
    inventory = read_json(ROOT / "data" / f"inventory_{year}.json")
    if inventory["site"] != SITE:
        raise ValueError("Inventory and AOI differ. Start in a separate folder for a new site.")
    if not inventory["items"]:
        raise ValueError("An empty inventory needs discovery review.")
    folder = WORK / f"{year}-{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True)
    jobs, expected = [], []
    for item in inventory["items"]:
        key, stamp = safe_name(item["item_id"]), item["acquired_at"]
        if datetime.fromisoformat(stamp).year != year:
            raise ValueError("An inventory row is in the wrong year")
        bundle = ROOT / "data" / key
        issue = None
        try:
            # Offsite discovery and local registration are separate. Missing files stay visible.
            meta = read_json(bundle / "item.json")
            m = read_json(bundle / "manifest.json")["members"]
            if (
                meta["id"] != key
                or meta["properties"]["datetime"] != stamp
                or meta["collection"] != "sentinel-2-c1-l2a"
                or len(m) != 1
                or m[0]["member_id"] != key
                or m[0]["item_file"] != "item.json"
                or set(m[0]["bands"]) != {"red", "rededge1", "scl"}
            ):
                raise ValueError("Bundle identity differs from inventory")
            for role, entry in m[0]["bands"].items():
                if make_plan(meta, role, SITE["bbox"]) != entry["plan"]:
                    raise ValueError("Band plan does not match STAC metadata")
            db.register_bundle(DATABASE, bundle)
        except (OSError, KeyError, ValueError, IndexError) as exc:
            issue = f"{type(exc).__name__} while registering {key}: {exc}"
            print(issue)
        else:
            jobs.append(
                dict(
                    member_id=key,
                    item_id=key,
                    aoi_bbox=SITE["bbox"],
                    plugin="../../ndci.py",
                    **PRODUCT,
                )
            )
        expected.append((key, stamp, issue))

    batch, manifest = None, folder / "batch.json"
    if jobs:
        config = dict(
            database="../catalogue.sqlite", workspace="../products", max_attempts=2, jobs=jobs
        )
        write_json(folder / "jobs.json", config)
        batch = planning.freeze(folder / "jobs.json", manifest, project_root=ROOT)["batch_id"]

    # Publish the full inventory before executing. A stopped run will show unfinished jobs.
    with db.writer_lock(DATABASE), db.connect(DATABASE) as c, c:
        seq = c.execute(
            """INSERT INTO bloom_runs(series,year,created_at,settings_json,
            inventory_json,batch_id,manifest_path) VALUES (?,?,?,?,?,?,?)""",
            (
                SERIES,
                year,
                now(),
                canonical(SETTINGS),
                canonical(inventory),
                batch,
                manifest.relative_to(ROOT).as_posix() if batch else None,
            ),
        ).lastrowid
        c.executemany("INSERT INTO bloom_expected VALUES (?,?,?,?)", [(seq, *v) for v in expected])
    result = runner.run(manifest) if jobs else None
    n = sum(row["state"] == "complete" for row in result["members"]) if result else 0
    print(
        f"{year} | {len(expected)} catalogued | {len(jobs)} planned | {n} verified | "
        f"{len(result['launched_attempts']) if result else 0} new attempts"
    )
    if batch:
        print("Manifest", manifest.relative_to(ROOT))
    return n == len(expected) and bool(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", type=int, nargs="+", help="Default: all local inventories")
    args = parser.parse_args()
    years = args.years or sorted(
        int(p.stem[-4:]) for p in (ROOT / "data").glob("inventory_????.json")
    )
    if not years:
        raise SystemExit("No inventory found. Use fetch_inputs.py first.")
    if not DATABASE.exists():
        db.initialize(DATABASE, project_root=ROOT)
    with db.writer_lock(DATABASE), db.connect(DATABASE) as c:
        c.executescript((SQL / "schema.sql").read_text(encoding="utf-8"))
    results = [process(year) for year in years]
    if not all(results):
        raise SystemExit("Some products are unavailable. Run routine_qc.py to account for them.")
    print("Run python routine_qc.py --examples")


if __name__ == "__main__":
    main()
