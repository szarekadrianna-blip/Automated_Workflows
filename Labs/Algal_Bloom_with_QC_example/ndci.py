"""EO Processing 1.4 personal product. All inputs are already calibrated and aligned."""

import numpy as np

from eo_processing.products import ProductResult


class NDCI:
    name = "ndci"
    version = "1.0.0"
    required_bands = ("red", "rededge1")
    output_roles = ("index", "candidate")
    primary_role = "index"
    nominal_range = (-1.0, 1.0)
    default_parameters = {"epsilon": 0.005, "threshold": 0.03}

    def calculate(self, bands, valid, parameters, pixel_area_m2):
        red = bands["red"].astype("float64")  # B04, averaged onto the 20 m grid
        edge = bands["rededge1"].astype("float64")  # B05, native 20 m
        threshold = parameters["threshold"]
        if not -1 <= threshold <= 1:
            raise ValueError("NDCI threshold must lie in [-1, 1]")

        # 'valid' already includes the AOI and the configured SCL water mask.
        # Avoid ratios from negative reflectance or a very small sum.
        usable = valid & np.isfinite(red) & np.isfinite(edge)
        usable &= (red > 0) & (edge > 0) & (red + edge > parameters["epsilon"])
        index = np.full(red.shape, np.nan, dtype="float32")
        np.divide(edge - red, edge + red, out=index, where=usable)

        # The candidate map is 1 or 0 on observed pixels only. Unknown stays NaN.
        candidate = np.full(red.shape, np.nan, dtype="float32")
        candidate[usable] = index[usable] > np.float32(threshold)
        n = int(usable.sum())
        k = int(np.count_nonzero(candidate == 1))
        metrics = {
            "threshold": threshold,
            "median_ndci": float(np.median(index[usable])) if n else None,
            "candidate_pixels": k if n else None,
            "candidate_area_km2": k * pixel_area_m2 / 1e6 if n else None,
            "observed_area_km2": n * pixel_area_m2 / 1e6,
            "candidate_fraction": k / n if n else None,
        }
        return ProductResult({"index": index, "candidate": candidate}, metrics)


PRODUCT = NDCI()
