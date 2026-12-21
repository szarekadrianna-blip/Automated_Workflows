-- Join only after counting each year separately. Otherwise two yearly series multiply.
WITH RECURSIVE quarters(q) AS (
  SELECT :start UNION ALL SELECT date(q,'+3 months') FROM quarters WHERE date(q,'+3 months')<:stop
), counts AS (
  SELECT q, count(o.item_id) AS expected, count(o.coverage) AS verified,
         count(o.fraction) AS accepted,
         count(*) FILTER (WHERE o.fraction>=:signal) AS signals
  FROM quarters LEFT JOIN observations o ON o.day>=q AND o.day<date(q,'+3 months')
  GROUP BY q
), previous AS (
  SELECT q, count(o.item_id) AS previous_expected, count(o.fraction) AS previous_accepted
  FROM quarters LEFT JOIN observations o ON o.day>=date(q,'-1 year') AND o.day<date(q,'-9 months')
  GROUP BY q
)
SELECT * FROM counts JOIN previous USING(q) ORDER BY q
