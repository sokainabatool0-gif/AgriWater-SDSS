# Analysis pipeline

The geospatial analysis itself (criteria C1–C4, correlation check, scenario MCDA, sensitivity, robustness) was built and run in the **Google Earth Engine Code Editor** (JavaScript), producing the six GeoTIFF exports described in [`docs/data_sources.md`](../docs/data_sources.md). That GEE code is the authoritative source of the analysis and isn't reproduced here — see [`docs/methodology.md`](../docs/methodology.md) for the exact formulas, thresholds, and percentiles it used.

What *is* in this folder is the one step between "GEE exports" and "web app": converting five of the six GeoTIFFs into the compact PNG rasters the frontend loads.

## `convert_rasters.py`

```bash
pip install rasterio numpy pillow
python convert_rasters.py --input ../data --output ../web/data
```

Reads the four criterion GeoTIFFs and the 4-band MCDA scenario raster, and writes eight 16-bit-precision PNGs (`c1.png` … `priority_resilience.png`) plus `metadata.json` (grid bounds, pixel size, per-band statistics, scenario weights, and the 80th-percentile robustness thresholds).

The converter ships the four scenario score rasters. The browser derives scenario mean, SD, range, and robustness count from those scores and the thresholds in `metadata.json`. Score quantization can affect robustness classifications close to a cutoff.

### Raster input requirements

Install Rasterio to run the converter. All inputs must share the C1 raster's EPSG:4326 CRS, dimensions, and north-up square-degree grid. The converter reads each band's GDAL mask and nodata value and treats non-finite values as missing before encoding alpha. The standalone LZW decoder is retained as a utility.

### Regression checks

From the repository root, run `PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests -v` with the converter dependencies installed.

For the optional browser check, install Python Playwright and Chromium, start the static server as described in the root README, then run `python tests/check_raster_browser.py`. Set `AGRIWATER_TEST_URL` for another server URL, `CHROMIUM_EXECUTABLE` for a system Chromium binary, or `LEAFLET_ASSETS` to a directory containing the versioned Leaflet 1.9.4 CSS and JavaScript when testing without CDN access. The test exercises the analytical layers independently of basemap tiles and fonts.
