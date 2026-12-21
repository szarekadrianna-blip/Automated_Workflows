"""Call once daily after midnight UTC. Only run the cadences that close today."""

import argparse
import subprocess
import sys
from datetime import date, datetime, timezone

from evidence import last_closed
from project import ROOT


def due(today):
    result = []
    if today.weekday() == 0:
        result.append("weekly")
    if today.day == 1:
        result.append("monthly")
        if today.month in (1, 4, 7, 10):
            result.append("quarterly")
        if today.month == 1:
            result.append("yearly")
    return result


def launch(*args):
    print("Running", *args, flush=True)
    return subprocess.run([sys.executable, *args], cwd=ROOT, check=False).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Download and process before QC")
    parser.add_argument(
        "--as-of", type=date.fromisoformat, help="Local replay only. Never fetch during replay."
    )
    opts = parser.parse_args()
    now = datetime.now(timezone.utc).date()
    if opts.as_of and (opts.refresh or opts.as_of > now):
        parser.error("Use a past replay date without --refresh.")
    today = opts.as_of or now
    modes = due(today)
    if not modes:
        print(f"No calendar periods close on {today}.")
        return
    failed = []
    if opts.refresh:
        # A week may straddle 1 January. Read both years in that case.
        years = set()
        from datetime import timedelta

        for mode in modes:
            a, b = last_closed(mode, today)
            years.update([a.year, (b - timedelta(days=1)).year])
        for year in sorted(years):
            if launch("fetch_inputs.py", "--year", str(year)):
                failed.append(f"discovery or transfer {year}")
            if (ROOT / "data" / f"inventory_{year}.json").exists():
                if launch("run_project.py", "--years", str(year)):
                    failed.append(f"processing {year}")
    # Missing inputs and failed runs still need a QC report.
    for mode in modes:
        if launch("routine_qc.py", "--period", mode, "--as-of", today.isoformat()):
            failed.append(mode)
    if failed:
        raise SystemExit("Check the scheduler log for " + ", ".join(failed))


if __name__ == "__main__":
    main()
