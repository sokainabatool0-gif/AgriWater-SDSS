# AgriWater-SDSS

**A web-based spatial decision support system for agricultural water-stress and resilience planning — Khanewal District, Punjab, Pakistan.**

*(Add your deployed URL here once live)* · [Methodology](docs/methodology.md) · [Data sources](docs/data_sources.md)

*(Add a screenshot of the deployed app to `docs/screenshots/` and link it here.)*

## The problem

Agricultural water management decisions in Punjab are usually made from a single lens — how much water a crop used, how it looks from space, or how much rain fell — rather than from these indicators integrated together, and rarely with any sense of how much a "priority area" map actually depends on the weighting choices behind it.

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
Interactive SDSS  ← you are here
```

## The four decision criteria

| | Criterion | Source | Meaning |
|---|---|---|---|
| C1 | AETI Pressure | FAO WaPOR v3 L2 AETI, 2024 | Agricultural water-consumption pressure |
| C2 | WP Concern | FAO WaPOR v3 L2 NPP + AETI, 2024 | NPP-based water-productivity concern (carbon production per unit water; **not** crop yield) |
| C3 | Vegetation Deficit | Sentinel-2 SR Harmonized, 2024 vs. 2019–2023 | Vegetation-condition deficit against its own recent seasonal baseline |
| C4 | Rainfall Deficit | CHIRPS v3 Pentad, 2024 vs. 1991–2020 | Seasonal rainfall deficit (Rabi/Kharif, whichever is worse) |

All four share the same direction — 0 = relatively low concern, 1 = relatively high concern — so they can be combined directly. Full normalization formulas are in [docs/methodology.md](docs/methodology.md).

Pairwise correlation among the four criteria was checked before combining them (n = 3,092): the strongest relationship was C1↔C2 at **r ≈ 0.334**, not high enough to justify dropping either. All four criteria were retained.

## Scenario-based MCDA, not a single "optimal" map

Rather than asserting one correct set of weights, four **analytical preference scenarios** were defined (Balanced, Water-Pressure emphasis, Productivity emphasis, Resilience emphasis) — deliberately *not* stakeholder-derived weights, but a way to test how much the answer moves under reasonable alternative perspectives.

- **Common valid area in the web rasters:** 3,400.82 km².
- **Robust high-priority area:** 608.49 km² (**17.89% by area**). These cells meet the published high-priority cutoff in at least three of four scenarios.

These estimates sum full raster cells on the WGS84 ellipsoid. See the [methodology and reproduction command](docs/methodology.md#robustness-analysis).

Most locations are fairly stable across scenarios (mean scenario standard deviation ≈ 0.043); a smaller subset is materially more sensitive to which perspective is chosen — the app's sensitivity layers show exactly where.

## The application

An interactive Web-GIS built on the actual exported analysis rasters — no placeholder polygons, no illustrative priority areas. It lets you:

- View each criterion (C1–C4) individually, with a continuous legend
- Switch between the four predefined MCDA scenarios and see their actual weights
- Build **custom weights** with sliders and see the real weighted combination recomputed live, client-side
- View robustness count (0–4) and the robust high-priority mask
- View scenario score standard deviation / range as a sensitivity layer
- Inspect criterion and scenario values at a selected location, with missing values identified per layer

See [docs/methodology.md](docs/methodology.md) for exactly how each displayed layer is computed, including which layers are decoded directly from the exported GeoTIFFs and which (scenario mean/SD/range/robustness) are recomputed in the browser from the four real scenario rasters. The shipped scores are quantized, so classifications close to a cutoff can differ from the full-precision exports.

## Architecture

The whole dataset is ~999×852 pixels (~16 MB as GeoTIFF, ~7 MB packed as PNG) — small enough to load entirely into the browser. There is no backend, no tile server, and no COG/tiling pipeline: eight rasters are shipped as 16-bit-precision PNGs (`web/data/`), decoded to typed arrays on load, and rendered to canvas with client-side colormaps. Custom-weight recombination is a plain weighted sum over ~330k valid cells — sub-millisecond in JavaScript.

```
web/            static site: index.html, css/, js/, data/*.png + metadata.json
docs/           methodology, data sources, screenshots
data/           notes on the original GEE-exported GeoTIFFs (not committed in full)
analysis/       notes on the Earth Engine analysis pipeline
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

## Terminology used deliberately in this project

- "agricultural water-consumption pressure" (C1), not "water stress" or "drought"
- "NPP-based water productivity" (C2), not "crop-yield water productivity" — actual harvested yield was not used
- "vegetation-condition deficit" (C3), not "crop stress" — negative NDVI departures can also reflect delayed planting, rotation, harvesting timing, or management, not only stress
- "seasonal rainfall deficit" (C4), described with its true ~5.6 km native information resolution, not implied field-scale rainfall
- "analytical preference scenarios," not "stakeholder priorities" or "optimal weights"
- "robust high-priority area," a defined threshold (≥3 of 4 scenarios), not "confirmed" anything

## License

See [LICENSE](LICENSE).
