-- Attribute each held result to one dominant loss. This is diagnostic, not causation.
WITH losses AS (
  SELECT *, aoi_pixels-valid_pixels-cloud_shadow-snow_ice-spectral_loss AS other
  FROM observations WHERE day>=:start AND day<:stop
), groups AS (
  SELECT *, CASE WHEN state='accepted' THEN 'Accepted'
    WHEN coverage IS NULL THEN 'No verified output'
    WHEN state='review' THEN 'Review rule'
    WHEN cloud_shadow>=max(snow_ice,spectral_loss,other) THEN 'Cloud or shadow'
    WHEN snow_ice>=max(spectral_loss,other) THEN 'Snow or ice'
    WHEN spectral_loss>=other THEN 'Reflectance filter'
    ELSE 'Other mask or missing pixels' END AS cause
  FROM losses
)
SELECT cause, count(*) AS scenes, avg(coverage) AS mean_coverage,
       sum(valid_pixels) AS valid_pixels, sum(aoi_pixels) AS total_pixels
FROM groups GROUP BY cause ORDER BY scenes DESC,cause
