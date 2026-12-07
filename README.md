# TerraWater Atlas

**Mapping agricultural water priorities with Earth observation and interactive scenario analysis.**

For the Khanewal District, Punjab, Pakistan case study, explore how water consumption, water productivity, vegetation condition, and rainfall deficit shape the 2024 priority map. Compare four weighting scenarios or adjust the weights to see where priorities change.

[Live demo](https://terrawater-atlas.crisp-emu-7308.chatgpt.site) · [Methodology](docs/methodology.md) · [Data sources](docs/data_sources.md) · [Run locally](#running-locally)

![TerraWater Atlas dashboard showing the 2024 Balanced priority scenario for Khanewal District](docs/screenshots/dashboard.jpg)

## Research question

> How can Earth-observation-derived water consumption, water productivity, vegetation condition and climatic water deficit be integrated within an interactive spatial decision-support system to identify robust agricultural water-management priorities in Khanewal District, Pakistan?
>
> *Secondary: how sensitive are identified priority areas to alternative decision-maker preferences and criterion weights?*

## Study area

Khanewal District, Punjab, Pakistan (boundary: FAO/GAUL/2015/level2). Analysis is restricted to agricultural land — cells where ESA WorldCover 2021 cropland fraction ≥ 50% — on a ~109 m grid inherited from the WaPOR Level-2 product.

## Workflow

```
Earth Observation Data
        ↓
Agricultural Mask (ESA WorldCover, cropland fraction ≥ 50%)
        ↓
Four Decision Criteria (C1–C4, each normalized 0–1)
        ↓
Correlation / Redundancy Assessment
        ↓
Scenario-Based MCDA (4 analytical weighting perspectives)
        ↓
Sensitivity Analysis (mean / SD / range across scenarios)
        ↓
Robustness Analysis (agreement across scenarios)
        ↓
Interactive SDSS
```

## Earth observation indicators

| | Criterion | Source | Meaning |
|---|---|---|---|
| C1 | AETI Pressure | FAO WaPOR v3 L2 AETI, 2024 | Agricultural water-consumption pressure |
| C2 | WP Concern | FAO WaPOR v3 L2 NPP + AETI, 2024 | NPP-based water-productivity concern (carbon production per unit water; **not** crop yield) |
| C3 | Vegetation Deficit | Sentinel-2 SR Harmonized, 2024 vs. 2019–2023 | Vegetation-condition deficit against its own recent seasonal baseline |
| C4 | Rainfall Deficit | CHIRPS v3 Pentad, 2024 vs. 1991–2020 | Seasonal rainfall deficit (Rabi/Kharif, whichever is worse) |

All four share the same direction — 0 = relatively low concern, 1 = relatively high concern — so they can be combined directly. Full normalization formulas are in [docs/methodology.md](docs/methodology.md).

Pairwise correlation among the four criteria was checked before combining them (n = 3,092): the strongest relationship was C1↔C2 at **r ≈ 0.334**, not high enough to justify dropping either. All four criteria were retained.

## Scenario-based decision analysis

The multicriteria decision analysis (MCDA) compares four weighting perspectives: Balanced, Water Pressure, Productivity, and Resilience. Each preset represents an analytical scenario.

- **Common valid area in the web rasters:** 3,400.82 km².
- **Robust high-priority area:** 608.49 km² (**17.89% by area**). These cells meet the published high-priority cutoff in at least three of four scenarios.

These estimates sum full raster cells on the WGS84 ellipsoid. See the [methodology and reproduction command](docs/methodology.md#robustness-analysis).

The mean per-cell standard deviation across scenario scores is approximately 0.043. The sensitivity layers show where scores vary more across the four presets.

## Explore the atlas

Explore the four indicators, compare scenarios, and inspect the values behind each map:

- View each criterion (C1–C4) individually, with a continuous legend
- Switch between the four predefined MCDA scenarios and see their actual weights
- Build **custom weights** with sliders and see the real weighted combination recomputed live, client-side
- View robustness count (0–4) and the robust high-priority mask
- View scenario score standard deviation / range as a sensitivity layer
- Inspect criterion and scenario values at a selected location, with missing values identified per layer

## Walk through a priority decision

1. Open **Balanced** and inspect the map near **30.43192° N, 71.64002° E** in western Khanewal. This cell scores **0.64** under Balanced weights. Its strongest normalized signals are vegetation deficit (**0.90**) and water productivity concern (**0.87**).
2. Switch to **Robust high-priority**. The cell meets the published cutoffs in **three of four presets**. It clears the Balanced, Productivity, and Resilience cutoffs. Its Water Pressure score is **0.60**, below that preset's **0.66** cutoff.
3. Set custom weights to **45% AETI, 25% productivity, 15% vegetation, and 15% rainfall**. Apply the weights to see the custom score of **0.60** at the selected cell. Preset agreement continues to describe the four published scenarios.

## Architecture

Leaflet displays eight 999 × 852 PNG rasters from `web/data/`. The browser decodes the scores, calculates custom priorities and scenario agreement, and renders the result on the map. Python scripts prepare the rasters and reproduce the published area statistics.

```
web/            static site: index.html, css/, js/, data/*.png + metadata.json
docs/           methodology, data sources, screenshots
data/           notes on the original GEE-exported GeoTIFFs (not committed in full)
analysis/       raster conversion and area reproduction scripts
```

## Running locally

```bash
cd web
python3 -m http.server 8000
# open http://localhost:8000
```

No build step, no dependencies to install — Leaflet is loaded from a CDN.

## Deployment

Any static host works: point it at `web/` as the site root (Vercel, Netlify, Cloudflare Pages, or GitHub Pages all work with zero configuration since there's no build step).

## License

See [LICENSE](LICENSE).
