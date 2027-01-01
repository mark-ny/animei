"""PNG receipt must describe one exact encoded byte snapshot, even during a race."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from anime_engine import png_sequence as seq
from anime_engine import frame_job as job


def _png(image):
    sink = io.BytesIO()
    image.save(sink, format="PNG", compress_level=0)
    return sink.getvalue()


def _hash(payload):
    return hashlib.sha256(payload).hexdigest()


def _stamp(path):
    s = path.stat()
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


class EncodedSnapshotTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.path = self.root / "pixels.png"

    def _change_same_size_mtime(self, first, second):
        self.assertEqual(len(first), len(second))
        self.path.write_bytes(first)
        saved = self.path.stat()
        identity = _stamp(self.path)
        def change():
            self.path.write_bytes(second)
            os.utime(self.path, ns=(saved.st_atime_ns, saved.st_mtime_ns))
            self.assertEqual(_stamp(self.path), identity)
        return change

    def test_exact_native_spill_and_small_in_memory_receipts(self):
        for size in ((13, 7), (1080, 1920)):
            with self.subTest(size=size):
                rgba = Image.new("RGBA", size, (211, 13, 45, 0))
                rgba.putpixel((0, 0), (120, 1, 77, 17))
                rgba.putpixel((size[0]-1, size[1]-1), (9, 33, 44, 255))
                data = _png(rgba)
                self.path.write_bytes(data)
                orig = self.path.read_bytes()
                with patch.object(seq.tempfile, "TemporaryFile", wraps=tempfile.TemporaryFile) as disk, \
                     patch.object(seq.io, "BytesIO", wraps=io.BytesIO) as in_mem:
                    # Pillow may also allocate a BytesIO for metadata;
                    # the actual disk-snapshot branch is the meaningful distinction.
                    actual = seq._decoded_png(self.root, self.path.name, size, len(data))
                self.assertEqual(disk.call_count, int(len(data) > seq.CHUNK))
                if len(data) <= seq.CHUNK:
                    self.assertGreaterEqual(in_mem.call_count, 1)
                self.assertEqual(actual, {"bytes": len(data), "png_sha256": _hash(data),
                    "rgba_sha256": _hash(rgba.tobytes()), "alpha_extrema": [0, 255]})
                self.assertEqual(self.path.read_bytes(), orig)
                self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_private_disk_snapshot_closes_on_success_and_failure(self):
        size = (640, 480)
        data = _png(Image.new("RGBA", size, (17, 29, 81, 128)))
        self.assertGreater(len(data), seq.CHUNK)
        original = tempfile.TemporaryFile
        opened = []
        def track(*args, **kwargs):
            stream = original(*args, **kwargs)
            opened.append(stream)
            return stream
        self.path.write_bytes(data)
        with patch.object(seq.tempfile, "TemporaryFile", side_effect=track):
            actual = seq._decoded_png(self.root, self.path.name, size, len(data))
            self.assertEqual(actual["png_sha256"], _hash(data))
            with patch.object(seq, "_rgba_hash", side_effect=RuntimeError("injected decode failure")):
                with self.assertRaisesRegex(RuntimeError, "injected decode failure"):
                    seq._decoded_png(self.root, self.path.name, size, len(data))
        self.assertEqual(len(opened), 2)
        self.assertTrue(all(stream.closed for stream in opened))
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_same_size_mtime_mutation_during_decode_rejected_native_and_small(self):
        for size in ((32, 48), (1080, 1920)):
            with self.subTest(size=size):
                first = _png(Image.new("RGBA", size, (12, 34, 56, 255)))
                second = _png(Image.new("RGBA", size, (78, 90, 12, 0)))
                change = self._change_same_size_mtime(first, second)
                real = seq._rgba_hash
                def mutate(image):
                    result = real(image)
                    change()
                    return result
                with patch.object(seq, "_rgba_hash", side_effect=mutate), \
                     self.assertRaisesRegex(ValueError, "PNG changed"):
                    seq._decoded_png(self.root, self.path.name, size, len(first))
                self.assertEqual(self.path.read_bytes(), second)

    def test_path_replacement_during_decode_rejected(self):
        size = (16, 19)
        first = _png(Image.new("RGBA", size, (4, 5, 6, 7)))
        second = _png(Image.new("RGBA", size, (1, 2, 3, 4)))
        self.path.write_bytes(first)
        other = self.root / "other.png"
        other.write_bytes(second)
        before = self.path.stat()
        os.utime(other, ns=(before.st_atime_ns, before.st_mtime_ns))
        real = seq._rgba_hash
        def mutate(image):
            result = real(image)
            os.replace(other, self.path)
            return result
        with patch.object(seq, "_rgba_hash", side_effect=mutate), \
             self.assertRaisesRegex(ValueError, "PNG changed"):
            seq._decoded_png(self.root, self.path.name, size, len(first))
        self.assertEqual(self.path.read_bytes(), second)

    def test_budget_and_format_remain_guarded_before_decode(self):
        rgba = _png(Image.new("RGBA", (16, 16)))
        self.path.write_bytes(rgba)
        with patch.object(seq.Image, "open", side_effect=AssertionError("budget must be checked first")):
            with self.assertRaisesRegex(ValueError, "byte budget"):
                seq._decoded_png(self.root, self.path.name, (16, 16), len(rgba)-1)
        for wrong in (Image.new("RGB", (16,16)), Image.new("RGBA", (15,16))):
            self.path.write_bytes(_png(wrong))
            with self.assertRaisesRegex(ValueError, "exact-size RGBA PNG"):
                seq._decoded_png(self.root, self.path.name, (16,16), self.path.stat().st_size)
        self.path.write_bytes(rgba)
        with patch.object(seq.tempfile, "TemporaryFile", side_effect=AssertionError("no disk for small frame")):
            self.assertEqual(seq._decoded_png(self.root, self.path.name, (16,16), len(rgba))["bytes"], len(rgba))

    def _source(self):
        # Original two-frame authored scene with a visible and partially
        # transparent foreground over black; no private/protected input.
        art = Image.new("RGBA", (32,48), (30,120,200,123))
        art.putpixel((4,3),(40,90,13,255))
        art.save(self.root/"art.png")
        scene = self.root/"scene.json"
        scene.write_text(json.dumps({"version":1, "canvas":{"width":32,"height":48,
             "fps":12,"duration":2/12,"background":"#00000000"},
             "layers":[{"id":"art","asset":"art.png"}]}))
        return scene

    def test_sequence_verify_refuses_mixed_revision_receipt(self):
        source = self._source()
        target = self.root/"sequence"
        seq.export_sequence(source,target,scope="scene",start=0,end=1)
        self.path = target/"frame_000000.png"
        index=target/"sequence.json"
        stored=json.loads(index.read_text())
        with Image.open(self.path) as raster:
            original = _png(raster)
        alternate = _png(Image.new("RGBA",(32,48),(222,3,13,255)))
        change = self._change_same_size_mtime(original, alternate)
        stored["frames"][0]["bytes"] = len(alternate)
        stored["frames"][0]["png_sha256"] = _hash(alternate)
        stored["png_bytes"] = len(alternate)
        index.write_text(json.dumps(stored))
        real = seq._rgba_hash
        mutations = []
        def mutate_once(image):
            result=real(image)
            if not mutations:
                change()
                mutations.append(1)
            return result
        with patch.object(seq,"_rgba_hash",side_effect=mutate_once), \
             self.assertRaisesRegex(ValueError, "PNG changed"):
            seq.verify_sequence(source,target,scope="scene",start=0,end=1)
        self.assertEqual(len(mutations),1)
        self.assertEqual(self.path.read_bytes(),alternate)

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux guarded cache required")
    def test_resume_verify_refuses_mixed_revision_receipt(self):
        source=self._source()
        project=self.root/"project.json"
        project.write_text(json.dumps({"version":1,"canvas":{"width":32,"height":48,"fps":12},
                                       "shots":[{"id":"scene","scene":source.name}]}))
        target=self.root/"job"
        job.start(project,target,start_frame=0,end_frame=2,divisor=1,max_new=1,max_mib=8)
        self.path=target/"frame_000000/pixels.png"
        record=target/"frame_000000/record.json"
        row=json.loads(record.read_text())
        with Image.open(self.path) as raster:
            original=_png(raster)
        alternate=_png(Image.new("RGBA",(32,48),(222,3,13,255)))
        change=self._change_same_size_mtime(original,alternate)
        row["png"]["bytes"]=len(alternate)
        row["png"]["png_sha256"]=_hash(alternate)
        row["sha256"]=job._digest({k:v for k,v in row.items() if k!="sha256"})
        record.write_bytes(job._canonical(row))
        real=seq._rgba_hash
        mutations=[]
        def mutate_once(image):
            result=real(image)
            if not mutations:
                change()
                mutations.append(1)
            return result
        with patch.object(seq,"_rgba_hash",side_effect=mutate_once), \
             self.assertRaisesRegex(ValueError, "PNG changed"):
            job.resume(project,target,max_new=1)
        self.assertEqual(len(mutations),1)
        self.assertFalse((target/"frame_000001").exists())
        self.assertEqual(self.path.read_bytes(),alternate)
        with self.assertRaisesRegex(ValueError,"receipt or pixel hash mismatch"):
            job.verify(project,target)


if __name__ == "__main__":
    unittest.main()
