-- Include leading and trailing days in dry spells, even with no scenes at all.
-- At each UTC day close, an accepted acquisition today has age 0.
WITH RECURSIVE calendar(d) AS (
  SELECT :start UNION ALL SELECT date(d,'+1 day') FROM calendar WHERE date(d,'+1 day')<:stop
), ages AS (
  SELECT d, (SELECT max(day) FROM observations WHERE state='accepted' AND day<=d) AS last_good
  FROM calendar
), spells AS (
  SELECT d, last_good, julianday(d)-julianday(last_good) AS age,
         sum(CASE WHEN d=last_good THEN 1 ELSE 0 END) OVER (ORDER BY d) AS grp
  FROM ages
), gaps AS (
  SELECT grp, count(*) AS days FROM spells WHERE last_good IS NULL OR d<>last_good GROUP BY grp
)
SELECT count(*) AS days,
       count(*) FILTER (WHERE age<=:fresh) AS current_days,
       count(*) FILTER (WHERE age>:fresh) AS stale_days,
       count(*) FILTER (WHERE age IS NULL) AS unknown_days,
       coalesce((SELECT max(days) FROM gaps),0) AS longest_gap
FROM spells
