-- Replace these fields with the ones that describe your project.
-- The denominator includes every expected result, including a failed attempt.
SELECT count(*) AS expected,
       count(coverage) AS verified,
       count(*) FILTER (WHERE state = 'accepted') AS accepted,
       count(*) FILTER (WHERE state = 'accepted' AND fraction >= :signal) AS signals,
       max(CASE WHEN state = 'accepted' THEN day END) AS last_in_period
FROM observations
WHERE day >= :start AND day < :stop;
