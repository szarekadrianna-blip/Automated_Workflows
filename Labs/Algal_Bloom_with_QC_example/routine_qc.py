"""Generate dated reports using real inventory records, verified outputs and SQL."""

import argparse
import csv
import shutil
import sqlite3
import tempfile
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from eo_processing.common import digest, file_hash, read_json, write_json
from evidence import bounds, last_closed, policy, report_data, snapshot, statement
from figures import draw, science_figure
from project import ROOT, SQL
from render import TEMPLATE, compile_pdf, latex

CADENCES = ("weekly", "monthly", "quarterly", "yearly")
EXAMPLE = date(2025, 8, 11)
REPORTS = ROOT / "reports"


def engine_for(option):
    if option == "none":
        return None
    if option == "auto":
        return next((e for e in ("tectonic", "pdflatex") if shutil.which(e)), None)
    if not shutil.which(option):
        raise SystemExit(f"Cannot find {option}. Use --engine none to export LaTeX source only.")
    return option


def make_sqlite(folder, columns, history, d):
    # A lightweight teaching copy: every selected observation up to close. No future rows.
    dest = sqlite3.connect(folder / "qc.sqlite")
    try:
        # Column names come only from the fixed query, never from scene metadata.
        names = ",".join('"' + x.replace('"', '""') + '"' for x in columns)
        dest.execute(f"CREATE TABLE observations ({names})")
        dest.executemany(
            "INSERT INTO observations VALUES (" + ",".join("?" for _ in columns) + ")", history
        )
        dest.execute("CREATE INDEX by_day ON observations(day,state)")
        dest.execute(
            "CREATE TABLE report_settings (start TEXT, stop TEXT, policy_id TEXT, series TEXT)"
        )
        dest.execute(
            "INSERT INTO report_settings VALUES(?,?,?,?)",
            (d["start"], d["stop"], d["policy_id"], d["series"]),
        )
        dest.commit()
        dest.execute(d["example_sql"]).fetchall()
        if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Snapshot integrity failed")
    finally:
        dest.close()


def publish(c, d, engine):
    cadence = d["cadence"]
    d["policy_id"] = digest([d["policy_version"], d["policy"]])
    # Literal substitution here is for the printable query only, using parsed ISO dates
    # and a validated number. The operational SQL uses bound parameters throughout.
    d["example_sql"] = (
        statement("try_" + cadence)
        .strip()
        .replace(":first", "'" + d["start"] + "'")
        .replace(":last", "'" + d["end"] + "'")
        .replace(":signal", str(d["policy"]["candidate_fraction"]))
    )
    code = [*sorted(SQL.glob("*.sql")), TEMPLATE, *sorted(ROOT.glob("*.py"))]
    d["code_hashes"] = {p.relative_to(ROOT).as_posix(): file_hash(p) for p in code}
    cursor = c.execute(
        "SELECT * FROM observations WHERE day<? ORDER BY acquired_at,item_id", (d["stop"],)
    )
    fields = [x[0] for x in cursor.description]
    history = [tuple(x) for x in cursor]
    d["history_sha256"] = digest(history)
    d["engine"] = engine
    # A new policy, changed evidence or a changed template gets a new directory.
    key = digest({k: v for k, v in d.items() if k != "generated_at"})[:14]
    root = REPORTS / ("replay" if d["withheld"] else "routine") / cadence / d["start"]
    dest = root / key
    root.mkdir(exist_ok=True, parents=True)
    if dest.exists():
        receipt = read_json(dest / "checksums.json")
        if not all((dest / k).is_file() and file_hash(dest / k) == v for k, v in receipt.items()):
            raise RuntimeError(
                f"Existing report changed. Preserve and move {dest} before rebuilding."
            )
        print("Reused", dest.relative_to(ROOT))
        return dest
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp) / "build"
        folder.mkdir()
        make_sqlite(folder, fields, history, d)
        (folder / "try.sql").write_text(d["example_sql"] + "\n", encoding="utf-8")
        with (folder / "observations.csv").open("w", encoding="utf-8", newline="") as stream:
            out = csv.DictWriter(stream, fieldnames=fields)
            out.writeheader()
            out.writerows(d["rows"])
        write_json(folder / "report.json", d)
        draw(d, folder / "figure.png")
        if cadence == "yearly":
            science_figure(d, folder)
        (folder / "report.tex").write_text(latex(d), encoding="utf-8")
        if engine:
            try:
                compile_pdf(folder, engine)
            except Exception:
                failure = root / ("failed-" + uuid.uuid4().hex[:8])
                folder.rename(failure)
                print("Preserved LaTeX files in", failure)
                raise
        write_json(
            folder / "checksums.json",
            {p.name: file_hash(p) for p in folder.iterdir() if p.is_file()},
        )
        folder.rename(dest)
    print(f"{d['status']} | {dest.relative_to(ROOT)}")
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--examples", action="store_true", help="All four windows containing 11 August 2025"
    )
    mode.add_argument(
        "--due", action="store_true", help="Most recent closed period for each cadence"
    )
    mode.add_argument(
        "--period", choices=CADENCES, help="Last closed period or the one containing --date"
    )
    parser.add_argument(
        "--date", type=date.fromisoformat, help="An acquisition date inside a completed period"
    )
    parser.add_argument(
        "--as-of", type=date.fromisoformat, help="UTC scheduler date for retrospective runs"
    )
    parser.add_argument(
        "--withhold", default="", metavar="ITEM_ID", help="Omit one item in a clearly marked replay"
    )
    parser.add_argument("--policy", type=Path, default=ROOT / "config/qc.json")
    parser.add_argument(
        "--engine", choices=("auto", "pdflatex", "tectonic", "none"), default="auto"
    )
    args = parser.parse_args()
    today = datetime.now(timezone.utc).date()
    as_of = args.as_of or today
    if as_of > today:
        parser.error("--as-of cannot be in the future")
    if (args.date or args.withhold) and not args.period:
        parser.error("--date and --withhold require --period")
    if args.examples and args.as_of:
        parser.error("--examples has fixed historical dates")
    anchor = EXAMPLE if args.examples else args.date
    windows = {
        k: bounds(k, anchor) if anchor else last_closed(k, as_of)
        for k in ([args.period] if args.period else CADENCES)
    }
    if any(stop > as_of for start, stop in windows.values()):
        parser.error("Choose a completed UTC period.")
    engine = engine_for(args.engine)
    if not engine:
        print("LaTeX source, charts and data only. Install Tectonic or pdfLaTeX to compile PDFs.")
    rules = policy(args.policy)
    results = {}
    incomplete = False
    with snapshot(rules, args.withhold) as c:
        for cadence, dates in windows.items():
            d = report_data(c, cadence, dates, rules, args.withhold)
            folder = publish(c, d, engine)
            results[cadence] = dict(
                path=folder.relative_to(ROOT).as_posix(),
                status=d["status"],
                start=d["start"],
                end=d["end"],
            )
            incomplete |= not d["complete_inventory"] or d["summary"]["unavailable"] > 0
    # Keep manual examples and replays separate from the scheduler's latest pointers.
    if args.due or args.examples:
        name = (
            "examples"
            if args.examples
            else ("due-" + as_of.isoformat() if args.as_of else "latest")
        )
        index = REPORTS / (name + ".json")
        tmp = index.with_suffix("." + uuid.uuid4().hex + ".tmp")
        write_json(tmp, results)
        tmp.replace(index)
    if args.engine == "auto" and not engine:
        raise SystemExit(
            "PDF compiler missing. The .tex files were saved. Install a compiler and rerun."
        )
    if incomplete and not args.withhold:
        raise SystemExit(
            "QC written with incomplete inputs or outputs. Inspect the report and refresh discovery."
        )


if __name__ == "__main__":
    main()
