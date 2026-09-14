# Raw analysis outputs

This folder is where the six GeoTIFFs exported from Google Earth Engine live locally:

```
Khanewal_C1_AETI_Pressure_L2_2024.tif
Khanewal_C2_Water_Productivity_Concern_L2_2024.tif
Khanewal_C3_Vegetation_Condition_Deficit_2024.tif
Khanewal_C4_Seasonal_Rainfall_Deficit_2024.tif
Khanewal_MCDA_Priority_Scenarios_2024.tif        (4 bands)
Khanewal_MCDA_Sensitivity_2024.tif               (4 bands)
```

They are **not** committed to version control here (large binary rasters don't belong in git history) — pull them from the Earth Engine assets listed in [`docs/data_sources.md`](../docs/data_sources.md), or from wherever you've archived the original exports (e.g. Google Drive / cloud storage), and place them in this folder.

## Regenerating the web assets

Once the six GeoTIFFs are in this folder, run the conversion script in [`analysis/`](../analysis/README.md) to (re)produce `web/data/*.png` and `web/data/metadata.json`. This is only necessary if the underlying analysis is re-run — the currently committed `web/data/` assets already reflect the 2024 analysis described in the methodology.
