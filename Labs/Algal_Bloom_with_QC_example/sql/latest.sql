-- Intentionally look before the start of the report. Never borrow a later observation.
SELECT *, CAST(julianday(:stop) - julianday(day) - 1 AS INTEGER) AS age_days
FROM observations
WHERE day<:stop AND state='accepted'
ORDER BY acquired_at DESC, item_id DESC LIMIT 1
