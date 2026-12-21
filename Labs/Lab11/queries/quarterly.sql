-- Decision: did we sample the change often enough?

-- Q1. Usable dates and signal dates in each month of the quarter.
SELECT substr(day, 1, 7) AS month,
       count(*) AS scenes,
       count(DISTINCT CASE WHEN state = 'accepted' THEN day END) AS usable_dates,
       count(DISTINCT CASE WHEN state = 'accepted' AND fraction >= :signal THEN day END) AS signal_dates
FROM observations
WHERE day >= :start AND day < :stop
GROUP BY month
ORDER BY month;

-- Q2. Which accepted dates would trigger an inspection?
SELECT day,
       round(100.0 * fraction, 2) AS candidate_pct,
       round(area_km2, 4) AS candidate_km2,
       round(100.0 * coverage, 2) AS coverage_pct
FROM observations
WHERE day >= :start AND day < :stop
  AND state = 'accepted' AND fraction >= :signal
ORDER BY day;
