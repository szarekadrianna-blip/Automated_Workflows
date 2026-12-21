-- Adapt this query first. One row per expected STAC item, never per retry or band.
-- verification is populated from checksums, raster headers and the stored policy.
-- An absent attempt or a bad output must survive the join.
CREATE TEMP TABLE observations AS
WITH ranked AS (
  SELECT a.*, row_number() OVER (
    PARTITION BY request_id ORDER BY started_at DESC, attempt_id DESC
  ) AS rn
  FROM processing_attempts a
), evidence AS (
  SELECT i.item_id, i.acquired_at, substr(i.acquired_at,1,10) AS day,
         i.run_no, i.batch_id, i.request_id,
         coalesce(v.attempt_id, a.attempt_id) AS attempt_id,
         a.status AS latest_execution, a.error_code, a.log_path,
         p.finished_at AS produced_at, q.assessment_id, q.assessed_at,
         CASE WHEN i.item_id=:withhold THEN 'withheld'
              WHEN i.input_issue IS NOT NULL THEN 'input_missing'
              WHEN i.request_id IS NULL THEN 'unplanned'
              WHEN a.attempt_id IS NULL THEN 'pending'
              WHEN v.attempt_id IS NULL AND a.status='succeeded' THEN 'bad_output'
              WHEN v.attempt_id IS NULL THEN a.status
              ELSE coalesce(q.outcome,'unassessed') END AS state,
         CASE WHEN i.item_id=:withhold THEN 'Class replay: observation withheld'
              ELSE coalesce(i.input_issue,v.problem,q.reason,a.error_message,
                            'Check registration, planning and execution') END AS reason,
         CASE WHEN i.item_id<>:withhold THEN q.metrics_json END AS m,
         CASE WHEN i.item_id<>:withhold THEN v.index_path END AS index_path,
         CASE WHEN i.item_id<>:withhold THEN v.mask_path END AS mask_path
  FROM bloom_current i
  LEFT JOIN ranked a ON a.request_id=i.request_id AND a.rn=1
  LEFT JOIN verification v ON v.request_id=i.request_id
  LEFT JOIN processing_attempts p ON p.attempt_id=v.attempt_id
  LEFT JOIN scientific_qc_assessments q ON q.assessment_id=v.assessment_id
       AND q.attempt_id=p.attempt_id AND q.request_id=i.request_id
  WHERE i.series=:series
)
SELECT item_id, acquired_at, day, run_no, batch_id, request_id, attempt_id,
       latest_execution, error_code, log_path, produced_at, assessment_id, assessed_at,
       state, reason, index_path, mask_path,
       json_extract(m,'$.aoi_pixels') AS aoi_pixels,
       json_extract(m,'$.valid_pixels') AS valid_pixels,
       json_extract(m,'$.valid_fraction') AS coverage,
       json_extract(m,'$.scl_counts_in_aoi."8"') +
       json_extract(m,'$.scl_counts_in_aoi."9"') +
       json_extract(m,'$.scl_counts_in_aoi."10"') +
       json_extract(m,'$.scl_counts_in_aoi."3"') AS cloud_shadow,
       json_extract(m,'$.scl_counts_in_aoi."11"') AS snow_ice,
       json_extract(m,'$.denominator_or_product_rejected_pixels') AS spectral_loss,
       json_extract(m,'$.product_metrics.observed_area_km2') AS usable_km2,
       json_extract(m,'$.product_metrics.candidate_pixels') AS diagnostic_pixels,
       -- Gate scientific results here so downstream plots cannot silently include rejects.
       CASE WHEN state='accepted' THEN json_extract(m,'$.product_metrics.candidate_fraction') END AS fraction,
       CASE WHEN state='accepted' THEN json_extract(m,'$.product_metrics.candidate_area_km2') END AS area_km2,
       CASE WHEN state='accepted' THEN json_extract(m,'$.product_metrics.median_ndci') END AS median_ndci
FROM evidence
