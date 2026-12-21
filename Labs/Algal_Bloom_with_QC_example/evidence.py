"""Verify artifacts, append new assessments as needed, then select one row per item."""

import json
from contextlib import contextmanager
from datetime import date, timedelta

from eo_processing import database as db
from eo_processing import qc, runner
from eo_processing.common import canonical, now, read_json
from project import DATABASE, SERIES, SETTINGS, SQL


def policy(path):
    rules = read_json(path)
    if set(rules) != {"science", "freshness_days", "candidate_fraction", "minimum_monthly_accepts"}:
        raise ValueError("Use the four settings in config/qc.json")
    rules["science"] = qc.policy_for(rules["science"])
    if (
        type(rules["freshness_days"]) is not int
        or rules["freshness_days"] < 0
        or type(rules["minimum_monthly_accepts"]) is not int
        or not 1 <= rules["minimum_monthly_accepts"] <= 31
        or type(rules["candidate_fraction"]) not in (int, float)
        or not 0 < rules["candidate_fraction"] <= 1
    ):
        raise ValueError("Check freshness_days, minimum_monthly_accepts and candidate_fraction")
    return rules


def statement(name):
    return (SQL / (name + ".sql")).read_text(encoding="utf-8")


def assess_once(c, result, rules):
    # Reuse only the same producer, policy version, exact policy and metrics.
    m = result["receipt"]["metrics"]
    p = rules["science"]
    key = (result["attempt_id"], qc.POLICY_VERSION, canonical(p), canonical(m))
    old = c.execute(
        """SELECT assessment_id FROM scientific_qc_assessments
        WHERE attempt_id=? AND policy_version=? AND policy_json=? AND metrics_json=?
        ORDER BY assessment_id DESC LIMIT 1""",
        key,
    ).fetchone()
    if old:
        return old[0]
    state, reason = qc.evaluate(
        m,
        p["minimum_valid_fraction"],
        p["outside_nominal_fraction_review"],
        p["require_cloud_screening"],
    )
    return c.execute(
        """INSERT INTO scientific_qc_assessments
        (attempt_id, policy_version, policy_json, metrics_json, request_id, assessed_at, outcome, reason)
        VALUES (?,?,?,?,?,?,?,?)""",
        (*key, result["receipt"]["request_id"], now(), state, reason),
    ).lastrowid


@contextmanager
def snapshot(rules, withhold="", database=DATABASE):
    if not database.exists():
        raise FileNotFoundError("Run python run_project.py before QC.")
    with db.connect(database) as c:
        with db.writer_lock(database), c:
            if not c.execute("SELECT 1 FROM bloom_current WHERE series=?", (SERIES,)).fetchone():
                raise ValueError(
                    "No matching series. Run the project after changing site or science settings."
                )
            if (
                withhold
                and not c.execute(
                    "SELECT 1 FROM bloom_current WHERE series=? AND item_id=?", (SERIES, withhold)
                ).fetchone()
            ):
                raise ValueError("No such item for this series")
            c.execute("""CREATE TEMP TABLE verification (
                request_id TEXT PRIMARY KEY, attempt_id TEXT, assessment_id INTEGER,
                index_path TEXT, mask_path TEXT, problem TEXT)""")
            for row in c.execute(
                """SELECT * FROM bloom_current
                WHERE series=? AND request_id IS NOT NULL ORDER BY acquired_at,item_id""",
                (SERIES,),
            ):
                member = {"request_id": row["request_id"], "spec": json.loads(row["spec_json"])}
                verified, failures = runner.result_evidence(c, member)
                if verified:
                    assessment = assess_once(c, verified, rules)
                    index, mask = (
                        db.store_path(c, verified["paths"][k]) for k in ("index", "valid_mask")
                    )
                    values = (verified["attempt_id"], assessment, index, mask, None)
                else:
                    values = (None, None, None, None, failures[0]["reason"] if failures else None)
                c.execute(
                    "INSERT INTO verification VALUES (?,?,?,?,?,?)", (row["request_id"], *values)
                )
            c.execute(statement("observations"), {"series": SERIES, "withhold": withhold})
            c.execute("CREATE INDEX by_day ON observations(day,state)")
            c.execute("""CREATE TEMP TABLE inventories AS
                SELECT year,run_no,batch_id,json_extract(inventory_json,'$.retrieved') AS retrieved
                FROM bloom_runs WHERE run_no IN (SELECT DISTINCT run_no FROM observations)""")
        # No catalogue lock held while rendering PDFs. The snapshot is local to this connection.
        yield c


def bounds(cadence, d):
    """Return a half open UTC calendar interval containing d."""
    if cadence == "weekly":
        start = d - timedelta(days=d.weekday())
        return start, start + timedelta(days=7)
    n = {"monthly": 1, "quarterly": 3, "yearly": 12}[cadence]
    month = ((d.month - 1) // n) * n
    return date(d.year, month + 1, 1), date(d.year + (month + n) // 12, (month + n) % 12 + 1, 1)


def last_closed(cadence, today):
    return bounds(cadence, bounds(cadence, today)[0] - timedelta(days=1))


def report_data(c, cadence, interval, rules, withhold=""):
    start, stop = interval
    last = stop - timedelta(days=1)
    params = dict(
        start=start.isoformat(),
        stop=stop.isoformat(),
        fresh=rules["freshness_days"],
        signal=rules["candidate_fraction"],
        target=rules["minimum_monthly_accepts"],
    )

    def query(name, **changes):
        return [dict(r) for r in c.execute(statement(name), {**params, **changes})]

    summary = query("summary")[0]
    summary.update(query("continuity")[0])
    rows = query("weekly")
    latest = next(iter(query("latest")), None)
    if withhold and not any(r["item_id"] == withhold for r in rows):
        raise ValueError("Select an item inside the report window to withhold.")
    periods = [
        dict(x)
        for x in c.execute("SELECT * FROM inventories WHERE year<=? ORDER BY year", (last.year,))
    ]
    # A closed month outside the loaded inventory must never be shown as all clear.
    years = {
        i["year"]
        for i in periods
        if i["retrieved"][:10] >= min(stop, date(i["year"] + 1, 1, 1)).isoformat()
    }
    covered = all(y in years for y in range(start.year, last.year + 1))
    prior = None
    if cadence == "yearly" and start.year - 1 in years:
        prior = query("summary", start=f"{start.year - 1}-01-01", stop=params["start"])[0]
    if not covered:
        status = "Inventory incomplete"
    elif not summary["expected"]:
        status = "No scenes"
    elif summary["unavailable"]:
        status = "Missing output"
    elif not latest:
        status = "No accepted history"
    elif latest["age_days"] > params["fresh"]:
        status = "Stale"
    elif not summary["accepted"]:
        status = "Hold last result"
    elif summary["review"] or summary["rejected"]:
        status = "Current with holds"
    else:
        status = "Current"
    months = query("quarterly") if cadence in ("quarterly", "yearly") else []
    return dict(
        cadence=cadence,
        start=params["start"],
        end=last.isoformat(),
        stop=params["stop"],
        status=status,
        complete_inventory=covered,
        freshness=(
            "unknown"
            if not latest
            else "stale"
            if latest["age_days"] > params["fresh"]
            else "current"
        ),
        latest=latest,
        summary=summary,
        previous=prior,
        rows=rows,
        breakdown=query(cadence),
        months=months,
        policy=rules,
        series=SERIES,
        settings=SETTINGS,
        policy_version=qc.POLICY_VERSION,
        inventories=periods,
        withheld=withhold,
        sql_parameters=params,
        generated_at=now(),
    )
