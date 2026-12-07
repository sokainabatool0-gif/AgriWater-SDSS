"""Convert the five Khanewal input GeoTIFFs into compact, web-ready PNG
rasters + metadata.json for the AgriWater-SDSS web app.

Each output band is encoded as a 16-bit-precision RGBA PNG:
  R = high byte, G = low byte of round(value * 65535)   (value in [0, 1])
  B = unused
  A = 255 where the cell is inside the agricultural mask, else 0 (nodata)

This preserves ~1e-5 precision on the original 0-1 normalized floats and
lets the browser decode with the native <canvas> PNG decoder — no extra
JS decompression library needed. Only C1-C4 and the four MCDA scenario
priority bands are exported: Scenario_Mean_Priority, Scenario_Priority_SD,
Scenario_Priority_Range and Robustness_Count are all exactly derivable
from the four scenario priority bands plus their documented 80th-
percentile thresholds (see docs/methodology.md), so they're recomputed
client-side instead of shipped as a ninth raster.

Usage:
    pip install rasterio numpy pillow
    python convert_rasters.py --input data/ --output web/data/
"""
import argparse
import json
import os

import numpy as np
from PIL import Image

import rasterio


THRESHOLDS = {
    "Balanced": 0.6288759,
    "WaterPressure": 0.6601305,
    "Productivity": 0.6210397,
    "Resilience": 0.6210485,
}
SCENARIO_WEIGHTS = {
    "Balanced": {"C1": 0.25, "C2": 0.25, "C3": 0.25, "C4": 0.25},
    "WaterPressure": {"C1": 0.45, "C2": 0.25, "C3": 0.15, "C4": 0.15},
    "Productivity": {"C1": 0.20, "C2": 0.45, "C3": 0.20, "C4": 0.15},
    "Resilience": {"C1": 0.15, "C2": 0.15, "C3": 0.35, "C4": 0.35},
}


def read_band_rasterio(path, band_index=1, expected_grid=None):
    with rasterio.open(path) as src:
        transform = src.transform
        if src.crs != rasterio.crs.CRS.from_epsg(4326):
            raise ValueError(f"{path}: expected EPSG:4326, got {src.crs}")
        if (
            transform.b != 0 or transform.d != 0
            or transform.a <= 0 or transform.e != -transform.a
            or not np.isfinite(tuple(transform)).all()
        ):
            raise ValueError(f"{path}: expected a north-up grid with square degree cells")

        grid = (src.width, src.height, src.crs, transform)
        if expected_grid is not None and grid != expected_grid:
            raise ValueError(f"{path}: grid does not match the C1 reference raster")

        band = src.read(band_index, masked=True, out_dtype="float32")
        values = band.filled(np.nan)
        # An explicit GDAL mask can take precedence over scalar nodata metadata.
        nodata = src.nodatavals[band_index - 1]
        if nodata is not None:
            values[values == nodata] = np.nan
        values[~np.isfinite(values)] = np.nan
    return values, grid


def to_png_rgba16(arr, path):
    mask = np.isfinite(arr)
    v = np.clip(np.where(mask, arr, 0.0), 0, 1)
    q = np.round(v * 65535).astype(np.uint32)
    R = (q >> 8).astype(np.uint8)
    G = (q & 0xFF).astype(np.uint8)
    B = np.zeros_like(R)
    A = np.where(mask, 255, 0).astype(np.uint8)
    Image.fromarray(np.stack([R, G, B, A], axis=-1), mode="RGBA").save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="data")
    ap.add_argument("--output", default="web/data")
    args = ap.parse_args()

    c1, grid = read_band_rasterio(os.path.join(args.input, "Khanewal_C1_AETI_Pressure_L2_2024.tif"))
    c2, _ = read_band_rasterio(os.path.join(args.input, "Khanewal_C2_Water_Productivity_Concern_L2_2024.tif"), expected_grid=grid)
    c3, _ = read_band_rasterio(os.path.join(args.input, "Khanewal_C3_Vegetation_Condition_Deficit_2024.tif"), expected_grid=grid)
    c4, _ = read_band_rasterio(os.path.join(args.input, "Khanewal_C4_Seasonal_Rainfall_Deficit_2024.tif"), expected_grid=grid)

    scenario_path = os.path.join(args.input, "Khanewal_MCDA_Priority_Scenarios_2024.tif")
    scen = {}
    for band_index, name in enumerate(SCENARIO_WEIGHTS, start=1):
        scen[name], _ = read_band_rasterio(scenario_path, band_index, expected_grid=grid)

    bands = {
        "c1": c1, "c2": c2, "c3": c3, "c4": c4,
        "priority_balanced": scen["Balanced"],
        "priority_waterpressure": scen["WaterPressure"],
        "priority_productivity": scen["Productivity"],
        "priority_resilience": scen["Resilience"],
    }

    stats = {}
    for name, arr in bands.items():
        valid = arr[np.isfinite(arr)]
        if valid.size == 0:
            raise ValueError(f"{name}: raster has no valid cells")
        stats[name] = {
            "min": float(valid.min()), "max": float(valid.max()), "mean": float(valid.mean()),
            "p5": float(np.percentile(valid, 5)), "p50": float(np.percentile(valid, 50)),
            "p95": float(np.percentile(valid, 95)),
        }
    os.makedirs(args.output, exist_ok=True)
    for name, arr in bands.items():
        out_path = os.path.join(args.output, f"{name}.png")
        to_png_rgba16(arr, out_path)
        stats[name]["png_bytes"] = os.path.getsize(out_path)
        print(f"wrote {out_path}  ({os.path.getsize(out_path)/1e6:.2f} MB)")

    width, height, _, transform = grid
    west, north = transform * (0, 0)
    east, south = transform * (width, height)
    meta = {
        "width": width, "height": height,
        "bounds": {"south": south, "west": west, "north": north, "east": east},
        "pixelSizeDeg": transform.a,
        "originLon": west, "originLat": north,
        "stats": stats,
        "thresholds": THRESHOLDS,
        "scenarioWeights": SCENARIO_WEIGHTS,
    }
    with open(os.path.join(args.output, "metadata.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("wrote metadata.json")


if __name__ == "__main__":
    main()
