# Methodology

## Spatial framework

- **Study boundary:** Khanewal District, Punjab, Pakistan — `FAO/GAUL/2015/level2`, `ADM0_NAME=Pakistan`, `ADM1_NAME=Punjab`, `ADM2_NAME=Khanewal District`.
- **Analytical grid:** ~109 m, EPSG:4326, inherited from the WaPOR Level-2 grid.
- Every criterion is exported/aligned on this common grid, but that alignment does not mean every criterion carries 109 m information content — see the C4 caveat below.

## Agricultural mask

ESA WorldCover 2021 v200, cropland class `40`. The native 10 m cropland map was aggregated to the WaPOR grid as fractional cropland; a cell is considered agricultural when `crop_fraction >= 0.50`. All criteria and MCDA outputs concern this agricultural mask only, not the full district.

## C1 — AETI Pressure

**Meaning:** agricultural water-consumption pressure.

**Source:** FAO WaPOR v3, Level-2 AETI (`projects/UNFAO/wapor/v3/L2-AETI-D`). Dekadal AETI converted to actual dekadal totals and summed across 2024.

Agricultural annual AETI statistics: P5 = 520.064 mm, P50 = 904.042 mm, P95 = 1175.802 mm.

```
C1 = clamp((AETI - 520.064) / (1175.802 - 520.064), 0, 1)
```

0 = relatively low water-consumption pressure, 1 = relatively high.

## C2 — NPP-Based Water Productivity Concern

**Meaning:** poor production relative to water consumption. Described as *NPP-based* or *carbon-production* water productivity — **not** crop-yield water productivity, since actual harvested yield was not used.

**Sources:** WaPOR L2 AETI + WaPOR L2 NPP (`projects/UNFAO/wapor/v3/L2-NPP-D`).

```
WP = Annual NPP / Annual AETI   [kg C / m³]
```

Observed WP percentiles: P5 = 0.47275764, P50 = 0.636743, P95 = 0.76941050 kg C/m³.

```
C2 = 1 - clamp((WP - 0.47275764) / (0.76941050 - 0.47275764), 0, 1)
```

0 = relatively high water productivity / low concern, 1 = relatively low water productivity / high concern.

## C3 — Vegetation Condition Deficit

**Meaning:** where 2024 vegetation condition fell below its own recent seasonal baseline. Deliberately **not** called "crop stress" — negative departures can also reflect delayed planting, crop rotation, harvesting timing, phenological differences, or management, not only stress.

**Source:** Sentinel-2 SR Harmonized (`COPERNICUS/S2_SR_HARMONIZED`). Target year 2024; baseline 2019–2023; year divided into 24 half-month periods; NDVI computed per period.

```
Deficit_t = max(BaselineMedianNDVI_t - NDVI2024_t, 0)
D = mean(valid seasonal deficits)
```

Quality control required at least 18/24 valid periods.

Raw deficit percentiles: P5 = 0.0137953057, P50 = 0.0449091900, P95 = 0.1191099317.

```
C3 = clamp((D - 0.0137953057) / (0.1191099317 - 0.0137953057), 0, 1)
```

0 = little vegetation-condition deficit, 1 = strong deficit.

## C4 — Seasonal Rainfall Deficit

**Source:** CHIRPS v3 Pentad (`UCSB-CHC/CHIRPS/V3/PENTAD`). Target 2024; climatological baseline 1991–2020. Two seasonal contexts evaluated — Rabi-related (Jan–Apr, Nov–Dec) and Kharif-related (May–Oct):

```
relative_deficit = max((climatology - rainfall_2024) / climatology, 0)
C4_raw = max(Rabi deficit, Kharif deficit)
```

2024 was Rabi-dry (42.53 mm vs. 56.51 mm climatology) and Kharif-wet relative to climatology.

Raw C4 percentiles: P5 = 0, P50 = 0.21591, P95 = 0.44805.

```
C4 = clamp(D / 0.4480497837, 0, 1)
```

0 = little/no seasonal rainfall deficit, 1 = strong deficit.

> **Resolution caveat:** CHIRPS has ~0.05°/~5.6 km native information resolution. C4 is aligned/exported to the 109 m master grid for integration with the other criteria only — this does **not** create 109 m rainfall observations, and the application states this explicitly wherever C4 is shown.

## Redundancy check

Pairwise Pearson correlation over a common valid agricultural sample (n = 3,092):

| Pair | r |
|---|---|
| C1 vs C2 | 0.3339 |
| C1 vs C3 | 0.0246 |
| C1 vs C4 | 0.2333 |
| C2 vs C3 | 0.1345 |
| C2 vs C4 | 0.2625 |
| C3 vs C4 | 0.1159 |

No pair is high enough to justify dropping a criterion (C1↔C2 ≈ 0.334 is expected, since AETI feeds into the WP calculation). All four criteria were retained; weights were **not** derived from correlation — it served only as a redundancy diagnostic.

## MCDA — weighted linear combination

```
Priority = w1·C1 + w2·C2 + w3·C3 + w4·C4
```

Four analytical preference scenarios (not stakeholder-derived):

| Scenario | C1 | C2 | C3 | C4 |
|---|---|---|---|---|
| Balanced | 0.25 | 0.25 | 0.25 | 0.25 |
| Water-Pressure emphasis | 0.45 | 0.25 | 0.15 | 0.15 |
| Productivity emphasis | 0.20 | 0.45 | 0.20 | 0.15 |
| Resilience emphasis | 0.15 | 0.15 | 0.35 | 0.35 |

Rather than an arbitrary universal cutoff (e.g. priority > 0.6), each scenario's own 80th-percentile threshold defines its top-20% high-priority set, so rankings stay comparable across scenarios despite different score distributions:

| Scenario | 80th-pct threshold |
|---|---|
| Balanced | 0.6288759 |
| Water Pressure | 0.6601305 |
| Productivity | 0.6210397 |
| Resilience | 0.6210485 |

## Robustness analysis

For every agricultural cell, **Robustness Count** = number of scenarios (0–4) whose top-20% set includes that cell. **Robust high-priority** := Robustness Count ≥ 3.

| Measure | Previously reported Earth Engine result | Published web rasters |
|---|---:|---:|
| Common valid area | 3,380.56 km² | 3,400.82 km² |
| Robust high-priority area | 605.35 km² | 608.49 km² |
| Robust share by area | 17.91% | 17.89% |

The web-raster calculation uses cells valid in all four scenario PNGs and counts a scenario vote when its decoded score meets or exceeds the corresponding published threshold. **59,629 of 332,828 common valid cells (17.916% by cell count)** meet the three-vote rule. The area calculation sums the full raster cell footprints on the WGS84 ellipsoid. It applies no boundary or cropland-fraction weighting beyond the encoded validity mask.

Run `python analysis/summarize_robust_area.py` from the repository root with NumPy and Pillow installed to reproduce the web-raster results. The final Earth Engine robustness reduction is unavailable, so the difference in absolute area remains unresolved.

## Sensitivity analysis

For every cell, the four scenario priority scores are summarized as mean, standard deviation, and range:

| | Mean | Median | P75 | P95 | Max |
|---|---|---|---|---|---|
| Scenario mean priority | 0.4777 | 0.4727 | 0.5977 | 0.7772 | — |
| Scenario SD | 0.0429 | 0.0395 | 0.0562 | 0.0855 | 0.1544 |
| Scenario range | 0.1154 | 0.1064 | 0.1514 | 0.2295 | 0.3970 |

Most agricultural locations show stable priority scores under reasonable reweighting; a smaller subset is more sensitive to the assumed decision preferences — this is exactly what the SD/range layers in the app visualize.

## What the app computes vs. what it decodes

The app ships eight rasters as PNGs: C1–C4 and the four scenario priority layers (Balanced, Water Pressure, Productivity, Resilience). **Scenario mean, SD, range, and Robustness Count are recomputed in the browser** from those four scenario rasters plus the documented 80th-percentile thresholds above. The PNG scores are quantized, so cells close to a cutoff can classify differently from the original full-precision outputs. The published web-raster summary uses the same score decoding and cutoff comparison as the browser.
