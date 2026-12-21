-- Decision: why did I lose updates this month?

-- Q1. How many scenes were accepted, and what removed the rest?
-- Each held scene is assigned to the mask that removed most of its pixels.
SELECT CASE WHEN state = 'accepted' THEN 'Accepted'
            WHEN coverage IS NULL THEN 'No verified output'
            WHEN cloud_shadow >= max(snow_ice, spectral_loss) THEN 'Cloud or shadow'
            WHEN snow_ice >= spectral_loss THEN 'Snow or ice'
            ELSE 'Reflectance filter' END AS result,
       count(*) AS scenes,
       round(100.0 * avg(coverage), 1) AS mean_coverage_pct
FROM observations
WHERE day >= :start AND day < :stop
GROUP BY result
ORDER BY scenes DESC;

-- Q2. How long did we wait between usable dates?
-- days_without_update counts the days between two accepted dates, not including either one.
SELECT day,
       lag(day) OVER (ORDER BY day) AS previous_accepted,
       CAST(julianday(day) - julianday(lag(day) OVER (ORDER BY day)) - 1 AS INTEGER) AS days_without_update
FROM (SELECT DISTINCT day FROM observations
      WHERE day >= :start AND day < :stop AND state = 'accepted')
ORDER BY day;
