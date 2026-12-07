import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from convert_rasters import read_band_rasterio, to_png_rgba16


class RasterConversionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def write_raster(self, name, transform, crs="EPSG:4326"):
        path = self.directory / name
        with rasterio.open(
            path, "w", driver="GTiff", width=2, height=2, count=1,
            dtype="float32", crs=crs, transform=transform, nodata=-9999,
        ) as dst:
            dst.write(np.array([[0.375, 0.5], [-9999, np.inf]], dtype=np.float32), 1)
            dst.write_mask(np.array([[255, 0], [255, 255]], dtype=np.uint8))
        return path

    def test_mask_nodata_and_nonfinite_values_survive_encoding(self):
        source = self.write_raster("source.tif", from_origin(71, 30, 0.001, 0.001))
        values, _ = read_band_rasterio(source)
        output = self.directory / "output.png"
        to_png_rgba16(values, output)
        with Image.open(output) as image:
            pixels = np.asarray(image)
        np.testing.assert_array_equal(pixels[:, :, 3], [[255, 0], [0, 0]])
        high, low = map(int, pixels[0, 0, :2])
        self.assertAlmostEqual((high * 256 + low) / 65535, 0.375, delta=0.5 / 65535)

    def test_same_shape_with_shifted_origin_is_rejected(self):
        reference = self.write_raster("reference.tif", from_origin(71, 30, 0.001, 0.001))
        shifted = self.write_raster("shifted.tif", from_origin(71.1, 30, 0.001, 0.001))
        _, grid = read_band_rasterio(reference)
        with self.assertRaisesRegex(ValueError, "does not match"):
            read_band_rasterio(shifted, expected_grid=grid)

    def test_incompatible_crs_and_pixel_shape_are_rejected(self):
        projected = self.write_raster("projected.tif", from_origin(0, 0, 100, 100), "EPSG:3857")
        rectangular = self.write_raster("rectangular.tif", from_origin(71, 30, 0.001, 0.002))
        with self.assertRaisesRegex(ValueError, "expected EPSG:4326"):
            read_band_rasterio(projected)
        with self.assertRaisesRegex(ValueError, "square degree cells"):
            read_band_rasterio(rectangular)
