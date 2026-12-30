import json
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image, ImageDraw
from anime_engine.core import Scene
from anime_engine.rendering import PatchCache, _encode, profile, probe, render, verify_mp4


class RenderingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        # Transparent, partially transparent and fully opaque pixels.
        im = Image.new("RGBA", (40, 40), (255, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((0, 0, 35, 35), fill=(24, 125, 211, 177))
        d.rectangle((8, 8, 24, 24), fill=(1, 200, 55, 255))
        im.save(self.root / "sprite.png")
        Image.new("RGBA", (40, 40), (212, 30, 45, 199)).save(self.root / "cel.png")
        self.doc = {
            "version": 1, "canvas": {"width": 64, "height": 64, "fps": 12,
                                     "duration": 1, "background": "#313640"},
            "layers": [
                {"id": "rig", "transform": {"x": -8, "y": 4, "opacity": .8}},
                {"id": "a", "parent": "rig", "asset": "sprite.png",
                 "transform": {"rotation": 14, "scale": 1.24, "opacity": .4}},
                {"id": "b", "asset": "sprite.png", "keyframes": [
                    {"t": .25, "x": 5.5, "y": -1.25},
                    {"t": .5, "x": 28.25, "y": 30.75, "opacity": .2}]},
                {"id": "c", "transform": {"x": 20, "y": 15}, "cels": [
                    {"t": 0, "asset": "cel.png"}, {"t": .5, "asset": "sprite.png"}]},
            ],
        }

    def scene(self):
        p = self.root / "scene.json"
        p.write_text(json.dumps(self.doc))
        return Scene(p)

    def test_exact_pixels_for_camera_opacity_parent_cels_and_filters(self):
        for animated_camera in (False, True):
            if animated_camera:
                self.doc["camera"] = {"keyframes": [
                    {"t": 0, "scale": .6}, {"t": 1, "scale": 1.2, "x": -9.5}]}
            s = self.scene()
            cache = PatchCache(1)
            for i in range(s.frames):
                for layers, transparent in ((None, False), ({"a", "c"}, True), (None, False)):
                    self.assertEqual(s.frame(i, layers, transparent).tobytes(),
                                     s.frame(i, layers, transparent, patch_cache=cache).tobytes())
            self.assertGreater(cache.stats()["patch_hits"], 0)
            self.assertGreater(cache.stats()["source_hits"], 0)
            self.assertLessEqual(cache.stats()["peak_cached_bytes"], 1024 * 1024)

    def test_cache_scope_and_budget(self):
        s = self.scene()
        cache = PatchCache(1)
        cache.bind(s)
        image = Image.new("RGBA", (512, 512))
        for i in range(4):
            cache.put_patch((i,), image, (0, 0))
            self.assertIsNone(cache.get_patch((i,)))
            cache.put_patch((i,), image, (0, 0))
            self.assertIs(cache.get_patch((i,))[0], image)
        self.assertEqual(cache.stats()["entries"], 1)
        self.assertEqual(cache.stats()["evictions"], 3)
        cache.put_patch(("oversize",), Image.new("RGBA", (513, 512)), (0, 0))
        self.assertEqual(cache.stats()["entries"], 1)
        self.assertEqual(cache.stats()["patch_oversize"], 1)
        cache.put_patch(("first-touch",), image, (0, 0))
        self.assertEqual(cache.stats()["recent_patch_keys"], 1)
        cache.bind(self.scene())
        self.assertEqual(cache.stats()["entries"], 0)
        self.assertEqual(cache.stats()["recent_patch_keys"], 0)
        cache.put_patch(("first-touch",), image, (0, 0))
        self.assertIsNone(cache.get_patch(("first-touch",)))

    def test_unique_camera_patches_do_not_evict_sources_or_grow_unbounded(self):
        cache = PatchCache(1)
        cache.bind(self.scene())
        source = Image.new("RGBA", (256, 256), (198, 32, 62, 105))
        patch = Image.new("RGBA", (512, 512))
        affine = (1., 0., 0., 0., 1., 0.)
        for i in range(400):
            # Reusable source alongside a stream of one-use large patches.
            cache.transform(source, (2, 2), affine)
            cache.put_patch((i,), patch, (0, 0))
        stats = cache.stats()
        self.assertEqual(stats["source_misses"], 1)
        self.assertEqual(stats["source_hits"], 399)
        self.assertEqual(stats["evictions"], 0)
        self.assertEqual(stats["patch_bypasses"], 400)
        self.assertEqual(stats["recent_patch_keys"], 256)
        self.assertLessEqual(stats["peak_cached_bytes"], 1024 * 1024)
        self.assertEqual(stats["entries"], 1)
        # A recently repeated exact patch becomes a reusable resident.
        cache.put_patch((399,), patch, (0, 0))
        self.assertIs(cache.get_patch((399,))[0], patch)
        self.assertEqual(cache.stats()["patch_admissions"], 1)
        self.assertEqual(cache.stats()["evictions"], 1)

    def test_integer_translation_crop_is_byte_exact(self):
        import random
        rng = random.Random(147)
        size = (23, 19)
        source = Image.new("RGBA", size)
        source.putdata([(rng.randrange(256), rng.randrange(256), rng.randrange(256),
                         rng.randrange(256)) for _ in range(size[0] * size[1])])
        opaque = source.copy()
        opaque.putalpha(255)
        cache = PatchCache(1)
        cache.bind(self.scene())
        for image in (source, opaque):
            before = image.tobytes()
            for x, y in ((0, 0), (-3, 2), (15, -4), (200, 200), (-100, 0)):
                for output in ((1, 1), (7, 9), (31, 29)):
                    matrix = (1., 0., x, 0., 1., y)
                    expected = image.transform(output, Image.Transform.AFFINE,
                                               matrix, Image.Resampling.BICUBIC)
                    actual = cache.transform(image, output, matrix)
                    self.assertEqual(expected.tobytes(), actual.tobytes())
                    # Later layer-opacity application must not mutate the source.
                    actual.putalpha(42)
                    self.assertEqual(image.tobytes(), before)
        self.assertEqual(cache.stats()["integer_crops"], 30)
        self.assertEqual(cache.stats()["opaque_crops"], 15)
        self.assertEqual(cache.stats()["opacity_checks"], 2)
        for matrix in ((1., 0., .25, 0., 1., -.5), (.9, 0., 0., 0., 1., 0.),
                       (1., .01, 0., 0., 1., 0.)):
            expected = source.transform((17, 17), Image.Transform.AFFINE,
                                        matrix, Image.Resampling.BICUBIC)
            self.assertEqual(cache.transform(source, (17, 17), matrix).tobytes(),
                             expected.tobytes())
        self.assertEqual(cache.stats()["integer_crops"], 30)

    def test_opaque_crop_metadata_bounded_and_scene_scoped(self):
        cache = PatchCache(1)
        cache.bind(self.scene())
        # Keep source objects alive, as the scene does; opaque metadata only,
        # no premultiplied images admitted for direct-copy paths.
        images = [Image.new("RGBA", (2, 2), (i, 0, 0, 255)) for i in range(160)]
        for im in images:
            cache.transform(im, (2, 2), (1., 0., 0., 0., 1., 0.))
        stats = cache.stats()
        self.assertEqual(stats["opaque_crops"], 160)
        self.assertEqual(stats["opacity_keys"], 128)
        self.assertEqual(stats["source_misses"], 0)
        self.assertEqual(stats["peak_cached_bytes"], 0)
        cache.bind(self.scene())
        self.assertEqual(cache.stats()["opacity_keys"], 0)

    def test_profile_is_deterministic_and_validates_arguments(self):
        s = self.scene()
        a = profile(s, start=1, step=2, max_frames=3)
        b = profile(s, 1, start=1, step=2, max_frames=3)
        self.assertEqual(a["rgba_sha256"], b["rgba_sha256"])
        self.assertEqual((b["first_frame"], b["last_frame"], b["sampled_frames"]), (1, 5, 3))
        for kwargs in (dict(cache_mib=129), dict(start=12), dict(step=0), dict(max_frames=0)):
            with self.assertRaises(ValueError):
                profile(s, **kwargs)

    def test_encoder_stall_is_bounded(self):
        s = self.scene()
        # Ensure a single raw frame exceeds usual OS pipe capacity, while
        # the child never reads from stdin. No FFmpeg dependency needed.
        self.doc["canvas"].update(width=1024, height=1024)
        s = self.scene()
        with self.assertRaisesRegex(ValueError, "stalled"):
            _encode([sys.executable, "-c", "import time; time.sleep(30)"],
                    s, None, stall_timeout=.1)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg absent")
    def test_verified_audio_export_and_no_overwrite(self):
        with wave.open(str(self.root / "silence.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(bytes(1600))
        self.doc["audio"] = "silence.wav"
        s = self.scene()
        out = self.root / "verified.mp4"
        result = render(s, out, 1)
        self.assertEqual(result["decoded_frames"], 12)
        self.assertTrue(result["audio"])
        streams = probe(out)["streams"]
        self.assertEqual({x["codec_name"] for x in streams}, {"h264", "aac"})
        original = out.read_bytes()
        with self.assertRaises(ValueError):
            render(s, out, 1)
        self.assertEqual(out.read_bytes(), original)
        broken = self.root / "broken.mp4"
        broken.write_bytes(original[:len(original)//2])
        with self.assertRaises((ValueError, OSError, __import__("subprocess").SubprocessError)):
            verify_mp4(broken, s)
        (self.root / "invalid.wav").write_bytes(b"not a wave file")
        self.doc["audio"] = "invalid.wav"
        bad_out = self.root / "bad.mp4"
        with self.assertRaises(ValueError):
            render(self.scene(), bad_out, 1)
        self.assertFalse(bad_out.exists())
        self.assertFalse(list(self.root.glob(".anime-render-*")))


if __name__ == "__main__":
    unittest.main()
