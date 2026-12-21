-- A calendar spine keeps a month with no scenes in the denominator.
WITH RECURSIVE months(m) AS (
  SELECT :start UNION ALL SELECT date(m,'+1 month') FROM months WHERE date(m,'+1 month')<:stop
)
SELECT m AS month, count(o.item_id) AS expected, count(o.coverage) AS verified,
       count(o.fraction) AS accepted, avg(o.coverage) AS mean_coverage,
       count(*) FILTER (WHERE o.fraction>=:signal) AS signals,
       max(o.fraction) AS peak_fraction,
       count(DISTINCT CASE WHEN o.state='accepted' THEN o.day END) AS usable_dates,
       count(DISTINCT CASE WHEN o.state='accepted' THEN o.day END)>=:target AS target_met
FROM months LEFT JOIN observations o ON o.day>=m AND o.day<date(m,'+1 month')
GROUP BY m ORDER BY m
