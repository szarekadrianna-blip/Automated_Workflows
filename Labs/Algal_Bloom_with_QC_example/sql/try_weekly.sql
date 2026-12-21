SELECT day, valid_pixels, aoi_pixels, state
FROM observations
WHERE day BETWEEN :first AND :last
ORDER BY acquired_at;
