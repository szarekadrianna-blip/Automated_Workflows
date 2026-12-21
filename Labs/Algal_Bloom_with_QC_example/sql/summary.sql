-- Half open intervals in UTC. Counts are by scene, not by attempt.
SELECT count(*) AS expected,
       count(coverage) AS verified,
       count(*) - count(coverage) AS unavailable,
       count(*) FILTER (WHERE state='accepted') AS accepted,
       count(*) FILTER (WHERE state='review') AS review,
       count(*) FILTER (WHERE state='rejected') AS rejected,
       count(*) FILTER (WHERE fraction >= :signal) AS signals,
       avg(coverage) AS mean_coverage, avg(fraction) AS mean_fraction,
       max(fraction) AS peak_fraction,
       count(DISTINCT CASE WHEN state='accepted' THEN day END) AS usable_dates
FROM observations WHERE day>=:start AND day<:stop
