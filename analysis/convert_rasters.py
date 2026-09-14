"""Convert the six Khanewal GeoTIFF exports into compact, web-ready PNG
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
    pip install rasterio numpy pillow   # or see lzw_decoder.py fallback
    python convert_rasters.py --input data/ --output web/data/
"""
import argparse
import json
import os

import numpy as np
from PIL import Image

try:
    import rasterio

    HAVE_RASTERIO = True
except ImportError:
    HAVE_RASTERIO = False
    from lzw_decoder import lzw_decode
    import tifffile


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


def read_band_rasterio(path, band_index=1):
    with rasterio.open(path) as src:
        arr = src.read(band_index).astype(np.float32)
        nodata = src.nodata
        if nodata is not None:
            arr = np.where(arr == nodata, np.nan, arr)
        transform = src.transform
        h, w = arr.shape
        west, north = transform * (0, 0)
        east, south = transform * (w, h)
        pixel_size = transform.a
    return arr, {"width": w, "height": h, "west": west, "north": north,
                 "east": east, "south": south, "pixel_size": pixel_size}


def read_band_fallback(path, band_index=0):
    """Pure-Python fallback for tiled, LZW-compressed float32 GeoTIFFs,
    used when rasterio/GDAL isn't available."""
    tf = tifffile.TiffFile(path)
    p = tf.pages[0]
    W, H = p.tags["ImageWidth"].value, p.tags["ImageLength"].value
    spp = p.tags["SamplesPerPixel"].value
    with open(path, "rb") as fh:
        data = fh.read()

    if "TileOffsets" in p.tags:
        offsets = p.tags["TileOffsets"].value
        counts = p.tags["TileByteCounts"].value
        tw, tl = p.tags["TileWidth"].value, p.tags["TileLength"].value
        arr = np.full((H, W, spp), np.nan, dtype=np.float32)
        idx = 0
        tiles_across = (W + tw - 1) // tw
        tiles_down = (H + tl - 1) // tl
        for ty in range(tiles_down):
            for tx in range(tiles_across):
                off, cnt = offsets[idx], counts[idx]
                dec = lzw_decode(data[off:off + cnt])
                tile = np.frombuffer(dec, dtype=np.float32).reshape(tl, tw, spp)
                y0, x0 = ty * tl, tx * tw
                y1, x1 = min(y0 + tl, H), min(x0 + tw, W)
                arr[y0:y1, x0:x1, :] = tile[: y1 - y0, : x1 - x0, :]
                idx += 1
    else:
        raise NotImplementedError("Fallback reader only handles tiled TIFFs")

    band = arr[..., band_index]
    scale = p.tags["ModelPixelScaleTag"].value
    tiepoint = p.tags["ModelTiepointTag"].value
    origin_lon, origin_lat = tiepoint[3], tiepoint[4]
    pixel_size = scale[0]
    geo = {
        "width": W, "height": H,
        "west": origin_lon, "north": origin_lat,
        "east": origin_lon + W * pixel_size,
        "south": origin_lat - H * pixel_size,
        "pixel_size": pixel_size,
    }
    return band, geo


def to_png_rgba16(arr, path):
    mask = ~np.isnan(arr)
    v = np.clip(np.nan_to_num(arr, nan=0.0), 0, 1)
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

    read_single = (lambda p: read_band_rasterio(p)) if HAVE_RASTERIO else (lambda p: read_band_fallback(p, 0))
    read_multi = (lambda p, i: read_band_rasterio(p, i + 1)) if HAVE_RASTERIO else (lambda p, i: read_band_fallback(p, i))

    os.makedirs(args.output, exist_ok=True)

    c1, geo = read_single(os.path.join(args.input, "Khanewal_C1_AETI_Pressure_L2_2024.tif"))
    c2, _ = read_single(os.path.join(args.input, "Khanewal_C2_Water_Productivity_Concern_L2_2024.tif"))
    c3, _ = read_single(os.path.join(args.input, "Khanewal_C3_Vegetation_Condition_Deficit_2024.tif"))
    c4, _ = read_single(os.path.join(args.input, "Khanewal_C4_Seasonal_Rainfall_Deficit_2024.tif"))

    scenario_path = os.path.join(args.input, "Khanewal_MCDA_Priority_Scenarios_2024.tif")
    scen = {}
    for i, name in enumerate(["Balanced", "WaterPressure", "Productivity", "Resilience"]):
        band, _ = read_multi(scenario_path, i)
        scen[name] = band

    bands = {
        "c1": c1, "c2": c2, "c3": c3, "c4": c4,
        "priority_balanced": scen["Balanced"],
        "priority_waterpressure": scen["WaterPressure"],
        "priority_productivity": scen["Productivity"],
        "priority_resilience": scen["Resilience"],
    }

    stats = {}
    for name, arr in bands.items():
        out_path = os.path.join(args.output, f"{name}.png")
        to_png_rgba16(arr, out_path)
        valid = arr[~np.isnan(arr)]
        stats[name] = {
            "min": float(valid.min()), "max": float(valid.max()), "mean": float(valid.mean()),
            "p5": float(np.percentile(valid, 5)), "p50": float(np.percentile(valid, 50)),
            "p95": float(np.percentile(valid, 95)),
        }
        print(f"wrote {out_path}  ({os.path.getsize(out_path)/1e6:.2f} MB)")

    meta = {
        "width": geo["width"], "height": geo["height"],
        "bounds": {"south": geo["south"], "west": geo["west"], "north": geo["north"], "east": geo["east"]},
        "pixelSizeDeg": geo["pixel_size"],
        "originLon": geo["west"], "originLat": geo["north"],
        "stats": stats,
        "thresholds": THRESHOLDS,
        "scenarioWeights": SCENARIO_WEIGHTS,
    }
    with open(os.path.join(args.output, "metadata.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("wrote metadata.json")


if __name__ == "__main__":
    main()
