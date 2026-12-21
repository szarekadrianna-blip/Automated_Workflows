"""Run the QC queries for one reporting period.

    python run_query.py weekly
    python run_query.py monthly --date 2025-08-26
    python run_query.py yearly --file queries/my_yearly.sql

Each .sql file may hold one or more queries separated by semicolons.
A comment line starting with "-- Q" is printed as the heading of the next result.
Only the Python standard library is needed.
"""
import argparse
import sqlite3
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The trial rules from PRODUCT.md. Change them here, not inside the SQL.
SIGNAL = 0.10  # a signal needs at least 10% candidate pixels in an accepted scene
FRESH = 10     # an accepted result stays current for up to 10 days


def period(cadence, day):
    """Return the half open UTC period [start, stop) that contains day."""
    if cadence == "weekly":
        start = day - timedelta(days=day.weekday())  # Monday
        return start, start + timedelta(days=7)
    if cadence == "monthly":
        start = day.replace(day=1)
    elif cadence == "quarterly":
        start = date(day.year, 3 * ((day.month - 1) // 3) + 1, 1)
    else:
        start = date(day.year, 1, 1)
    months = {"monthly": 1, "quarterly": 3, "yearly": 12}[cadence]
    m = start.month - 1 + months
    return start, date(start.year + m // 12, m % 12 + 1, 1)


def show(cursor):
    names = [d[0] for d in cursor.description]
    rows = [["" if v is None else str(v) for v in r] for r in cursor.fetchall()]
    widths = [max(len(x) for x in col) for col in zip(names, *rows)]
    print("  ".join(n.ljust(w) for n, w in zip(names, widths)))
    print("  ".join("-" * w for w in widths))
    for r in rows:
        print("  ".join(v.ljust(w) for v, w in zip(r, widths)))
    if not rows:
        print("(no rows)")
    print()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cadence", choices=["weekly", "monthly", "quarterly", "yearly"])
    parser.add_argument("--date", default="2025-08-11", help="any UTC day inside the period (default 2025-08-11)")
    parser.add_argument("--file", help="SQL file to run instead of queries/<cadence>.sql")
    args = parser.parse_args()

    start, stop = period(args.cadence, date.fromisoformat(args.date))
    params = {"start": start.isoformat(), "stop": stop.isoformat(), "signal": SIGNAL, "fresh": FRESH}
    sql_file = Path(args.file) if args.file else HERE / "queries" / f"{args.cadence}.sql"
    text = sql_file.read_text(encoding="utf-8")

    print(f"{args.cadence.capitalize()} period {start} through {stop - timedelta(days=1)} (UTC)\n")
    # Read only, so a typo in the path cannot create a new empty database.
    db = sqlite3.connect((HERE / "qc.sqlite").as_uri() + "?mode=ro", uri=True)
    try:
        for chunk in text.split(";"):
            lines = chunk.strip().splitlines()
            titles = [x[2:].strip() for x in lines if x.startswith("-- Q")]
            body = "\n".join(x for x in lines if not x.lstrip().startswith("--")).strip()
            if not body:
                continue
            print(titles[0] if titles else "Result")
            show(db.execute(body, {k: v for k, v in params.items() if f":{k}" in body}))
    finally:
        db.close()


if __name__ == "__main__":
    main()
