"""Exact bounded strip serialization, including arbitrary transparent RGB."""
from hashlib import sha256
import io
import random
import unittest
from unittest.mock import patch

from PIL import Image

from anime_engine.png_sequence import _rgba_hash
from anime_engine.raster_bytes import _STRIP_BYTES, raster_chunks, update_rgba_digest
from anime_engine.rendering import _write_rgb_frame


class RasterBytesTests(unittest.TestCase):
    def test_native_and_odd_sizes_preserve_all_channels(self):
        rng = random.Random(521)
        for size in ((64, 48), (1080, 1920), (3840, 300), (259, 1021)):
            with self.subTest(size=size):
                raw = rng.randbytes(size[0] * size[1] * 4)
                image = Image.frombytes("RGBA", size, raw)
                # Independent whole-image byte references, no shared optimized path.
                for mode, expected in (("RGBA", raw), ("RGB", image.convert("RGB").tobytes())):
                    chunks = list(raster_chunks(image, mode))
                    self.assertEqual(b"".join(chunks), expected)
                    self.assertTrue(all(len(c) <= _STRIP_BYTES for c in chunks))
                    if len(raw) > _STRIP_BYTES:
                        self.assertGreater(len(chunks), 1)
                self.assertEqual(_rgba_hash(image), sha256(raw).hexdigest())
                digest = sha256(b"literal prior bytes")
                update_rgba_digest(digest, image)
                self.assertEqual(digest.hexdigest(), sha256(b"literal prior bytes" + raw).hexdigest())

    def test_hidden_rgb_is_not_premultiplied_or_zeroed(self):
        image = Image.new("RGBA", (1080, 193), (240, 30, 10, 0))
        image.putpixel((40, 121), (13, 237, 67, 127))
        output = io.BytesIO()
        _write_rgb_frame(output, image)
        self.assertEqual(output.getvalue(), image.convert("RGB").tobytes())
        self.assertEqual(output.getvalue()[:3], bytes((240, 30, 10)))

    def test_short_writes_and_broken_pipe_halt_transport(self):
        class ShortWriter:
            def __init__(self, dead_at=None):
                self.data = bytearray()
                self.dead_at = dead_at

            def write(self, data):
                if self.dead_at is not None and len(self.data) >= self.dead_at:
                    return 0
                n = min(len(data), 8191)
                self.data.extend(data[:n])
                return n
        image = Image.new("RGBA", (1080, 200), (10, 20, 30, 40))
        good = ShortWriter()
        _write_rgb_frame(good, image)
        self.assertEqual(good.data, image.convert("RGB").tobytes())
        dead = ShortWriter(dead_at=10000)
        with self.assertRaises(BrokenPipeError):
            _write_rgb_frame(dead, image)
        self.assertLess(len(dead.data), 1080*200*3)

    def test_native_rgb_pack_avoids_intermediate_conversion_when_available(self):
        image = Image.new("RGBA", (1080, 193), (10, 97, 201, 0))
        image.putpixel((100, 192), (13, 89, 234, 255))
        expected = image.convert("RGB").tobytes()
        try:
            image.tobytes("raw", "RGB")
        except ValueError as exc:
            if str(exc) == "No packer found from RGBA to RGB":
                self.skipTest("Pillow build has no direct RGB packer")
            raise
        with patch.object(Image.Image, "convert", side_effect=AssertionError("unexpected conversion")):
            self.assertEqual(b"".join(raster_chunks(image, "RGB")), expected)

    def test_missing_rgb_packer_falls_back_without_hiding_other_errors(self):
        image = Image.new("RGBA", (1080, 194), (240, 120, 15, 0))
        expected = image.convert("RGB").tobytes()
        original = Image.Image.tobytes

        def missing(self, *args, **kwargs):
            if self.mode == "RGBA" and args == ("raw", "RGB"):
                raise ValueError("No packer found from RGBA to RGB")
            return original(self, *args, **kwargs)

        with patch.object(Image.Image, "tobytes", missing):
            self.assertEqual(b"".join(raster_chunks(image, "RGB")), expected)
        with patch.object(Image.Image, "tobytes", side_effect=ValueError("encoder failed")):
            with self.assertRaisesRegex(ValueError, "encoder failed"):
                next(raster_chunks(image, "RGB"))

    def test_non_rgba_compatibility(self):
        image = Image.new("P", (10, 10), 2)
        image.putpalette([0,0,0, 1,1,1, 33,22,11] + [0]*759)
        self.assertEqual(b"".join(raster_chunks(image, "RGB")), image.convert("RGB").tobytes())


if __name__ == "__main__":
    unittest.main()
