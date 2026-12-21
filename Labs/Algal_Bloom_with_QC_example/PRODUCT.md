# A bloom screening product for western Lake Erie

## Question

On each usable Sentinel-2 acquisition, what fraction of the observed water in a small offshore box has an elevated normalized difference chlorophyll index (NDCI)? A lake monitoring analyst could use the answer to select images for closer inspection.

## Inputs and calculation

The site spans 83.26° to 83.24° W and 41.77° to 41.79° N in tile 17TLG. It contains 9,235 grid cell centers, or 3.694 km² at 20 m in EPSG:32617. The source is Earth Search Collection 1 Level 2A. The archive includes every matched item for this tile and site in 2024 and 2025, including completely cloudy scenes.

1. Read native Digital Numbers, mask NoData, and apply each band's recorded scale and offset once. Acquisition checks that the STAC item and GeoTIFF agree. The course engine screens native pixels before averaging B04 onto the B05 grid. The scene classification layer (SCL) uses nearest neighbor sampling. Only class 6 water is eligible. At least 99.9% of each target cell's source support must pass the preparation checks.
2. Require positive red and red edge reflectance and a sum above 0.005. For each usable pixel compute NDCI = (B05 − B04) / (B05 + B04). The index is unitless. Set the candidate flag when NDCI exceeds 0.03. Missing pixels retain NoData.
3. Divide usable cells by all site cells for coverage. Divide candidate cells by usable cells for candidate share. Each observed candidate cell contributes 0.0004 km². Never extrapolate this area to the unobserved part of the site.
4. Require at least 60% site coverage before release. EO Processing also checks cloud screening and flags a fraction outside the nominal range above 2%. For this positive reflectance ratio the latter is a defensive check. A zero denominator produces no observation. A real zero is possible only when water was observed.
5. On an accepted scene, select the image for inspection when at least 10% of its usable pixels are candidates. A scientific signal does not count as a processing failure. Keep the date of the last accepted result when a new one is held. Mark it stale after 10 calendar days.

## What the archive shows

| Date in 2025 | Usable pixels | Candidates | Decision |
| --- | ---: | ---: | --- |
| 11 August | 9,235 | 33 | Release 0.36%. |
| 13 August | 0 | Unknown | Withhold. No usable water. |
| 16 August | 5 | 4 | Withhold. Only 0.05% coverage. |
| 26 August | 8,175 | 3,700 | Inspect 45.26%, covering 1.4800 km² of 3.2700 km² observed. |

The trial cutoffs were chosen after looking at the example imagery so the class could see different outcomes. They have no local field calibration. Suspended sediment, glint, shallow water, adjacency, atmospheric correction and errors in SCL can change the index. SCL can also exclude real surface scums. Look at nearby dates and independent observations. A candidate does not establish a bloom, species, toxin concentration or water safety. A future validation would compare several thresholds against independent field samples and hold out a season.

The archive is processed retrospectively. All ages are measured at the close of the selected UTC period using acquisition dates. A period report uses the latest verified evidence for those acquisitions. It cannot reconstruct which files had arrived at that historical moment. In particular, do not report the interval from 2025 acquisition to classroom processing as operational latency.

## Sources and credit

Contains modified Copernicus Sentinel data 2024 and 2025. Element 84 Earth Search provided the Collection 1 assets. Each data directory contains the original STAC item, asset URLs, range transfer records, calibration and SHA256 checksums of the downloaded subsets.

- [Collection 1 catalogue](https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a)
- [26 August 2025 STAC item](https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/S2B_T17TLG_20250826T162155_L2A)
- [Copernicus band and scene classification documentation](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/S2L2A.html)
- [Mishra and Mishra, 2012, Remote Sensing of Environment 117, 394–406](https://doi.org/10.1016/j.rse.2011.10.016). The index concept is adapted here to Sentinel-2 B05 and B04. No published concentration regression is applied.
