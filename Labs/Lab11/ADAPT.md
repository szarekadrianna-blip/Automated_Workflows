# Adapt the QC to your product

You will write one or two SQL queries for each of the four time frames. Each query answers a question that the user of your product actually has. That is the whole deliverable. You do not need charts, LaTeX or a scheduler.

## Where your calculation lives

Your scientific calculation stays in your own project, not inside the course package. Keep `eo_processing/` exactly as released (1.4.0) and put your product in its own file, for example `extensions/my_product.py`, next to `eo_processing/`. Your config points to it with `processing.plugin` (a path relative to the config) and `processing.product` (the name your file declares). The Lake Erie example does this with `ndci.py`. The rules for that file are in Lab 08's `docs/PRODUCT_CONTRACT.md`.

Do not add files inside `eo_processing/`. `python -m eo_processing check-core` will report them as changes, and they are lost when the package is reinstalled. The catalogue already records your file's SHA-256, so editing it gives a new request the next time you plan.

The plugin route covers one optical scene in, raster layers out. If your product is InSAR, multi-date or not a raster, produce your results your own way. For this lab you only need the `observations` table below.

## Step 1. Make your own `observations` table

Every query in this lab reads one table with one row per expected result. Before writing QC questions, build that table for your product, even if it is small.

- One row for each result you expected, not just the ones that worked. If a scene, pair or update is missing, it should still appear with `state = 'missing'`. If you build the table from processing attempts alone, missing cases vanish. Start from your inventory or schedule and use a `LEFT JOIN` to your outputs.
- A date column in UTC, so you can filter by period.
- A `state` column with a small fixed set of values, for example `accepted`, `review`, `rejected`, `missing`.
- The number that measures data quality (the Lake Erie example uses `coverage`) and its denominator.
- Your scientific value, left NULL when the result is withheld.
- The ID that links back to the processing attempt.

If your project already stores results in the course catalogue, `sql/observations.sql` in the full pipeline shows one way to build this. A hand-made table with ten rows is also fine for a first pass.

## Step 2. Rewrite the question for each time frame

Read the four questions below and replace each with the one your user would ask. Keep the time frame; change the question to fit your product.

| Time frame | Lake Erie question | Ask yourself | Examples from other products |
| --- | --- | --- | --- |
| Weekly | Can I use the latest result now? | What does the user need to know before acting on today's value? | Is the latest interferogram pair accepted? Did the last job fail? Is the uncertainty within limits? |
| Monthly | Why did I lose updates? | When results were held or missing, what was the main reason? | Most common failure stage, retry count, late input data, processing time. |
| Quarterly | Did I sample the change often enough? | Is the number of usable results per month enough to see the change I care about? | Usable pairs per month, repeated anomalies, sensitivity to a threshold. |
| Yearly | Are there seasons I cannot compare? | Which months or seasons have too few results to compare with last year? | Winter gaps, a sensor or algorithm change, annual completeness. |

## Step 3. Write one or two queries per time frame

For each time frame, fill in this short block at the top of your SQL file:

```sql
-- Decision: <the question, in your user's words>
-- Rule: <the number and threshold that answers it, e.g. "stale if age > 12 days">
-- Action: <what the user does if the rule fails, e.g. "keep the previous map and flag it">
```

Then write the query. Start from the matching file in `queries/` and change only what you need. Useful patterns:

| Pattern | Where to find it |
| --- | --- |
| List each result in the period with its state | `weekly.sql` Q1 |
| Last accepted result at period close and its age | `weekly.sql` Q2 |
| Group held results by cause | `monthly.sql` Q1 |
| Gaps between usable dates (`lag`) | `monthly.sql` Q2 |
| Count per month (`substr(day, 1, 7)`) | `quarterly.sql` Q1, `yearly.sql` Q1 |
| Results above a threshold | `quarterly.sql` Q2 |
| This year against last year | `yearly.sql` Q2 |

Save your files as, for example, `queries/my_weekly.sql` and run them against your own database. If your table is not in `qc.sqlite`, change the database path in `run_query.py`.

```bash
python run_query.py weekly --file queries/my_weekly.sql --date 2025-10-06
```

## Rules that keep the numbers honest

- Show the denominator with every percentage. "4 of 5 usable pixels" and "5 of 9,235 site pixels" tell very different stories.
- Filter with `day >= :start AND day < :stop`. The start is included, the stop is not.
- For "latest result" questions, look back before the period start but never past `:stop`.
- Count distinct dates, not rows, when the question is about sampling. Two overlapping scenes can be the same pass.
- A withheld result has no scientific value. Do not average it as zero.
- A process that ran successfully can still produce an unusable result. Keep the processing state and the QC state separate.

## What to show a classmate

Run your four query files and show the output. Point to one accepted result and one held or missing result. Ask your classmate which one they would publish and why, then have them find the original attempt ID in your table. Keep those IDs: you will reuse them for QC on demand and in the web interface.
