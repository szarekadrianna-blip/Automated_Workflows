SELECT state, count(*) AS scenes, round(100 * avg(coverage), 2) AS pct
FROM observations
WHERE day BETWEEN :first AND :last
GROUP BY state;
