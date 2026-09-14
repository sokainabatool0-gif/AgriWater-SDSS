# Data sources

| Layer | Dataset | Earth Engine ID | Period |
|---|---|---|---|
| District boundary | FAO GAUL 2015, level 2 | `FAO/GAUL/2015/level2` | — |
| Agricultural mask | ESA WorldCover 2021 v200 (cropland, class 40) | — | 2021 |
| C1 AETI Pressure | FAO WaPOR v3, Level-2 AETI | `projects/UNFAO/wapor/v3/L2-AETI-D` | 2024 |
| C2 WP Concern | FAO WaPOR v3, Level-2 AETI + NPP | `projects/UNFAO/wapor/v3/L2-NPP-D` | 2024 |
| C3 Vegetation Deficit | Sentinel-2 SR Harmonized | `COPERNICUS/S2_SR_HARMONIZED` | 2024 vs. 2019–2023 |
| C4 Rainfall Deficit | CHIRPS v3 Pentad | `UCSB-CHC/CHIRPS/V3/PENTAD` | 2024 vs. 1991–2020 |

## Exported Earth Engine assets

```
projects/cropclassification-503510/assets/Khanewal_C1_AETI_Pressure_L2_2024
projects/cropclassification-503510/assets/Khanewal_C2_Water_Productivity_Concern_L2_2024
projects/cropclassification-503510/assets/Khanewal_C3_Vegetation_Condition_Deficit_2024
projects/cropclassification-503510/assets/Khanewal_C4_Seasonal_Rainfall_Deficit_2024
```

Plus a 4-band MCDA scenario raster (`Priority_Balanced`, `Priority_WaterPressure`, `Priority_Productivity`, `Priority_Resilience`) and a 4-band sensitivity raster (`Scenario_Mean_Priority`, `Scenario_Priority_SD`, `Scenario_Priority_Range`, `Robustness_Count`).

## Resolution honesty

All layers are aligned/exported on the same ~109 m analytical grid, but that does not mean every layer carries 109 m information content:

- C1, C2, C3 (WaPOR- and Sentinel-2-derived) genuinely reflect ~10–100 m-class Earth observation.
- **C4 is CHIRPS-derived and retains its native ~0.05°/~5.6 km information resolution.** Its export to the 109 m grid is for integration with the other three criteria only, and the app states this wherever C4 or any priority score that includes C4 is displayed.

## From raw exports to the web app

The six GeoTIFFs exported from Earth Engine (`data/`, not fully committed to this repo — see `data/README.md`) are converted by a one-time preprocessing step into compact, web-friendly rasters (`web/data/*.png` + `web/data/metadata.json`). The conversion only re-encodes precision (float32 → 16-bit-precision PNG channels) and format — no values are recalculated, resampled, or approximated beyond that quantization (validated to ~3.5 × 10⁻⁶ mean absolute error against the source floats).
