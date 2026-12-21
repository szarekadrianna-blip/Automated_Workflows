"""Translate query results into fields in the editable one page LaTeX template."""

import re
import subprocess
from datetime import date

from project import ROOT

TEMPLATE = ROOT / "templates" / "report.tex"


def escape(s):
    replacements = {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "²": r"\textsuperscript{2}",
        ">": r"\textgreater{}",
        "<": r"\textless{}",
    }
    return "".join(replacements.get(ch, ch) for ch in str(s))


def percent(v, n=1):
    if v is None:
        return "--"
    if 0 < 100 * v < 10 ** (-n):
        return "<" + f"{10 ** (-n):.{n}f}%"
    if v < 1 and round(100 * v, n) == 100:
        return ">" + f"{100 - 10 ** (-n):.{n}f}%"
    return f"{100 * v:.{n}f}%"


def ratio(a, b):
    return f"{a} / {b}"


def short(iso):
    return date.fromisoformat(iso).strftime("%d %b")


def details(d):
    s, p, rows = d["summary"], d["policy"], d["rows"]
    mode = d["cadence"]
    best = max(
        (r for r in rows if r["fraction"] is not None), key=lambda r: r["fraction"], default=None
    )
    peak = (
        "No accepted scene supports an estimate."
        if best is None
        else f"The largest accepted share was {percent(best['fraction'], 2)} on {short(best['day'])} "
        f"({best['area_km2']:.4f} km² of {best['usable_km2']:.4f} km² observed)."
    )
    total = ("Verified / listed", ratio(s["verified"], s["expected"]))
    used = ("Accepted scenes", str(s["accepted"]))
    gap = ("Longest gap", f"{s['longest_gap']} days")
    flags = ("Signals / accepted", ratio(s["signals"], s["accepted"]))
    fresh = ("Days current", ratio(s["current_days"], s["days"]))
    if mode == "weekly":
        title = "Which observation can we use?"
        stats = [
            total,
            used,
            ("Held for QC", s["rejected"] + s["review"]),
            ("Missing outputs", s["unavailable"]),
        ]
        chart = "What did the sensor see?"
        caption = "Each map covers the same site, north up. The usable mask includes the reflectance checks. Cloud includes medium and high probability classes."
        heading = "Acquisition decisions"
        head = [
            "Date",
            "Sensor",
            "Usable pixels",
            "Coverage",
            "QC result",
            "Candidate share",
            "QC ID",
        ]
        body = [
            [
                short(r["day"]),
                r["item_id"][:3],
                f"{r['valid_pixels']:,}" if r["valid_pixels"] is not None else "--",
                percent(r["coverage"], 2),
                r["state"].replace("_", " ").title(),
                percent(r["fraction"], 2),
                r["assessment_id"] if r["state"] != "withheld" else "--",
            ]
            for r in rows[:5]
        ]
        held = [
            r
            for r in rows
            if r["state"] == "rejected"
            and r["valid_pixels"]
            and r["coverage"] < p["science"]["minimum_valid_fraction"]
        ]
        if held:
            r = min(held, key=lambda x: x["coverage"])
            raw = r["diagnostic_pixels"] / r["valid_pixels"]
            note = (
                f"On {short(r['day'])}, {r['diagnostic_pixels']:,} of {r['valid_pixels']:,} usable pixels exceeded the index threshold "
                f"({percent(raw, 1)}). Only {percent(r['coverage'], 2)} of the site was usable. Withhold this estimate. "
                "A dash means no estimate was released."
            )
        else:
            note = (
                peak
                + " A dash means no estimate was released. QC ID links to the recorded assessment in SQLite."
            )
        if len(rows) > 5:
            note = "First five scenes shown. See the CSV for all acquisitions. " + note
    elif mode == "monthly":
        title = "What limited coverage this month?"
        stats = [
            total,
            ("Accepted / listed", ratio(s["accepted"], s["expected"])),
            ("Mean coverage", percent(s["mean_coverage"])),
            gap,
        ]
        chart = "Usable fraction of the study area"
        caption = "Each bar represents one acquisition. A mark at zero can mean that the entire site was masked. The dashed line shows the minimum coverage for release."
        heading = "Where observations were lost"
        head = ["Result or main loss", "Scenes", "Mean coverage", "Usable pixels", "Site pixels"]
        body = [
            [
                x["cause"],
                x["scenes"],
                percent(x["mean_coverage"], 2),
                f"{x['valid_pixels']:,}" if x["valid_pixels"] is not None else "--",
                f"{x['total_pixels']:,}" if x["total_pixels"] is not None else "--",
            ]
            for x in d["breakdown"]
        ]
        note = (
            "Pixel counts sum across scenes. Each rejected scene is grouped by its largest source of lost pixels. "
            f"The record was current on {s['current_days']} of {s['days']} days. " + peak
        )
    elif mode == "quarterly":
        title = "How often could we update the record?"
        met = sum(x["target_met"] for x in d["months"])
        stats = [("Months on target", ratio(met, 3)), fresh, gap, flags]
        chart = "Candidate share on accepted acquisitions"
        caption = "Crosses below zero mark dates with no released estimate. The gaps between acquisitions are unobserved. A signal is a reason to inspect the image."
        heading = "Sampling by month"
        head = ["Month", "Listed", "Verified", "Accepted", "Usable dates", "Peak share", "Signals"]
        body = [
            [
                date.fromisoformat(x["month"]).strftime("%B"),
                x["expected"],
                x["verified"],
                x["accepted"],
                x["usable_dates"],
                percent(x["peak_fraction"]),
                x["signals"],
            ]
            for x in d["breakdown"]
        ]
        note = (
            f"The trial target is at least {p['minimum_monthly_accepts']} distinct accepted dates per month. "
            f"The longest gap counts consecutive days without a new accepted scene, including the edges of the quarter. "
            + peak
        )
    else:
        title = "When did the monitor lose coverage?"
        stats = [total, ("Accepted / listed", ratio(s["accepted"], s["expected"])), fresh, gap]
        chart = "Scene counts by month"
        caption = (
            "Each column counts catalogue items. Held scenes have verified files but failed a quality rule or need review. "
            f"{s['accepted']} accepted scenes represent {s['usable_dates']} distinct dates."
        )
        heading = "Seasonal acceptance compared with the previous year"
        prev = d["previous"]
        head = ["Quarter", "Listed", "Accepted", "Acceptance", "Prior year", "Signals"]
        body = [
            [
                f"Q{i}",
                x["expected"],
                x["accepted"],
                percent(x["accepted"] / x["expected"] if x["expected"] else None),
                percent(
                    x["previous_accepted"] / x["previous_expected"]
                    if prev and x["previous_expected"]
                    else None
                ),
                x["signals"],
            ]
            for i, x in enumerate(d["breakdown"], 1)
        ]
        compare = (
            f"Last year, {prev['accepted']} of {prev['expected']} scenes passed."
            if prev
            else "A complete prior year inventory is unavailable."
        )
        note = (
            f"{compare} At daily close, {s['current_days']} days were current, {s['stale_days']} were stale and "
            f"{s['unknown_days']} had no earlier accepted result. {s['signals']} accepted scenes met the signal rule. "
            "Check the number of usable dates before comparing seasons."
        )
    if not body:
        body = [["No acquisitions"] + ["--"] * (len(head) - 1)]
    return title, stats, chart, caption, heading, head, body, note


def fields(d):
    s, p, latest = d["summary"], d["policy"], d["latest"]
    title, stats, chart, caption, heading, head, body, note = details(d)
    current = latest and latest["age_days"] <= p["freshness_days"]
    age = (
        f"Last accepted {latest['day']}   /   Age {latest['age_days']} d"
        if latest
        else "No accepted observation through period close"
    )
    if not d["complete_inventory"]:
        action = "Check discovery and load the missing inventory before interpreting this period."
    elif s["unavailable"]:
        action = "Check the missing items in the CSV and inspect their attempt logs before publishing an update."
    elif not s["expected"]:
        action = "Check acquisition scheduling and discovery. An empty inventory gives no evidence about bloom conditions."
    elif not latest:
        action = "Withhold the estimate until an acquisition passes QC. Check masking and data availability."
    elif not current:
        action = "Keep the last result dated and mark it stale. Inspect recent coverage and discovery before using it as a current estimate."
    elif not s["accepted"]:
        action = "Keep the last accepted result with its original date. None of the new scenes passed QC."
    elif d["cadence"] == "weekly":
        action = (
            f"Keep the {short(latest['day'])} estimate. The candidate area was {latest['area_km2']:.4f} km² "
            f"across {latest['usable_km2']:.4f} km² of usable water. "
            + (
                "Inspect the signal against independent evidence."
                if latest["fraction"] >= p["candidate_fraction"]
                else "Wait for another accepted scene to update it."
            )
        )
    elif d["cadence"] == "monthly":
        action = (
            f"Of {s['verified']} verified scenes, {s['rejected']} failed the release rules. "
            + (f"{s['review']} need review. " if s["review"] else "")
            + "Inspect the dominant loss before changing the coverage threshold."
        )
    elif d["cadence"] == "quarterly":
        action = (
            f"{s['signals']} of {s['accepted']} accepted scenes met the signal rule. "
            "Inspect the candidate dates alongside the gaps before inferring how long elevated values persisted."
        )
    else:
        action = "Use the quarterly acceptance rates to identify seasons that need a second source of observations."
    if d["withheld"]:
        action = "Replay only. One observation was withheld from the report. " + (
            "The previous estimate is stale. Check the missing input before publishing."
            if latest and not current
            else "Check the last accepted date before publishing."
        )
    rules = (
        f"Require at least {100 * p['science']['minimum_valid_fraction']:g}% usable coverage. A result stays current for up to "
        f"{p['freshness_days']} days. A candidate is a usable water pixel with NDCI > {d['settings']['product']['parameters']['threshold']:g}. "
        f"A signal requires at least {100 * p['candidate_fraction']:g}% candidates among usable pixels in an accepted scene. "
        "These trial rules cannot confirm a bloom or its toxicity."
    )
    vals = dict(
        CADENCE=d["cadence"].upper(),
        DATES=f"{d['start']}  to  {d['end']}",
        TITLE=title,
        MODE="Missing data replay" if d["withheld"] else "Bloom screening",
        COLOR="sea" if d["status"].startswith("Current") else "warn",
        STATUS=d["status"],
        AGE=age,
        DECISION=action,
        CHARTTITLE=chart,
        CAPTION=caption,
        TABLETITLE=heading,
        NOTE=note,
        RULES=rules,
        CREDIT="Contains modified Copernicus Sentinel data "
        + ", ".join(str(i["year"]) for i in d["inventories"])
        + " via Earth Search. Dates use UTC.",
        FOOTER=f"AGH   /   Automated Workflows    /    Series {d['series'][:8]}   /   Policy {d['policy_id'][:8]}   /   Generated {d['generated_at'][:16].replace('T', ' ')} UTC",
    )
    vals = {k: escape(v) for k, v in vals.items()}
    vals["STATS"] = r"\hfill".join(r"\stat{" + escape(a) + "}{" + escape(b) + "}" for a, b in stats)
    vals["COLS"] = "l" + "r" * (len(head) - 1)

    def line(fields):
        return " & ".join(escape(v if v is not None else "--") for v in fields) + r" \\"

    vals["TABLE"] = line(head) + "\n" + r"\midrule" + "\n" + "\n".join(line(row) for row in body)
    vals["QUERY"] = r"\\".join(escape(line) for line in d["example_sql"].splitlines())
    return vals


def latex(d):
    values = fields(d)
    return re.sub(
        r"@@([A-Z]+)@@", lambda m: values[m.group(1)], TEMPLATE.read_text(encoding="utf-8")
    )


def compile_pdf(folder, engine):
    args = {
        "tectonic": ["tectonic", "--untrusted", "report.tex"],
        "pdflatex": [
            "pdflatex",
            "-no-shell-escape",
            "-interaction=nonstopmode",
            "-halt-on-error",
            "report.tex",
        ],
    }
    run = subprocess.run(
        args[engine],
        cwd=folder,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
        check=False,
    )
    (folder / "build.log").write_text(run.stdout, encoding="utf-8")
    if run.returncode or not (folder / "report.pdf").is_file():
        raise RuntimeError(f"LaTeX failed in {folder}. See build.log.\n" + run.stdout[-900:])
    for name in ("report.aux", "report.log"):
        (folder / name).unlink(missing_ok=True)
