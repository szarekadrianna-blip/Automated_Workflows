"""Small first exercise. This reads the example data without touching the live catalogue."""
import json
import sqlite3
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
reports = here.parent / "reports"
index = json.loads((reports / "examples.json").read_text(encoding="utf-8"))
cadence = sys.argv[1] if len(sys.argv) > 1 else "weekly"
folder = here.parent / index[cadence]["path"]

# Use the exact dates and threshold from the report you are checking.
report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
parameters = report["sql_parameters"]
query = (here / "summary.sql").read_text(encoding="utf-8")

# A spelling mistake in a read only path cannot create a new empty database.
database = (folder / "qc.sqlite").as_uri() + "?mode=ro"
connection = sqlite3.connect(database, uri=True)
connection.row_factory = sqlite3.Row
try:
    result = connection.execute(query, parameters).fetchone()
    print(report["start"], "through", report["end"])
    print(dict(result))
finally:
    connection.close()
