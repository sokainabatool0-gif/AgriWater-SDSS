"""Run against the static web server with the optional Playwright dependency."""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    leaflet_assets = os.environ.get("LEAFLET_ASSETS")
    if leaflet_assets:
        page.route(
            "**/ajax/libs/leaflet/1.9.4/*",
            lambda route: route.fulfill(path=Path(leaflet_assets) / route.request.url.rsplit("/", 1)[-1]),
        )
    page.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
    page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
    page.goto(os.environ.get("AGRIWATER_TEST_URL") or "http://127.0.0.1:8000/",
              wait_until="domcontentloaded")
    page.wait_for_function("document.querySelector('#legend-title').textContent === 'Priority — Balanced'")
    print(page.evaluate("""async () => {
      const check = (condition, label) => { if (!condition) throw new Error(label); };
      const bounds = META.bounds;
      const point = (row, col) => L.latLng(
        bounds.north - (row + 0.5) * META.pixelSizeDeg,
        bounds.west + (col + 0.5) * META.pixelSizeDeg);
      const probe = point(2, 606);
      map.fire('click', {latlng: probe});
      const body = document.querySelector('#infopanel-body');
      check(body.textContent.includes('0.43') && body.textContent.includes('No data') &&
        !body.textContent.includes('NaN'), 'Partial cell inspection');
      document.querySelector('#apply-weights').click();
      const i = latLngToPixel(probe.lat, probe.lng);
      check(i === 2604 && !bandValid.custom_priority[i] && Number.isNaN(customArray[i]),
        'Partial cell must be invalid for custom score');
      check(body.textContent.includes('Custom priorityNo data'), 'Refresh open inspector');
      const commonCount = commonCriterionMask.reduce((total, valid) => total + valid, 0);
      check(commonCount === 332828, 'Common mask count');
      for (let i=0; i<customArray.length; i++) {
        check(commonCriterionMask[i] === bandValid.Balanced[i], 'Custom mask coverage');
        if (commonCriterionMask[i]) check(Math.abs(customArray[i] - bandValues.Balanced[i]) < 0.000016,
          'Balanced preset agreement');
      }
      const projection = map.options.crs.projection;
      const north = projection.project(L.latLng(bounds.north, 0)).y;
      const south = projection.project(L.latLng(bounds.south, 0)).y;
      const overlay = new Image();
      overlay.src = renderLayerToDataURL('c1').url;
      await overlay.decode();
      const canvas = document.createElement('canvas');
      canvas.width = overlay.width;
      canvas.height = overlay.height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(overlay, 0, 0);
      const image = ctx.getImageData(0, 0, overlay.width, overlay.height).data;
      const available = mercatorSourceRows(overlay.height);
      for (let row=0; row<HEIGHT; row++) {
        const location = point(row, Math.floor(WIDTH/2));
        const y = projection.project(location).y;
        const displayed = Math.floor((north-y)/(north-south)*overlay.height);
        check(available[displayed] === row, 'Projected cell center at row '+row);
        const index = latLngToPixel(location.lat, location.lng);
        check(Math.floor(index / WIDTH) === row, 'Query cell center at row '+row);
        const px = (displayed * WIDTH + index % WIDTH)*4;
        check(image[px+3] === (bandValid.C1[index] ? 235 : 0), 'Rendered alpha at row '+row);
      }
      return { commonCount, registeredRows: HEIGHT, displayedRows: overlay.height,
        partialReadout: body.textContent.includes('Custom priorityNo data') };
    }"""))
    assert page.get_by_role("slider", name="AETI Pressure").count() == 1
    page.locator('input[value="c4"]').check()
    assert page.locator("#legend-source").is_visible()
    assert "~5.6 km" in page.locator("#legend-source").inner_text()
    page.locator('input[value="c1"]').check()
    assert page.locator("#legend-source").is_hidden()
    for control in page.locator('input[name=layer]').all():
        control.check()
    print("All built-in layer selectors exercised")
    page.locator('input[value="robust_high"]').check()
    assert "608.49 km² · 17.89%" in page.locator("#legend-result").inner_text()
    page.locator('input[value="priority_balanced"]').check()
    assert page.locator("#legend-result").is_hidden()
    assert page.title().startswith("TerraWater Atlas")
    assert page.locator(".leaflet-control-scale").is_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    map_bottom = page.locator("#map").bounding_box()["y"] + page.locator("#map").bounding_box()["height"]
    assert map_bottom <= page.locator("#sidebar").bounding_box()["y"]
    print("Brand, metric map scale, and mobile map layout verified")
    apply = page.locator("#apply-weights")
    page.locator("#w-C1").fill("99")
    assert apply.is_disabled()
    assert "remove 74%" in page.locator("#weight-total").inner_text()
    page.locator("#w-C1").fill("100")
    assert apply.is_enabled()
    assert [page.locator(f"#w-C{i}").input_value() for i in range(1, 5)] == ["100", "0", "0", "0"]
    apply.click()
    assert "Custom weights" in page.locator("#legend-title").inner_text()
    assert page.locator("#legend-source").is_hidden()
    assert page.evaluate("""() => {
      const i = commonCriterionMask.indexOf(1);
      return customArray[i] === bandValues.C1[i];
    }""")
    for i, weight in enumerate(["45", "25", "15", "15"], start=1):
        page.locator(f"#w-C{i}").fill(weight)
    assert apply.is_enabled()
    apply.click()
    print("Single-criterion and mixed 100% weights verified")
