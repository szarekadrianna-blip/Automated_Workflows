# Bring the QC back to your project

Pick one run that worked and one case where you would withhold the result. Start by asking what the user of your product would do differently after reading the report. Choose a reporting interval that fits that decision.

## Ten minutes with the example

1. Run `python starter/read_qc.py weekly`. Find the three acquisitions in `observations.csv` or run the printed query in the weekly `qc.sqlite`. Are any files missing? How many observations can you use?
2. Open the map for 16 August. Compare the count of candidate pixels with the number of usable pixels and with the full site. Explain why 80% would be misleading.
3. Open the saved replay. Explain why a display still showing 11 August would be wrong. Check the last accepted date and age.
4. Predict what happens to the quarterly signal count if you require 95% coverage. Run `python routine_qc.py --period quarterly --date 2025-08-26 --policy config/qc_strict.json` and check.
5. In `starter/summary.sql`, replace the count of accepted scenes with `count(DISTINCT CASE WHEN state = 'accepted' THEN day END)`. Run `python starter/read_qc.py yearly`. Explain the difference between 34 scenes and 33 dates.

## Choose a question for each interval

| Interval | Decision | Evidence in the example | What you could substitute |
| --- | --- | --- | --- |
| Weekly | Can I use the latest result now? | Expected items, verified files, per scene decision, last usable date, age, coverage map | Late pair, failed job, uncertainty or a missing output |
| Monthly | Why did I lose updates? | Accepted share, mean coverage, longest gap, grouped causes | Retry rate, input availability, processing time, most common failure stage |
| Quarterly | Did I sample the change often enough? | Distinct usable dates per month, days current, longest gap, candidate dates | Baseline shifts, repeated anomalies, spatial coverage, sensitivity to a threshold |
| Yearly | Are there seasons I cannot compare? | Monthly counts, quarterly acceptance versus the preceding year, stale days | Missing seasons, sensor changes, algorithm changes, annual completeness |

Use the same scientific quantity and units across dates. Show the denominator whenever a percentage is used. If a scheduled input is genuinely missing, there may be no processing attempt to join against. Start with the inventory and use a left join so the missing case survives.

## Trace the code

| Where | What to keep or change |
| --- | --- |
| `ndci.py` and `config/product.json` | The scientific calculation, B04 and B05, water mask and trial NDCI cutoff are specific to this example. Use your own product. |
| `run_project.py` and `sql/schema.sql` | The two added tables store expected items and the frozen batch for each project run. Use your planned scenes, pairs or expected updates. |
| `evidence.py` | Verify files against the producing attempt and append an assessment for a new policy. Use your own acceptance and review rules. |
| `sql/observations.sql` | Translate your tables to one row per expected result. Change the fields read from `metrics_json`. Preserve the IDs. |
| `sql/summary.sql`, `sql/latest.sql`, `sql/continuity.sql` | Count results, select the last accepted observation through period close, and measure gaps. These queries share the same reporting dates. |
| `sql/weekly.sql` through `sql/yearly.sql` | Select the breakdown for each time interval. Change the aggregation to suit your decision. |
| `figures.py`, `render.py` and `templates/report.tex` | Replace the map, labels, units, site, rules and action sentences together. Keep the report readable in one page if possible. |
| `routine_qc.py` and `scheduled.py` | Publish dated files, save the evidence, then let a local scheduler call the script. |

The full example has safeguards for retries, several years, policy changes and incomplete files. You can begin with `starter/read_qc.py` and one query. For your first report, use one date window, one metric, one rule and one action. A project with different tables needs an adapter before it can use the full renderer.

## SQL details worth keeping

- `bloom_current` selects one inventory per year for the chosen site and product settings. It links each item to its planned request, even if execution never started. It does not claim that Earth Search lists every expected orbital pass.
- `verification` is a temporary table. It records the attempt whose layers verified and the exact assessment for the selected policy. `observations` joins this evidence to the inventory. The temporary tables are created by Python. The report's `qc.sqlite` contains the finished observations table, so you can run the short queries without rebuilding the joins.
- `state` separates accepted, review, rejected, missing and execution problems. `latest_execution` describes the latest attempt. When an older valid output is reused, `attempt_id` points to its producer. `coverage` is NULL for an unverified output and can be zero for a verified but entirely masked observation. `diagnostic_pixels` describes raw counts. `fraction` and `area_km2` are NULL for every withheld result.
- `sql/trace.sql` runs against `work/catalogue.sqlite`. Supply a producing attempt ID from the CSV to recover the input scene, all recorded policies, raw measurement, file location and log. Several assessment rows for the same attempt are intentional. Do not count them as extra observations.
- Dates are UTC. The start is included and the stop is excluded. The displayed end date is the last included day. Daily age is zero on an accepted acquisition date. Fresh days include the final day of the age limit. The longest gap is the longest run of days without a new usable acquisition inside the period. A day without new data can still be current.
- Status describes period close. A missing output takes priority in the headline. `freshness` in the JSON records the age decision independently. A missing inventory takes priority over both. Apparent inactivity without an inventory is unknown.
- The example counts scenes against the matched inventory, with distinct dates for sampling. Two overlapping STAC items can belong to one pass. For a product defined per orbit or pair, assign a pass or pair key before counting.

## What to show a classmate

Show your dated output and point to a successful observation and a held or missing one. Ask which result they would publish and why. Have them find the original attempt using the report. Keep that ID in the data you will use for QC on demand and the web interface.
