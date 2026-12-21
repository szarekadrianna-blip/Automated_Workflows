-- Decision: are there seasons I cannot compare?

-- Q1. Scenes and usable dates in each month of the year.
SELECT substr(day, 1, 7) AS month,
       count(*) AS scenes,
       count(DISTINCT CASE WHEN state = 'accepted' THEN day END) AS usable_dates
FROM observations
WHERE day >= :start AND day < :stop
GROUP BY month
ORDER BY month;

-- Q2. Usable dates per quarter, this year against the year before.
SELECT 'Q' || ((CAST(substr(day, 6, 2) AS INTEGER) + 2) / 3) AS quarter,
       count(DISTINCT CASE WHEN day <  :start AND state = 'accepted' THEN day END) AS previous_year,
       count(DISTINCT CASE WHEN day >= :start AND state = 'accepted' THEN day END) AS this_year
FROM observations
WHERE day >= date(:start, '-1 year') AND day < :stop
GROUP BY quarter
ORDER BY quarter;
