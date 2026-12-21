# Lab 11 | Regular QC with SQL

A monitoring product is only useful if someone can tell, at a glance, whether the latest result can be trusted. In this lab you read four QC reports for the same Lake Erie product, reproduce the key numbers with short SQL queries, and then write one or two queries per time frame for your own project.

You do not need to build a full QC report. The goal is a small set of queries that answer one question per time frame.

## What is in this folder

| File | Use |
| --- | --- |
| `Lab11_QC_Examples.pdf` | Four one page reports: weekly, monthly, quarterly and yearly. Read these first. |
| `Lake_Erie_NDCI_2025.png` | The science product: every 2025 acquisition with its QC decision. |
| `Missing_Observation_Replay.pdf` | The weekly report rerun as if the 11 August scene never arrived. |
| `PRODUCT.md` | The example product: question, calculation and QC rules. |
| `qc.sqlite` | One table, `observations`, with one row per expected Sentinel-2 scene for 2024 and 2025. |
| `queries/` | Two example queries for each time frame. |
| `run_query.py` | Runs a query file for the period you choose. Standard library only. |
| `ADAPT.md` | How to turn these into QC questions for your own product. This is the assignment. |

## Run the examples

Open a terminal in this folder. Any Python 3.9 or newer works. No other packages are needed.

```bash
python run_query.py weekly
python run_query.py monthly
python run_query.py quarterly
python run_query.py yearly
```

By default each command uses the period that contains 11 August 2025, which matches the PDF reports. Choose another period with any UTC date inside it:

```bash
python run_query.py monthly --date 2024-07-15
```

You can also open `qc.sqlite` in DB Browser for SQLite. Replace `:start` and `:stop` with dates in quotes, for example `'2025-08-11'` and `'2025-08-18'`, `:signal` with `0.10` and `:fresh` with `10`.

## The four questions

Each time frame asks a different question about the same system. Compare each query result with the matching page of the PDF.

| Time frame | Question | Example queries |
| --- | --- | --- |
| Weekly | Can I use the latest result now? | Q1 lists each scene and its decision. Q2 finds the last accepted scene and its age. |
| Monthly | Why did I lose updates? | Q1 groups scenes by result or main loss. Q2 measures the wait between usable dates. |
| Quarterly | Did I sample the change often enough? | Q1 counts usable and signal dates per month. Q2 lists dates that would trigger an inspection. |
| Yearly | Are there seasons I cannot compare? | Q1 counts usable dates per month. Q2 compares each quarter with the year before. |

## Warm up (15 minutes)

1. Run the weekly queries. On 16 August, 4 of 5 usable pixels were candidates. Why would reporting "80% candidates" be misleading? Which column tells you?
2. Open `Missing_Observation_Replay.pdf`. In `queries/weekly.sql`, add `AND item_id <> 'S2C_T17TLG_20250811T163124_L2A'` to Q2 and run it again. You should get 6 August, 11 days old, stale. Why is it wrong for a display to keep showing 11 August?
3. Predict what happens if the coverage rule changes from 60% to 95%. In Q1 of `queries/quarterly.sql`, add `AND coverage >= 0.95` inside the `usable_dates` CASE and check. Which August date drops out, and why?
4. In the yearly output, 2025 has 34 accepted scenes but 33 usable dates. Find the date with two scenes. Which number should a sampling question count?

## The `observations` table

Each row is one expected scene, including scenes that were completely cloudy. Dates are UTC.

| Column | Meaning |
| --- | --- |
| `item_id`, `day`, `acquired_at` | Scene ID, acquisition date and time. |
| `state` | `accepted` or `rejected` here. Your project may also have `review`, `missing` or `failed`. |
| `reason` | The QC rule that decided the state. |
| `aoi_pixels`, `valid_pixels`, `coverage` | Site pixels, usable water pixels, and usable / site. |
| `cloud_shadow`, `snow_ice`, `spectral_loss` | Pixels removed by each mask. |
| `diagnostic_pixels` | Raw count of candidate pixels, even when the scene was withheld. |
| `fraction`, `area_km2` | Candidate share and area. NULL for every withheld scene. |
| `median_ndci` | Median index over usable pixels. |
| `attempt_id`, `request_id`, `log_path`, `assessment_id` | Provenance. Keep these IDs; QC on demand and the web view use them next. |

The trial rules are 60% minimum coverage, 10 days until a result is stale, and a signal when at least 10% of usable pixels are candidates. `run_query.py` sets `:signal` and `:fresh`; change them there, not inside the SQL.

## Optional: the full pipeline

The complete project that produced these reports, with the processing code, raw inputs, every attempt and the LaTeX report builder, is in `Lab11_Full_Pipeline.zip`. You do not need it for this lab. It is there if you want to see how the `observations` table was built or how the reports are scheduled.
