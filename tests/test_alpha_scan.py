"""Alpha-only extrema still independently validate every RGBA raster receipt."""
from hashlib import sha256
import random
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from PIL import Image

from anime_engine.png_sequence import _decoded_png
from anime_engine.rendering import PatchCache
from anime_engine.lossless_master import _raster, _raster_digest
import io


class AlphaScanTests(unittest.TestCase):
    def test_exact_receipts_for_native_mixed_transparent_and_opaque_pixels(self):
        rng = random.Random(530)
        # Distinct arbitrary RGB at alpha=0 and both alpha extrema at
        # opposite edges. Include a native, odd-sized and single-pixel case.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for size in ((1080, 1920), (127, 91), (1, 1)):
                with self.subTest(size=size):
                    n = size[0] * size[1]
                    for alpha_mode in ("opaque", "transparent", "mixed", "partial"):
                        raw = bytearray(rng.randbytes(n * 4))
                        if alpha_mode == "opaque":
                            raw[3::4] = b"\xff" * n
                        elif alpha_mode == "transparent":
                            raw[3::4] = b"\x00" * n
                        elif alpha_mode == "partial":
                            band = bytes(range(33, 222))
                            raw[3::4] = (band * (n // len(band)) + band[:n % len(band)])
                        elif n > 1:
                            raw[3] = 0
                            raw[-1] = 255
                        im = Image.frombytes("RGBA", size, raw)
                        expected = list(im.getextrema()[3])
                        path = root / "frame.png"
                        im.save(path)
                        encoded = path.read_bytes()
                        orig = Image.Image.getextrema
                        modes = []

                        def alpha_only(image):
                            modes.append(image.mode)
                            self.assertEqual(image.mode, "L")
                            return orig(image)

                        with patch.object(Image.Image, "getextrema", alpha_only):
                            row = _decoded_png(root, path.name, size, len(encoded))
                        self.assertEqual(modes, ["L"])
                        self.assertEqual(row, {
                            "bytes": len(encoded),
                            "png_sha256": sha256(encoded).hexdigest(),
                            "rgba_sha256": sha256(raw).hexdigest(),
                            "alpha_extrema": expected,
                        })

    def test_opacity_memo_scans_only_alpha_not_rgb_and_reuses_identity(self):
        cache = PatchCache(1)
        opaque = Image.new("RGBA", (32, 29), (0, 255, 0, 255))
        opaque.putpixel((1, 2), (255, 0, 255, 255))
        clear = opaque.copy()
        clear.putpixel((31, 28), (255, 0, 255, 0))
        partial = opaque.copy()
        partial.putpixel((31, 28), (0, 255, 0, 254))
        orig = Image.Image.getextrema
        modes = []

        def alpha_only(image):
            modes.append(image.mode)
            self.assertEqual(image.mode, "L")
            return orig(image)

        with patch.object(Image.Image, "getextrema", alpha_only):
            for _ in range(3):
                self.assertTrue(cache._opaque(opaque))
                self.assertFalse(cache._opaque(clear))
                self.assertFalse(cache._opaque(partial))
                self.assertFalse(cache._opaque(Image.new("RGB", (1, 1))))
        self.assertEqual(modes, ["L"] * 3)

    def test_lossless_master_retains_rgb_rejection_and_exact_hidden_rgb(self):
        image = Image.new("RGBA", (8, 7), (19, 41, 201, 255))
        image.putpixel((7, 6), (200, 11, 55, 0))

        class Project:
            size = image.size
            def frame(self, frame, *, patch_cache):
                return image

        expected = image.tobytes()
        original = Image.Image.getextrema

        def alpha_only(im):
            self.assertEqual(im.mode, "L")
            return original(im)

        with patch.object(Image.Image, "getextrema", alpha_only):
            with self.assertRaisesRegex(ValueError, "nonopaque"):
                _raster(Project(), 0, "rgb", None)
            actual, row = _raster(Project(), 0, "rgba", None)
            sink=io.BytesIO()
            self.assertEqual(_raster_digest(actual,"rgba",sink), sha256(expected).hexdigest())
            self.assertEqual(sink.getvalue(),expected)
            self.assertEqual(row["alpha_extrema"], [0, 255])
            image.putpixel((7, 6), (200, 11, 55, 255))
            rgb, row = _raster(Project(), 0, "rgb", None)
            sink=io.BytesIO()
            expected_rgb=image.convert("RGB").tobytes()
            self.assertEqual(_raster_digest(rgb,"rgb",sink),sha256(expected_rgb).hexdigest())
            self.assertEqual(sink.getvalue(),expected_rgb)
            self.assertEqual(row["alpha_extrema"], [255, 255])


if __name__ == "__main__":
    unittest.main()
