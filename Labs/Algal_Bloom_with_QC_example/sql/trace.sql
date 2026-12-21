-- Run in SQLite using a real attempt_id copied from observations.csv.
-- Replace the placeholder for a GUI that does not prompt for bound parameters.
SELECT s.acquired_at, s.item_id, a.request_id, a.attempt_id, a.status, a.finished_at,
       q.assessment_id, q.policy_json, q.outcome, q.reason,
       json_extract(q.metrics_json,'$.valid_fraction') AS coverage,
       json_extract(q.metrics_json,'$.product_metrics.candidate_fraction') AS raw_fraction,
       a.log_path, l.local_path
FROM processing_attempts a
JOIN processing_inputs i ON i.request_id=a.request_id AND i.role='red'
JOIN processing_artifacts f ON f.artifact_id=i.artifact_id
JOIN scenes s ON s.collection=json_extract(f.lineage_json,'$.collection')
 AND s.item_id=json_extract(f.lineage_json,'$.item_id')
LEFT JOIN scientific_qc_assessments q ON q.attempt_id=a.attempt_id
LEFT JOIN processing_outputs o ON o.attempt_id=a.attempt_id AND o.role='index'
LEFT JOIN processing_artifact_locations l ON l.artifact_id=o.artifact_id
WHERE a.attempt_id=:attempt_id ORDER BY q.assessment_id;
