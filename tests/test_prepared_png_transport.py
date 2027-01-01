"""Native checkpoint encoding must consume one bounded exact decoded PNG snapshot."""
from contextlib import contextmanager
import hashlib
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from anime_engine import frame_job as job
from anime_engine import png_sequence as seq
from anime_engine.preview import PreviewRange
from anime_engine.timeline import Project


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux guarded frame jobs")
class PreparedTransportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def _prepared(self, size=(32, 48), large=False):
        source = self.root / "source.json"
        Image.new("RGBA", (2, 2), (12, 34, 56, 78)).save(self.root / "art.png")
        source.write_text(json.dumps({"version": 1, "canvas": {
            "width": size[0], "height": size[1], "fps": 24, "duration": 2/24,
            "background": "#00000000"}, "layers": [{"id": "art", "asset": "art.png"}]}))
        project = self.root / "project.json"
        project.write_text(json.dumps({"version": 1, "canvas": {
            "width": size[0], "height": size[1], "fps": 24},
            "shots": [{"id": "first", "scene": source.name}]}))
        view = PreviewRange(Project(project), 0, 2, 1)
        root = self.root / "job"
        root.mkdir()
        header = {"sha256": "1"*64}
        records = []
        for i in range(2):
            raster = Image.new("RGBA", size, (61, 22+i, 91, 0))
            raster.putpixel((0, 0), (52, 1, 77, 123))
            raster.putpixel((size[0]-1, size[1]-1), (11, 33, 55, 255))
            directory = root / f"frame_{i:06d}"
            directory.mkdir()
            png = directory / job.PNG
            raster.save(png, compress_level=0 if large else 6)
            row = job._receipt(header, view, i, {
                "bytes": png.stat().st_size,
                "png_sha256": hashlib.sha256(png.read_bytes()).hexdigest(),
                "rgba_sha256": hashlib.sha256(raster.tobytes()).hexdigest(),
                "alpha_extrema": [0, 255]})
            (directory / job.RECORD).write_bytes(job._canonical(row))
            records.append(row)
        return job.PreparedRange(view, root, header, records)

    def test_native_spill_reads_bounded_and_no_copy(self):
        prepared = self._prepared((1080, 1920), large=True)
        self.assertGreater(prepared.records[0]["png"]["bytes"], 8_000_000)
        reads = []
        opened = []
        original_open = seq._open_contained
        original_disk = tempfile.TemporaryFile
        def track_disk(*args, **kwargs):
            stream = original_disk(*args, **kwargs)
            opened.append(stream)
            return stream

        class Stream:
            def __init__(self, inner):
                self.inner = inner
            def fileno(self):
                return self.inner.fileno()
            def read(self, bound):
                reads.append(bound)
                if not 0 < bound <= seq.CHUNK:
                    raise AssertionError("unbounded prepared PNG read")
                return self.inner.read(bound)

        @contextmanager
        def track_reader(root, name):
            with original_open(root, name) as source:
                yield Stream(source)

        with patch.object(seq, "_open_contained", track_reader), \
                patch.object(job, "_open_contained", track_reader), \
                patch.object(seq.tempfile, "TemporaryFile", side_effect=track_disk), \
                patch.object(Image.Image, "copy", side_effect=AssertionError("duplicate native RGBA copy")):
            first = prepared.frame(0)
            second = prepared.frame(1)
        self.assertTrue(reads and max(reads) == seq.CHUNK)
        self.assertEqual(len(opened), 2)
        self.assertTrue(all(stream.closed for stream in opened))
        for index, raster in enumerate((first, second)):
            self.assertEqual(hashlib.sha256(raster.tobytes()).hexdigest(),
                             prepared.records[index]["png"]["rgba_sha256"])
        self.assertEqual(first.getpixel((1, 1)), (61, 22, 91, 0))
        self.assertEqual(second.getpixel((1, 1)), (61, 23, 91, 0))
        first.putpixel((1, 1), (1, 2, 3, 4))
        self.assertEqual(second.getpixel((1, 1)), (61, 23, 91, 0))
        prepared.require_full_decode()
        self.assertEqual({p.name for p in prepared.root.iterdir()}, {"frame_000000", "frame_000001"})
        first.close()
        second.close()

    def test_small_frame_does_not_spill(self):
        prepared = self._prepared()
        with patch.object(seq.tempfile, "TemporaryFile",
                          side_effect=AssertionError("no disk for small PNG")):
            result = prepared.frame(0)
        self.assertEqual(result.getpixel((0, 0)), (52, 1, 77, 123))
        result.close()

    def test_transient_same_size_restored_mtime_during_decode_rejected(self):
        prepared = self._prepared()
        png = prepared.root / "frame_000000" / job.PNG
        original = png.read_bytes()
        stamp = png.stat()
        real = seq._rgba_hash
        calls = []
        def mutate(image):
            value = real(image)
            png.write_bytes(original[:-1]+bytes([original[-1]^1]))
            png.write_bytes(original)
            os.utime(png, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
            after = png.stat()
            self.assertEqual((after.st_ino, after.st_size, after.st_mtime_ns),
                             (stamp.st_ino, stamp.st_size, stamp.st_mtime_ns))
            calls.append(1)
            return value
        with patch.object(seq, "_rgba_hash", side_effect=mutate), \
                patch.object(job, "_rgba_hash", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "PNG changed during export"):
                prepared.frame(0)
        self.assertEqual(calls, [1])
        self.assertEqual(prepared._decoded_frames, 0)
        self.assertEqual(png.read_bytes(), original)
        prepared.frame(0).close()  # no invalid advancement on failed check

    def test_leaf_replacement_and_snapshot_cleanup(self):
        prepared = self._prepared((640, 480), large=True)
        png = prepared.root / "frame_000000" / job.PNG
        original = png.read_bytes()
        replacement = self.root / "replacement.png"
        replacement.write_bytes(original)
        real = seq._rgba_hash
        opened = []
        original_disk = tempfile.TemporaryFile
        def track(*args, **kwargs):
            stream = original_disk(*args, **kwargs)
            opened.append(stream)
            return stream
        def mutate(image):
            value = real(image)
            os.replace(replacement, png)
            return value
        with patch.object(seq.tempfile, "TemporaryFile", side_effect=track), \
                patch.object(seq, "_rgba_hash", side_effect=mutate), \
                patch.object(job, "_rgba_hash", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "PNG changed during export"):
                prepared.frame(0)
        self.assertEqual(prepared._decoded_frames, 0)
        self.assertEqual(len(opened), 1)
        self.assertTrue(opened[0].closed)
        self.assertEqual(png.read_bytes(), original)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "FFmpeg unavailable")
    def test_actual_export_refuses_transient_mutation_after_decode(self):
        # Unlike the isolated prepared-frame tests, these receipts are made
        # from actual guarded source composition and used by the real encoder.
        self._prepared()
        project = self.root / "project.json"
        root = self.root / "real-job"
        job.start(project, root, start_frame=0, end_frame=2,
                  divisor=1, max_mib=8)
        png = root / "frame_000000" / job.PNG
        original = png.read_bytes()
        stamp = png.stat()
        movie = self.root / "movie.mp4"
        real = seq._rgba_hash
        mutated = []
        def mutate(image):
            result = real(image)
            if not mutated:
                png.write_bytes(original[:-1]+bytes([original[-1]^1]))
                png.write_bytes(original)
                os.utime(png, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
                mutated.append(1)
            return result
        with patch.object(seq, "_rgba_hash", side_effect=mutate), \
                patch.object(job, "_rgba_hash", side_effect=mutate):
            with self.assertRaisesRegex(ValueError, "PNG changed during export"):
                job.export(project, root, movie)
        self.assertEqual(mutated, [1])
        self.assertFalse(movie.exists())
        self.assertEqual(png.read_bytes(), original)
        self.assertEqual(job.export(project, root, movie)["decoded_frames"], 2)

    def test_wrong_encoded_digest_fails_before_decode(self):
        prepared = self._prepared()
        prepared.records[0]["png"]["png_sha256"] = "0"*64
        row = prepared.records[0]
        row["sha256"] = job._digest({k: v for k, v in row.items() if k != "sha256"})
        (prepared.root / "frame_000000" / job.RECORD).write_bytes(job._canonical(row))
        with patch.object(Image, "open", side_effect=AssertionError("decode before encoded check")):
            with self.assertRaisesRegex(ValueError, "PNG changed during export"):
                prepared.frame(0)
        self.assertEqual(prepared._decoded_frames, 0)


if __name__ == "__main__":
    unittest.main()
