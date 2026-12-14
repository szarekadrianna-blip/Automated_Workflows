-- Keep the question, parameters, expected columns, empty-result interpretation and next check.
-- 1. Which expected members have never reached an application attempt?
-- Write your query here.

-- 2. Which request failed or stopped and later produced a verified result?
-- Write your query here.

-- 3. Which succeeded products have no location recorded as available?
-- Write your query here. Explain why this does not establish present filesystem state.

-- 4. Which members rely on old observations?
-- Write your query here. Bind :before and :batch_id; explain the timestamps used.

-- Keep the question, parameters, expected columns, empty-result interpretation and next check.

-- 1. Which expected members have never reached an application attempt?
-- Parameters: :batch_id
-- Columns: member_id, planned_request_id, request_id
-- Empty result: every member's planned request has at least one attempt, possibly
--   from an earlier batch. It does not mean any of them succeeded. An unknown
--   :batch_id also returns nothing.
-- Next check: read the member's latest observation to see why it was not launched.
-- Matching on planned_request_id also covers members not yet registered.
-- 'reused' rows are not application attempts.
SELECT m.member_id, m.planned_request_id, m.request_id
FROM batch_members AS m
WHERE m.batch_id = :batch_id
  AND NOT EXISTS (
      SELECT 1 FROM processing_attempts AS a
      WHERE a.request_id = m.planned_request_id
        AND a.status <> 'reused'
  )
ORDER BY m.member_id;

-- 2. Which request failed or stopped and later produced a verified result?
-- Parameters: none (whole catalogue)
-- Columns: request_id, earlier_attempt_id, earlier_status, error_code,
--   later_attempt_id, later_finished_at, artifact_id
-- Empty result: no recorded failure or interruption was followed by a registered
--   success. It does not mean nothing ever failed.
-- Next check: rehash and reopen the artifact. 'succeeded' records verification
--   when the output was registered, not the state of the file now.
-- One row per (earlier attempt, later success, output).
SELECT f.request_id,
       f.attempt_id  AS earlier_attempt_id,
       f.status      AS earlier_status,
       f.error_code,
       s.attempt_id  AS later_attempt_id,
       s.finished_at AS later_finished_at,
       o.artifact_id
FROM processing_attempts AS f
JOIN processing_attempts AS s
  ON s.request_id = f.request_id
 AND s.status = 'succeeded'
 AND julianday(s.started_at) >= julianday(f.finished_at)
JOIN processing_outputs AS o
  ON o.attempt_id = s.attempt_id
WHERE f.status IN ('failed', 'interrupted')
ORDER BY f.request_id, f.started_at, s.started_at;

-- 3. Which succeeded products have no location recorded as available?
-- Parameters: none
-- Columns: request_id, attempt_id, role, artifact_id, last_checked_at
-- Empty result: every succeeded product has at least one location recorded as
--   'available' (or there are no succeeded products).
-- Next check: look for the file at its known paths, then verify size and SHA256.
-- Why this does not establish present filesystem state: status is what was seen
-- at checked_at. A file may since have been moved, deleted, changed or restored,
-- and SQL does not inspect the disk. last_checked_at is NULL if no location exists.
SELECT a.request_id,
       a.attempt_id,
       o.role,
       o.artifact_id,
       (SELECT MAX(l.checked_at)
          FROM processing_artifact_locations AS l
         WHERE l.artifact_id = o.artifact_id) AS last_checked_at
FROM processing_attempts AS a
JOIN processing_outputs AS o
  ON o.attempt_id = a.attempt_id
WHERE a.status = 'succeeded'
  AND NOT EXISTS (
      SELECT 1 FROM processing_artifact_locations AS l
      WHERE l.artifact_id = o.artifact_id
        AND l.status = 'available'
  )
ORDER BY a.request_id, a.attempt_id, o.role;

-- 4. Which members rely on old observations?
-- Parameters: :batch_id, :before (UTC time, e.g. '2026-12-11T15:00:00+00:00')
-- Columns: member_id, observation_id, observed_at, state, reason
-- Timestamps: observed_at is when the member's state was assessed, not when an
--   attempt ran or a file was made. julianday() compares instants, not text.
-- Only the latest observation (largest observation_id) counts. Never observed
--   members are not listed because they have no observation to rely on.
-- Empty result: no member's latest observation is older than :before. It could
--   also mean nothing was observed, or :batch_id is unknown.
-- Next check: inspect the listed members again and append new observations.
SELECT o.member_id, o.observation_id, o.observed_at, o.state, o.reason
FROM batch_observations AS o
WHERE o.batch_id = :batch_id
  AND o.observation_id = (
      SELECT MAX(n.observation_id) FROM batch_observations AS n
      WHERE n.batch_id = o.batch_id AND n.member_id = o.member_id
  )
  AND julianday(o.observed_at) < julianday(:before)
ORDER BY julianday(o.observed_at), o.member_id;
