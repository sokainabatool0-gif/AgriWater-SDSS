/* TerraWater Atlas — client-side raster engine
 * All criterion and scenario values are decoded directly from the exported
 * GeoTIFF-derived PNG rasters in /data. Nothing displayed here is simulated —
 * Scenario_Mean / SD / Range / Robustness_Count are recomputed in-browser from
 * the four real scenario priority rasters plus the documented 80th-percentile
 * thresholds. Quantization can affect classifications close to a cutoff.
 */

const DATA_DIR = "data";

const CRITERIA = ["C1", "C2", "C3", "C4"];
const CRIT_FILE = { C1: "c1", C2: "c2", C3: "c3", C4: "c4" };
const CRIT_LABEL = {
  C1: "AETI Pressure",
  C2: "Water productivity concern",
  C3: "Vegetation Deficit",
  C4: "Rainfall Deficit",
};
const SCENARIOS = ["Balanced", "WaterPressure", "Productivity", "Resilience"];
const SCEN_FILE = {
  Balanced: "priority_balanced",
  WaterPressure: "priority_waterpressure",
  Productivity: "priority_productivity",
  Resilience: "priority_resilience",
};
const SCEN_LABEL = {
  Balanced: "Balanced",
  WaterPressure: "Water Pressure",
  Productivity: "Productivity",
  Resilience: "Resilience",
};

let META = null;
let WIDTH = 0, HEIGHT = 0;
let BOUNDS = null;       // Leaflet bounds
let THRESHOLDS = null;

// decoded arrays: value in [0,1] as Float32Array, NaN where invalid
const bandValues = {};   // key -> Float32Array
const bandValid = {};    // key -> Uint8Array (1/0)

let map, currentOverlay = null;
let activeLayerKey = null;
let commonCriterionMask = null;
let inspectedLocation = null;
let customArray = null;  // recomputed on Apply

/* ---------------- PNG -> typed array ---------------- */

function loadPNGBand(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = img.width;
      canvas.height = img.height;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0);
      const { data } = ctx.getImageData(0, 0, img.width, img.height);
      const n = img.width * img.height;
      const values = new Float32Array(n);
      const valid = new Uint8Array(n);
      // PNG was encoded as 16-bit-precision RGBA: R = high byte, G = low byte
      // of a uint16 in [0, 65535] representing the [0,1] value; B unused;
      // A = 255 where the cell is inside the agricultural mask, else 0.
      for (let i = 0; i < n; i++) {
        const r = data[i * 4];
        const g = data[i * 4 + 1];
        const a = data[i * 4 + 3];
        valid[i] = a > 0 ? 1 : 0;
        values[i] = a > 0 ? (r * 256 + g) / 65535 : NaN;
      }
      resolve({ values, valid, width: img.width, height: img.height });
    };
    img.onerror = reject;
    img.src = url;
  });
}

async function loadAllData() {
  const metaResp = await fetch(`${DATA_DIR}/metadata.json`);
  if (!metaResp.ok) throw new Error(`Metadata request failed (${metaResp.status})`);
  META = await metaResp.json();
  WIDTH = META.width;
  HEIGHT = META.height;
  const { south, west, north, east } = META.bounds;
  const step = META.pixelSizeDeg;
  if (!Number.isSafeInteger(WIDTH) || WIDTH <= 0 ||
      !Number.isSafeInteger(HEIGHT) || HEIGHT <= 0 ||
      ![south, west, north, east, step].every(Number.isFinite) || step <= 0 ||
      Math.abs(east - west - WIDTH * step) > step * 1e-6 ||
      Math.abs(north - south - HEIGHT * step) > step * 1e-6) {
    throw new Error("Invalid raster grid metadata");
  }
  THRESHOLDS = META.thresholds;
  BOUNDS = [
    [META.bounds.south, META.bounds.west],
    [META.bounds.north, META.bounds.east],
  ];

  const jobs = [];
  for (const c of CRITERIA) {
    jobs.push(
      loadPNGBand(`${DATA_DIR}/${CRIT_FILE[c]}.png`).then((r) => {
        if (r.width !== WIDTH || r.height !== HEIGHT) {
          throw new Error(`Unexpected raster dimensions for ${c}`);
        }
        bandValues[c] = r.values;
        bandValid[c] = r.valid;
      })
    );
  }
  for (const s of SCENARIOS) {
    jobs.push(
      loadPNGBand(`${DATA_DIR}/${SCEN_FILE[s]}.png`).then((r) => {
        if (r.width !== WIDTH || r.height !== HEIGHT) {
          throw new Error(`Unexpected raster dimensions for ${s}`);
        }
        bandValues[s] = r.values;
        bandValid[s] = r.valid;
      })
    );
  }
  await Promise.all(jobs);

  // Derived: robustness count, mean, SD, range — computed from the four
  // quantized scenario rasters available in this release.
  const n = WIDTH * HEIGHT;
  commonCriterionMask = new Uint8Array(n);
  const robustCount = new Float32Array(n);
  const scenMean = new Float32Array(n);
  const scenSD = new Float32Array(n);
  const scenRange = new Float32Array(n);
  const validAll = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    commonCriterionMask[i] = CRITERIA.every((c) => bandValid[c][i]) ? 1 : 0;
    let ok = true;
    for (const s of SCENARIOS) if (!bandValid[s][i]) { ok = false; break; }
    if (!ok) { robustCount[i] = NaN; scenMean[i] = NaN; scenSD[i] = NaN; scenRange[i] = NaN; continue; }
    validAll[i] = 1;
    let sum = 0, cnt = 0, mn = Infinity, mx = -Infinity;
    for (const s of SCENARIOS) {
      const v = bandValues[s][i];
      sum += v;
      if (v >= THRESHOLDS[s]) cnt++;
      if (v < mn) mn = v;
      if (v > mx) mx = v;
    }
    const mean = sum / SCENARIOS.length;
    let varsum = 0;
    for (const s of SCENARIOS) { const d = bandValues[s][i] - mean; varsum += d * d; }
    scenMean[i] = mean;
    scenSD[i] = Math.sqrt(varsum / SCENARIOS.length);
    scenRange[i] = mx - mn;
    robustCount[i] = cnt;
  }
  bandValues["robustness_count"] = robustCount;
  bandValid["robustness_count"] = validAll;
  bandValues["scenario_sd"] = scenSD;
  bandValid["scenario_sd"] = validAll;
  bandValues["scenario_range"] = scenRange;
  bandValid["scenario_range"] = validAll;
  bandValues["scenario_mean"] = scenMean;
  bandValid["scenario_mean"] = validAll;

  const robustHigh = new Float32Array(n);
  for (let i = 0; i < n; i++) robustHigh[i] = validAll[i] ? (robustCount[i] >= 3 ? 1 : 0) : NaN;
  bandValues["robust_high"] = robustHigh;
  bandValid["robust_high"] = validAll;
}

/* ---------------- Colormaps ---------------- */

// Sequential "concern" ramp: low concern (teal) -> high concern (ochre/red)
const CONCERN_STOPS = [
  [0.00, [27, 77, 62]],
  [0.25, [62, 142, 126]],
  [0.50, [196, 199, 141]],
  [0.75, [217, 137, 76]],
  [1.00, [161, 61, 46]],
];
// Sequential robustness ramp (0-4), same hue family
const ROBUST_COLORS = [
  [234, 241, 240],
  [184, 216, 208],
  [124, 184, 169],
  [62, 142, 126],
  [27, 77, 62],
];
// Binary robust-high ramp
const BINARY_COLORS = { 0: [222, 230, 225, 60], 1: [161, 61, 46, 235] };

function lerpColor(stops, t) {
  t = Math.max(0, Math.min(1, t));
  for (let i = 0; i < stops.length - 1; i++) {
    const [t0, c0] = stops[i];
    const [t1, c1] = stops[i + 1];
    if (t >= t0 && t <= t1) {
      const f = (t - t0) / (t1 - t0 || 1);
      return [
        Math.round(c0[0] + (c1[0] - c0[0]) * f),
        Math.round(c0[1] + (c1[1] - c0[1]) * f),
        Math.round(c0[2] + (c1[2] - c0[2]) * f),
      ];
    }
  }
  return stops[stops.length - 1][1];
}

function continuousColor(v) {
  const [r, g, b] = lerpColor(CONCERN_STOPS, v);
  return [r, g, b, 235];
}
function robustnessColor(count) {
  const idx = Math.max(0, Math.min(4, Math.round(count)));
  const [r, g, b] = ROBUST_COLORS[idx];
  return [r, g, b, 235];
}
function binaryColor(v) {
  return BINARY_COLORS[v >= 0.5 ? 1 : 0];
}

/* ---------------- Layer rendering ---------------- */

const LAYER_DEFS = {
  c1: { kind: "continuous", label: "C1 — AETI Pressure", key: "C1" },
  c2: { kind: "continuous", label: "C2 — Water productivity concern", key: "C2" },
  c3: { kind: "continuous", label: "C3 — Vegetation Deficit", key: "C3" },
  c4: { kind: "continuous", label: "C4 — Rainfall Deficit", key: "C4" },
  priority_balanced: { kind: "continuous", label: "Priority — Balanced", key: "Balanced" },
  priority_waterpressure: { kind: "continuous", label: "Priority — Water Pressure", key: "WaterPressure" },
  priority_productivity: { kind: "continuous", label: "Priority — Productivity", key: "Productivity" },
  priority_resilience: { kind: "continuous", label: "Priority — Resilience", key: "Resilience" },
  custom_priority: { kind: "continuous", label: "Priority — Custom weights", key: "custom_priority" },
  robustness_count: { kind: "robustness", label: "Robustness count (0–4)", key: "robustness_count" },
  robust_high: { kind: "binary", label: "Robust high-priority (≥3 of 4)", key: "robust_high" },
  scenario_sd: { kind: "continuous", label: "Score variation across presets (SD)", key: "scenario_sd", rescale: true },
  scenario_range: { kind: "continuous", label: "Score spread across presets (range)", key: "scenario_range", rescale: true },
};

function mercatorSourceRows(displayHeight) {
  const projection = L.CRS.EPSG3857.projection;
  const north = projection.project(L.latLng(META.bounds.north, 0)).y;
  const south = projection.project(L.latLng(META.bounds.south, 0)).y;
  return Int32Array.from({ length: displayHeight }, (_, row) => {
    const y = north + (south - north) * (row + 0.5) / displayHeight;
    const lat = projection.unproject(L.point(0, y)).lat;
    return Math.floor((META.bounds.north - lat) / META.pixelSizeDeg);
  });
}

function renderLayerToDataURL(layerId) {
  const def = LAYER_DEFS[layerId];
  const values = bandValues[def.key];
  const valid = bandValid[def.key];
  if (!values) return null;

  const canvas = document.createElement("canvas");
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  const ctx = canvas.getContext("2d");
  const imgData = ctx.createImageData(WIDTH, HEIGHT);
  const px = imgData.data;

  let rescaleMax = 1;
  if (def.rescale) {
    let mx = 0;
    for (let i = 0; i < values.length; i++) if (valid[i] && values[i] > mx) mx = values[i];
    rescaleMax = mx || 1;
  }

  for (let i = 0; i < values.length; i++) {
    let rgba;
    if (!valid[i]) {
      rgba = [0, 0, 0, 0];
    } else if (def.kind === "robustness") {
      rgba = robustnessColor(values[i]);
    } else if (def.kind === "binary") {
      rgba = binaryColor(values[i]);
    } else {
      const v = def.rescale ? values[i] / rescaleMax : values[i];
      rgba = continuousColor(v);
    }
    px[i * 4] = rgba[0];
    px[i * 4 + 1] = rgba[1];
    px[i * 4 + 2] = rgba[2];
    px[i * 4 + 3] = rgba[3];
  }
  // Leaflet stretches the overlay in Web Mercator. Sample the geographic
  // grid onto that display grid while retaining native values for queries.
  // Two display rows per source row keep cell centers on the correct row.
  const displayHeight = 2 * HEIGHT;
  const rows = mercatorSourceRows(displayHeight);
  canvas.height = displayHeight;
  const projected = ctx.createImageData(WIDTH, displayHeight);
  const stride = WIDTH * 4;
  rows.forEach((sourceRow, row) => {
    const start = sourceRow * stride;
    projected.data.set(px.subarray(start, start + stride), row * stride);
  });
  ctx.putImageData(projected, 0, 0);
  return { url: canvas.toDataURL("image/png"), rescaleMax };
}

function showLayer(layerId) {
  activeLayerKey = layerId;
  if (layerId === "custom_priority" && !customArray) return;

  if (layerId === "custom_priority") {
    bandValues["custom_priority"] = customArray;
    bandValid["custom_priority"] = commonCriterionMask;
  }

  const result = renderLayerToDataURL(layerId);
  if (!result) return;

  if (currentOverlay) map.removeLayer(currentOverlay);
  currentOverlay = L.imageOverlay(result.url, BOUNDS, { opacity: 1, className: "analysis-raster" }).addTo(map);
  updateLegend(layerId, result.rescaleMax);
}

/* ---------------- Legend ---------------- */

function fmt(v) { return (Math.round(v * 100) / 100).toFixed(2); }

function updateLegend(layerId, rescaleMax) {
  const def = LAYER_DEFS[layerId];
  const titleEl = document.getElementById("legend-title");
  const barEl = document.getElementById("legend-bar");
  const scaleEl = document.getElementById("legend-scale");
  titleEl.textContent = def.label;
  document.getElementById("legend-result").hidden = layerId !== "robust_high";
  const sourceEl = document.getElementById("legend-source");
  sourceEl.hidden = layerId !== "c4";
  sourceEl.textContent = "CHIRPS rainfall · ~5.6 km native resolution";
  scaleEl.classList.remove("categorical");

  if (def.kind === "continuous") {
    const grad = CONCERN_STOPS.map(([t, c]) => `rgb(${c[0]},${c[1]},${c[2]}) ${t * 100}%`).join(", ");
    barEl.style.background = `linear-gradient(90deg, ${grad})`;
    barEl.style.display = "block";
    scaleEl.innerHTML = "";
    const lo = document.createElement("span");
    const hi = document.createElement("span");
    if (def.rescale) {
      lo.textContent = "0 (stable)";
      hi.textContent = fmt(rescaleMax) + " (sensitive)";
    } else {
      lo.textContent = "0.00 low concern";
      hi.textContent = "1.00 high concern";
    }
    scaleEl.appendChild(lo);
    scaleEl.appendChild(hi);
  } else if (def.kind === "robustness") {
    barEl.style.display = "none";
    scaleEl.classList.add("categorical");
    scaleEl.innerHTML = "";
    ROBUST_COLORS.forEach((c, i) => {
      const sw = document.createElement("span");
      sw.className = "legend-swatch";
      sw.innerHTML = `<i style="background:rgb(${c[0]},${c[1]},${c[2]})"></i>${i}`;
      scaleEl.appendChild(sw);
    });
  } else if (def.kind === "binary") {
    barEl.style.display = "none";
    scaleEl.classList.add("categorical");
    scaleEl.innerHTML = "";
    const labels = { 0: "Not robust", 1: "Robust (≥3 scenarios)" };
    [0, 1].forEach((k) => {
      const c = BINARY_COLORS[k];
      const sw = document.createElement("span");
      sw.className = "legend-swatch";
      sw.innerHTML = `<i style="background:rgba(${c[0]},${c[1]},${c[2]},${c[3] / 255})"></i>${labels[k]}`;
      scaleEl.appendChild(sw);
    });
  }
}

/* ---------------- Click / pixel query ---------------- */

function latLngToPixel(lat, lng) {
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return null;
  const col = Math.floor((lng - META.bounds.west) / META.pixelSizeDeg);
  const row = Math.floor((META.bounds.north - lat) / META.pixelSizeDeg);
  if (row < 0 || row >= HEIGHT || col < 0 || col >= WIDTH) return null;
  return row * WIDTH + col;
}

function showInfoAt(lat, lng) {
  inspectedLocation = { lat, lng };
  const idx = latLngToPixel(lat, lng);
  const panel = document.getElementById("infopanel");
  const body = document.getElementById("infopanel-body");
  panel.classList.remove("hidden");

  if (idx === null || ![...CRITERIA, ...SCENARIOS].some((key) => bandValid[key][idx])) {
    body.textContent = idx === null
      ? "Outside the raster extent."
      : "No agricultural analysis data at this location.";
    return;
  }

  const read = (key, format = fmt) => bandValid[key][idx]
    ? format(bandValues[key][idx])
    : "No data";
  const rows = [];
  for (const c of CRITERIA) {
    rows.push([`${c} ${CRIT_LABEL[c]}`, read(c)]);
  }
  for (const s of SCENARIOS) {
    rows.push([`${SCEN_LABEL[s]} priority`, read(s)]);
  }
  if (customArray) {
    rows.push(["Custom priority", read("custom_priority"), true]);
  }
  rows.push(
    ["Robustness (0–4)", read("robustness_count", Math.round)],
    ["Robust high-priority", read("robust_high", (value) => value ? "Yes" : "No")],
    ["Scenario score mean", read("scenario_mean")],
    ["Scenario score SD", read("scenario_sd")],
    ["Scenario score range", read("scenario_range")]
  );

  body.innerHTML = rows
    .map(
      ([k, v, hl]) =>
        `<div class="info-row${hl ? " highlight" : ""}"><span class="k">${k}</span><span class="v">${v}</span></div>`
    )
    .join("");
}

/* ---------------- Custom weights ---------------- */

function readWeightsFromSliders() {
  const w = {};
  for (const c of CRITERIA) w[c] = document.getElementById(`w-${c}`).valueAsNumber;
  return w;
}

function weightSum(w) { return CRITERIA.reduce((s, c) => s + w[c], 0); }

function updateWeightUI() {
  const w = readWeightsFromSliders();
  for (const c of CRITERIA) document.getElementById(`w-${c}-val`).textContent = w[c] + "%";
  const total = weightSum(w);
  const totalEl = document.getElementById("weight-total");
  const balanced = total === 100;
  const adjustment = total < 100 ? `add ${100 - total}%` : `remove ${total - 100}%`;
  totalEl.textContent = balanced ? "Total: 100%" : `Total: ${total}% (${adjustment})`;
  totalEl.classList.toggle("balanced", balanced);
  totalEl.classList.toggle("unbalanced", !balanced);
  document.getElementById("apply-weights").disabled = !balanced;
}

function applyCustomWeights() {
  const w = readWeightsFromSliders();
  if (weightSum(w) !== 100) return;
  const n = WIDTH * HEIGHT;
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    if (!commonCriterionMask[i]) { out[i] = NaN; continue; }
    out[i] = (
      w.C1 * bandValues.C1[i] +
      w.C2 * bandValues.C2[i] +
      w.C3 * bandValues.C3[i] +
      w.C4 * bandValues.C4[i]
    ) / 100;
  }
  customArray = out;

  document.querySelectorAll('input[name="layer"]').forEach((r) => (r.checked = false));
  showLayer("custom_priority");
  if (inspectedLocation) {
    showInfoAt(inspectedLocation.lat, inspectedLocation.lng);
  }
}

/* ---------------- Overlay content (Data / Methodology / About) ---------------- */

const OVERLAY_CONTENT = {
  data: `
    <h3>Data &amp; provenance</h3>
    <p>Four decision criteria, each normalized 0–1 over the agricultural mask of Khanewal District for the 2024 season.</p>
    <table>
      <tr><th>Criterion</th><th>Source</th><th>Period</th></tr>
      <tr><td>C1 — AETI Pressure</td><td>FAO WaPOR v3, Level-2 AETI</td><td>2024</td></tr>
      <tr><td>C2 — Water productivity concern</td><td>FAO WaPOR v3, Level-2 NPP + AETI</td><td>2024</td></tr>
      <tr><td>C3 — Vegetation Deficit</td><td>Sentinel-2 SR Harmonized (NDVI)</td><td>2024 vs. 2019–2023 baseline</td></tr>
      <tr><td>C4 — Rainfall Deficit</td><td>CHIRPS v3 Pentad</td><td>2024 vs. 1991–2020 climatology</td></tr>
    </table>
    <p>Agricultural mask: ESA WorldCover 2021 v200, cropland fraction ≥ 50% of each ~109&nbsp;m analytical cell.</p>
    <div class="callout">The seasonal rainfall-deficit criterion (C4) is derived from CHIRPS, which has ~0.05°/~5.6&nbsp;km native information resolution. Its alignment to the ~109&nbsp;m analytical grid is for integration with the other criteria only, and does not imply field-scale rainfall information.</div>
  `,
  methodology: `
    <h3>Methodology</h3>
    <h4>Normalization</h4>
    <p>Each criterion was clamp-normalized to 0–1 using its 5th and 95th percentile across the agricultural sample, so that 0 = relatively low concern and 1 = relatively high concern for all four criteria alike.</p>
    <h4>Redundancy check</h4>
    <p>Pairwise Pearson correlation among the four criteria was evaluated (n = 3,092 sample cells). The highest relationship was C1↔C2 at r ≈ 0.334 — expected, since AETI feeds into the water-productivity calculation — but not high enough to justify dropping either criterion. All four were retained.</p>
    <h4>Scenario-based MCDA</h4>
    <p>Priority scores use weighted linear combination: <code>Priority = w1·C1 + w2·C2 + w3·C3 + w4·C4</code>. Four analytical preference scenarios were defined (Balanced, Water Pressure, Productivity, Resilience emphasis). Instead of a universal threshold, each scenario's own top 20% (80th-percentile cutoff) defines its high-priority set, so rankings are comparable despite differing score distributions.</p>
    <div class="callout">The four presets illustrate how different weighting choices affect priority scores.</div>
    <h4>Robustness &amp; sensitivity</h4>
    <p>For every cell, <strong>Robustness Count</strong> is the number of scenarios (0–4) where the cell meets the published high-priority cutoff. A cell is <strong>robust high-priority</strong> when this count is ≥ 3. <strong>Scenario mean / SD / range</strong> summarize how stable a cell's priority score is across the four scenarios. Larger SD and range indicate greater score variation across the four presets. All of these are recomputed live in your browser from the four real scenario rasters plus their documented thresholds — not shipped as a separate precomputed layer.</p>
    <h4>Custom weighting</h4>
    <p>Moving the sliders recombines the same four real criterion rasters (<code>w1·C1 + w2·C2 + w3·C3 + w4·C4</code>) with weights you choose, enforced to sum to 100%. No criterion values are altered — only how they're combined.</p>
  `,
  about: `
    <h3>About TerraWater Atlas</h3>
    <p>Explore 2024 agricultural water priorities in Khanewal District, Punjab, Pakistan. The atlas brings together satellite-derived indicators of water consumption, water productivity, vegetation condition, and rainfall deficit.</p>
    <h4>Research question</h4>
    <p>How can these four indicators be integrated within an interactive spatial decision-support system to identify robust agricultural water-management priorities — and how sensitive are those priorities to alternative decision-maker preferences and criterion weights?</p>
    <h4>Headline results</h4>
    <ul>
      <li>Common valid area in the web rasters: 3,400.82&nbsp;km²</li>
      <li>Robust high-priority area (≥3 of 4 scenarios): 608.49&nbsp;km² (17.89% by area)</li>
      <li>Maximum pairwise criterion correlation: r ≈ 0.334 (C1↔C2)</li>
    </ul>
    <p>These area estimates sum whole cells on the WGS84 ellipsoid. The app decodes criterion and scenario scores from the exported rasters and derives the robustness layers from those scores.</p>
  `,
};

function openOverlay(panel) {
  document.getElementById("overlay-body").innerHTML = OVERLAY_CONTENT[panel];
  document.getElementById("overlay-panel").classList.remove("hidden");
}
function closeOverlay() {
  document.getElementById("overlay-panel").classList.add("hidden");
}

/* ---------------- Init ---------------- */

function initMap() {
  map = L.map("map", { zoomControl: true, attributionControl: true }).fitBounds(BOUNDS);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19,
  }).addTo(map);

  L.control.scale({ imperial: false, position: "bottomright" }).addTo(map);

  map.on("click", (e) => showInfoAt(e.latlng.lat, e.latlng.lng));
}

function wireControls() {
  document.querySelectorAll('input[name="layer"]').forEach((input) => {
    input.addEventListener("change", (e) => {
      if (e.target.checked) showLayer(e.target.value);
    });
  });

  for (const c of CRITERIA) {
    const slider = document.getElementById(`w-${c}`);
    slider.addEventListener("input", () => {
      if (slider.valueAsNumber === 100) {
        for (const other of CRITERIA) {
          if (other !== c) document.getElementById(`w-${other}`).value = "0";
        }
      }
      updateWeightUI();
    });
  }
  document.getElementById("apply-weights").addEventListener("click", applyCustomWeights);
  updateWeightUI();

  document.getElementById("info-close").addEventListener("click", () => {
    inspectedLocation = null;
    document.getElementById("infopanel").classList.add("hidden");
  });

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => openOverlay(btn.dataset.panel));
  });
  document.getElementById("overlay-close").addEventListener("click", closeOverlay);
  document.getElementById("overlay-panel").addEventListener("click", (e) => {
    if (e.target.id === "overlay-panel") closeOverlay();
  });

  const scenEl = document.getElementById("scenario-weights");
  const w = META.scenarioWeights;
  scenEl.innerHTML = Object.keys(w)
    .map((s) => `${SCEN_LABEL[s]}: C1 ${Math.round(w[s].C1 * 100)}% · C2 ${Math.round(w[s].C2 * 100)}% · C3 ${Math.round(w[s].C3 * 100)}% · C4 ${Math.round(w[s].C4 * 100)}%`)
    .join("<br>");
}

async function main() {
  await loadAllData();
  initMap();
  wireControls();
  document.querySelector('input[value="priority_balanced"]').checked = true;
  showLayer("priority_balanced");
}

main().catch((err) => {
  console.error(err);
  document.getElementById("legend-title").textContent = "Failed to load data — see console";
});
