"""Read only B04, B05 and SCL windows for one Lake Erie site. No cloud prefilter."""

import argparse
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

from eo_processing import acquisition as ac
from eo_processing.common import file_hash, now, read_json, safe_name, write_json

ROOT = Path(__file__).resolve().parent
SITE = read_json(ROOT / "config/site.json")
BANDS = ["red", "rededge1", "scl"]


def discover(year):
    if not 2017 <= year <= 2100:
        raise ValueError("Choose a Sentinel-2 year")
    query = dict(
        collections=ac.COLLECTION,
        bbox=",".join(map(str, SITE["bbox"])),
        datetime=f"{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z",
        limit=500,
    )
    url = ac.ENDPOINT + "/search?" + urlencode(query)
    features, seen = {}, set()
    matched = None
    while url:
        if url in seen or not url.startswith(ac.ENDPOINT + "/search?"):
            raise ValueError("Invalid or repeated STAC pagination link")
        seen.add(url)
        page = ac.get_json(url)
        if matched is None:
            matched = page.get("numberMatched")
        features.update({i["id"]: i for i in page["features"]})
        if len(features) == matched:
            break
        url = next((l["href"] for l in page["links"] if l["rel"] == "next"), None)
    if matched is not None and matched != len(features):
        raise ValueError("Incomplete inventory. Retry discovery.")
    items = {
        safe_name(f["id"]): f
        for f in features.values()
        if f["collection"] == ac.COLLECTION and f["properties"]["grid:code"] == SITE["tile"]
    }
    if not items:
        raise RuntimeError("Search returned no matches. Check tile, dates and service.")
    listing = sorted(items.values(), key=lambda i: i["properties"]["datetime"])
    inventory = {
        "retrieved": now(),
        "query": query,
        "site": SITE,
        "items": [
            {"item_id": i["id"], "acquired_at": i["properties"]["datetime"]} for i in listing
        ],
    }
    return listing, inventory


def download(item):
    key = safe_name(item["id"])
    dest = ROOT / "data" / key
    if dest.exists():
        return key, "cached"
    # Isolate each acquisition. A failed transfer cannot publish a partial input.
    for attempt in range(3):
        try:
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                folder = Path(tmp) / "bundle"
                folder.mkdir()
                write_json(folder / "item.json", item)
                member = dict(member_id=key, item_file="item.json", aoi_name=SITE["name"], bands={})
                transfers = []
                for role in BANDS:
                    plan = ac.make_plan(item, role, SITE["bbox"])
                    session = ac.RangeSession(
                        plan["source_url"], byte_budget=ac.MAX_BYTES_PER_ASSET
                    )
                    path = folder / (role + ".tif")
                    ac.write_window(plan, path, session)
                    member["bands"][role] = dict(
                        file=path.name,
                        plan=plan,
                        sha256=file_hash(path),
                        size_bytes=path.stat().st_size,
                    )
                    transfers.append(
                        dict(
                            item_id=key,
                            band=role,
                            network_bytes=session.network_bytes,
                            range_requests=session.requests,
                            etag=session.etag,
                        )
                    )
                write_json(
                    folder / "manifest.json",
                    dict(
                        schema_version=2,
                        endpoint=ac.ENDPOINT,
                        collection=ac.COLLECTION,
                        downloaded_at=now(),
                        source="Earth Search C1 HTTPS ranges",
                        complete=True,
                        members=[member],
                        transfers=transfers,
                    ),
                )
                folder.rename(dest)
            return key, "saved"
        except Exception as exc:
            if attempt == 2:
                return key, f"ERROR {exc}"
            time.sleep(2**attempt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=3)
    args = parser.parse_args()
    items, inventory = discover(args.year)
    target = ROOT / "data" / f"inventory_{args.year}.json"
    # A growing inventory retains old expectations. Never silently drop missing items.
    if target.exists():
        old = read_json(target)
        if old["site"] != SITE or any(x not in inventory["items"] for x in old["items"]):
            raise SystemExit("Previous inventory changed or shrank. Compare a fresh copy first.")
        if old["items"] != inventory["items"]:
            write_json(target.with_suffix(".previous.json"), old)
    write_json(target, inventory)
    errors = 0
    with ProcessPoolExecutor(args.workers) as pool:
        for key, status in pool.map(download, items):
            print(key, status, flush=True)
            errors += status.startswith("ERROR")
    if errors:
        raise SystemExit(
            f"{errors} input failures. Run again to resume. QC will show missing inputs."
        )


if __name__ == "__main__":
    main()
