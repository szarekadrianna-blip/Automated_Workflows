-- Additive tables for this example. The original course tables stay intact.
-- A series describes one site, plugin and processing configuration.
CREATE TABLE IF NOT EXISTS bloom_runs (
  run_no INTEGER PRIMARY KEY,
  series TEXT NOT NULL, year INTEGER NOT NULL,
  created_at TEXT NOT NULL, settings_json TEXT NOT NULL,
  inventory_json TEXT NOT NULL, batch_id TEXT REFERENCES batches(batch_id),
  manifest_path TEXT
);
-- One row even if an input was absent and no request could be planned.
CREATE TABLE IF NOT EXISTS bloom_expected (
  run_no INTEGER NOT NULL REFERENCES bloom_runs(run_no),
  item_id TEXT NOT NULL, acquired_at TEXT NOT NULL,
  input_issue TEXT, PRIMARY KEY(run_no,item_id)
);
CREATE VIEW IF NOT EXISTS bloom_current AS
  SELECT r.series, r.year, r.run_no, r.batch_id, e.item_id, e.acquired_at, e.input_issue,
         b.planned_request_id AS request_id, b.spec_json
  FROM bloom_runs r JOIN bloom_expected e USING(run_no)
  LEFT JOIN batch_members b ON b.batch_id=r.batch_id AND b.member_id=e.item_id
  WHERE r.run_no=(SELECT max(s.run_no) FROM bloom_runs s
                  WHERE s.series=r.series AND s.year=r.year);
CREATE INDEX IF NOT EXISTS bloom_by_year ON bloom_runs(series,year,run_no);
CREATE INDEX IF NOT EXISTS bloom_by_policy ON scientific_qc_assessments(attempt_id,policy_version,policy_json);
