SELECT substr(day,1,7) AS month, count(DISTINCT day) AS usable_dates
FROM observations
WHERE day BETWEEN :first AND :last
AND state = 'accepted' GROUP BY month;
