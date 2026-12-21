SELECT day, round(100 * fraction, 2) AS candidate_pct
FROM observations
WHERE day BETWEEN :first AND :last
AND fraction >= :signal ORDER BY day;
