-- These rows also go to the CSV, preserving IDs and paths for the next milestone.
SELECT * FROM observations
WHERE day>=:start AND day<:stop ORDER BY acquired_at, item_id
