"""Shared locations and the identity of the selected scientific series."""

from pathlib import Path

from eo_processing.common import digest, file_hash, read_json

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
DATABASE = WORK / "catalogue.sqlite"
SQL = ROOT / "sql"
SITE = read_json(ROOT / "config/site.json")
PRODUCT = read_json(ROOT / "config/product.json")
PLUGIN = ROOT / "ndci.py"
SETTINGS = dict(site=SITE, product=PRODUCT, plugin_sha256=file_hash(PLUGIN))
SERIES = digest(SETTINGS)
