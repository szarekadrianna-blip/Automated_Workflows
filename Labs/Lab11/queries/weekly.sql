-- Decision: can I use the latest result now?
-- Columns, states and thresholds are listed in README.md.

-- Q1. What did each acquisition this week give us?
SELECT day, state,
       valid_pixels || ' / ' || aoi_pixels AS usable_of_site,
       round(100.0 * coverage, 2) AS coverage_pct,
       round(100.0 * fraction, 2) AS candidate_pct
FROM observations
WHERE day >= :start AND day < :stop
ORDER BY acquired_at;

-- Q2. Which accepted result is the latest at the close of the week, and is it still current?
-- Look back before the start of the week, but never past its close.
SELECT day AS last_accepted,
       CAST(julianday(:stop) - julianday(day) - 1 AS INTEGER) AS age_days,
       CASE WHEN julianday(:stop) - julianday(day) - 1 <= :fresh THEN 'current' ELSE 'stale' END AS freshness,
       round(100.0 * fraction, 2) AS candidate_pct
FROM observations
WHERE day < :stop AND state = 'accepted'
ORDER BY acquired_at DESC
LIMIT 1;
