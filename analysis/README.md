# Analysis pipeline

The geospatial analysis itself (criteria C1–C4, correlation check, scenario MCDA, sensitivity, robustness) was built and run in the **Google Earth Engine Code Editor** (JavaScript), producing the six GeoTIFF exports described in [`docs/data_sources.md`](../docs/data_sources.md). That GEE code is the authoritative source of the analysis and isn't reproduced here — see [`docs/methodology.md`](../docs/methodology.md) for the exact formulas, thresholds, and percentiles it used.

What *is* in this folder is the one step between "GEE exports" and "web app": converting the six GeoTIFFs into the compact PNG rasters the frontend loads.

## `convert_rasters.py`

```bash
pip install rasterio numpy pillow
python convert_rasters.py --input ../data --output ../web/data
```

Reads the four criterion GeoTIFFs and the 4-band MCDA scenario raster, and writes eight 16-bit-precision PNGs (`c1.png` … `priority_resilience.png`) plus `metadata.json` (grid bounds, pixel size, per-band statistics, scenario weights, and the 80th-percentile robustness thresholds).

It deliberately does **not** convert the Sensitivity raster (`Scenario_Mean_Priority`, `Scenario_Priority_SD`, `Scenario_Priority_Range`, `Robustness_Count`) — those four values are exactly reproducible from the four scenario priority rasters plus the thresholds in `metadata.json`, and the web app recomputes them client-side. This was checked band-for-band against the original exported Sensitivity raster (100.00% match on Mean/SD/Range, 99.998% exact match on Robustness_Count with the rest differing by at most 1 count due to floating-point rounding at the exact percentile boundary) before deciding to skip shipping it separately.

### If `rasterio`/GDAL isn't available

`convert_rasters.py` falls back automatically to `lzw_decoder.py`, a small pure-Python TIFF-variant LZW decompressor, for reading the tiled GeoTIFFs without any geospatial C libraries installed. This is only there because that was this repo's own build environment; if you have rasterio, it's used automatically and is preferred (faster, handles more TIFF variants).
