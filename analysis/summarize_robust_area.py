"""Reproduce full-cell robustness statistics from the published web rasters."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def summarize(data_dir):
    metadata = json.loads((data_dir / "metadata.json").read_text())
    height, width = metadata["height"], metadata["width"]
    common = np.ones((height, width), dtype=bool)
    votes = np.zeros((height, width), dtype=np.uint8)
    if len(metadata["thresholds"]) != 4:
        raise ValueError("Expected four scenario thresholds")
    for scenario, threshold in metadata["thresholds"].items():
        path = data_dir / f"priority_{scenario.lower()}.png"
        with Image.open(path) as image:
            if image.size != (width, height) or image.mode != "RGBA":
                raise ValueError(f"{path}: expected an RGBA raster on the published grid")
            pixels = np.array(image, dtype=np.uint16)
        common &= pixels[:, :, 3] > 0
        score = (pixels[:, :, 0] * 256 + pixels[:, :, 1]) / 65535
        # Match the browser's Float32 storage and double-precision comparison.
        votes += score.astype(np.float32).astype(np.float64) >= threshold
    robust = common & (votes >= 3)

    # Integrate the WGS84 ellipsoid surface element between the latitude
    # edges of each row. All cells in a row have the same longitude span.
    semi_major_m = 6378137.0
    flattening = 1 / 298.257223563
    eccentricity_sq = flattening * (2 - flattening)
    eccentricity = np.sqrt(eccentricity_sq)
    step = np.deg2rad(metadata["pixelSizeDeg"])
    lat_edges = np.deg2rad(metadata["bounds"]["north"]) - np.arange(height + 1) * step
    sin_lat = np.sin(lat_edges)
    integral = (
        sin_lat / (1 - eccentricity_sq * sin_lat**2)
        + np.arctanh(eccentricity * sin_lat) / eccentricity
    ) / 2
    row_area = -np.diff(integral) * semi_major_m**2 * (1 - eccentricity_sq) * step / 1e6

    common_count, robust_count = int(common.sum()), int(robust.sum())
    if common_count == 0:
        raise ValueError("The scenario rasters have no common valid cells")
    common_area = float(row_area @ common.sum(axis=1))
    robust_area = float(row_area @ robust.sum(axis=1))
    return {
        "common_valid_cells": common_count,
        "robust_cells": robust_count,
        "robust_cell_percent": 100 * robust_count / common_count,
        "common_valid_area_km2": common_area,
        "robust_area_km2": robust_area,
        "robust_area_percent": 100 * robust_area / common_area,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("web/data"))
    print(json.dumps(summarize(parser.parse_args().data_dir), indent=2))
