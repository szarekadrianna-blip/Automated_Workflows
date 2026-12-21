# Lab 11 | Automated quality control

Open [the four reports](Lab11_QC_Examples.pdf) and [the science product](Lake_Erie_NDCI_2025.png) first. Each report asks a different question about the same monitoring system. The complete catalogue, GeoTIFFs, annual inventories and report sources are all here. You can teach from the saved examples without a network connection or a TeX installation.

## Start in class

Extract the ZIP to a short path such as `C:\EO\Lab11` and open a terminal in the folder containing `run_project.py`. Leave the course repository alone. This copy includes the unchanged `eo_processing` package from the 1.4.0 course starter. Python loads the copy beside the scripts.

Start with the three acquisitions in the week of 11 August. This short example needs only Python with SQLite. Edit `starter/summary.sql` and run it again.

```bash
python starter/read_qc.py weekly
```

Ask whether four elevated pixels out of five justify an update. Open the coverage maps on page 1. Compare 16 August with 26 August on the [science figure](Lake_Erie_NDCI_2025.png). Read [PRODUCT.md](PRODUCT.md) for the calculation and [ADAPT.md](ADAPT.md) for how to reuse the report in your own project.

## Run the scientific project

Use the existing optical environment with Python 3.11 or newer. To check the active local copy, run this from Lab11.

```bash
python -m eo_processing check-core
```

If a required Python package is missing, install the optical dependencies.

```bash
python -m pip install -r requirements.txt
```

You can also create a separate environment with `conda env create -f environment.yml`. Its name is `erie-qc`.

Run the project. This reads the bundled input windows, registers them, freezes the jobs, then produces or verifies the rasters. It makes no requests to Earth Search.

```bash
python run_project.py
```

Expect 75 verified items for 2024 and 89 for 2025. A changed Python, GDAL, platform or plugin can give a new request ID. In the same environment, zero new attempts means the existing outputs verified successfully. For a completely fresh local run, extract a second copy, rename its `work` directory to `work_reference` and run the same command. Keep the original archive intact.

Look for `index.tif`, `candidate.tif`, `valid_mask.tif` and `receipt.json` in `work/products/outputs/<attempt_id>`. These rasters are diagnostics until the assessment passes. The CSV and JSON link dates to those folders. The included database is `work/catalogue.sqlite`. It uses project relative paths. Some past log entries may describe the original build machine.

## Run the QC separately

If you already have Tectonic or pdfLaTeX, skip installation. Otherwise use the following command. The first Tectonic compilation may download TeX resources. Run a test before teaching if you plan to compile live.

```bash
conda install -c conda-forge tectonic
```

Build the four examples using dates in August 2025. This command works directly with the supplied `work` directory, even if you have not run the science code.

```bash
python routine_qc.py --examples
```

For a computer without TeX, generate the SQL snapshots, charts, JSON, CSV and LaTeX source. Use the compiled examples for projection.

```bash
python routine_qc.py --examples --engine none
```

Each result prints its directory. `reports/examples.json` points to the four most recent example folders. The root PDF and PNG are fixed reference copies. The generated outputs are in `reports/routine/<cadence>/<start date>/<revision>`. A matching revision is verified and reused. A policy or evidence change creates a new revision. Copy an output before manually editing it.

| File in a report folder | Use |
| --- | --- |
| `report.pdf` and `report.tex` | Read the compiled page or inspect the populated LaTeX. |
| `figure.png` | Inspect the plot in the report. The yearly folder also contains `product.png` when any scene passed. |
| `qc.sqlite` and `try.sql` | Run the printed query in DB Browser for SQLite. The table includes history through period close. |
| `observations.csv` | Trace each item in the reporting period to its request, producing attempt, assessment and paths. Blank scientific values were withheld. |
| `report.json` | Read the decision, thresholds, last accepted result, gap statistics, date boundaries and provenance for a later web view. |
| `checksums.json` | Verify that the published report files have not changed. |

## Other demonstrations

Choose a single closed calendar period by supplying any UTC date inside it. The options are `weekly`, `monthly`, `quarterly` and `yearly`.

```bash
python routine_qc.py --period quarterly --date 2025-08-26
```

Replay a missing acquisition without deleting files. The last accepted result moves back to 6 August. Its age at the close of 17 August is 11 days. Open [the saved replay](Missing_Observation_Replay.pdf) to see the result.

```bash
python routine_qc.py --period weekly --date 2025-08-11 --withhold S2C_T17TLG_20250811T163124_L2A
```

Compare 60% with 95% minimum coverage. The 26 August image has 88.52% coverage. August drops from five accepted scenes to four. The stricter policy adds assessments while leaving the original processing attempts intact.

```bash
python routine_qc.py --period monthly --date 2025-08-26 --policy config/qc_strict.json
```

## Schedule the reports

Run this one line in a daily scheduler at 06:00 local time in Poland. It checks the UTC date. Monday closes the previous week. The first day of a month closes the previous month, January, April, July and October also close the previous quarter, and 1 January closes the previous year. If you have an existing ingestion job, omit `--refresh` and ensure it has processed the necessary inventories first.

```bash
python scheduled.py --refresh
```

With `--refresh`, the script first discovers and downloads the required years and runs the scientific project. The first live refresh may fetch a year of small windows. Subsequent refreshes skip existing scene folders. If a scheduled call fails, read its console log. Incomplete inventories or missing products return a nonzero exit after the available reports have been written. A cloudy observation by itself is not a software error.

- On Windows, create a daily task in Task Scheduler. Set the program to your environment's Python executable. To find it use `python -c "import sys; print(sys.executable)"`. Set the arguments to `scheduled.py --refresh` and set Start in to the extracted Lab11 folder. Select the option to run after a missed start. Avoid overlapping runs.
- On Linux or WSL with cron enabled, substitute the actual folder and interpreter paths before adding this one line to your crontab. Put the TeX executable on the scheduler's PATH.

```cron
0 6 * * * cd /home/me/Lab11 && PATH=/home/me/miniconda3/envs/erie-qc/bin:/usr/local/bin:/usr/bin:/bin /home/me/miniconda3/envs/erie-qc/bin/python scheduled.py --refresh >> scheduled.log 2>&1
```

No schedule is installed by extracting the archive. To test the three reports due on New Year's Day with the saved imagery, run this.

```bash
python scheduled.py --as-of 2026-01-01
```

For catch up, `--due` builds the most recent complete week, month, quarter and year relative to the specified day. Omit `--as-of` for today's date. This reads the local database only. A 2026 period will correctly show incomplete inventory until you load 2026 data.

```bash
python routine_qc.py --due --as-of 2026-01-01
```

## Optional live discovery

This is the only separate download step. The search uses Earth Search Sentinel-2 Collection 1, one tile, no tile cloud filter and bounded range reads. It refuses to drop previously listed items silently. Keep the site fixed in this copy.

```bash
python fetch_inputs.py --year 2026 --workers 3
```

```bash
python run_project.py --years 2026
```

For a failed transfer, rerun discovery to resume. If an existing bundle is corrupt, preserve it outside `data` before retrying. Changed bytes at a registered path require investigation and a fresh project copy. For a failed or stopped processing attempt, inspect the printed manifest and the log first. Use the course commands `status`, `reconcile` and `run --retry-failed` with an evidence based reason only after identifying the problem. Keep the database, input files, logs and previous attempts together.

## Verification

Run the tests against the supplied archive and default settings. The test for a missing output removes a link only in a disposable database backup. Expected values are specific to the included inventories.

```bash
python -m unittest discover -s tests -v
```

```bash
python -m eo_processing integrity --database work/catalogue.sqlite
```

The included reports were compiled with Tectonic on Linux. The scripts use the standard library, NumPy, Rasterio and Matplotlib with the EO Processing 1.4 optical dependencies. The automatic compiler choice prefers Tectonic. To select a full local TeX installation explicitly, append `--engine pdflatex`. The template uses geometry, xcolor, graphicx, booktabs, Helvetica and Courier.
