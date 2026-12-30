"""Exercise the native-HD benchmark at representative visual edit boundaries."""
from pathlib import Path
import tempfile
import unittest

from anime_engine.rendering import PatchCache, audio_samples
from anime_engine.timeline import Project
from examples.project_hd_benchmark import build


class HdProjectBenchmarkTest(unittest.TestCase):
    def test_native_hd_cache_parity_and_authoritative_edit_clock(self):
        with tempfile.TemporaryDirectory() as temporary:
            p = Project(build(Path(temporary)/"proof"))
            self.assertEqual(p.size,(1080,1920))
            self.assertEqual(p.frames,36)
            self.assertEqual(audio_samples(p),144000)
            self.assertEqual(p.summary()["cuts"],[28])
            self.assertEqual(p.transition_report()[0]["timeline_start"],12)
            self.assertEqual(p.transition_report()[0]["timeline_end"],16)
            self.assertEqual(len(p.audio_clips),2)
            self.assertEqual(p.audio_clips[1].timeline_start_sample,56000)
            self.assertEqual(p.audio_clips[1].timeline_end_sample,144000)
            cache=PatchCache(32)
            # First dissolve frame, mid-blend, first pure incoming and hard
            # cut back; verify cache parity against independently read art.
            plain=Project(p.path)
            for i in (0,12,14,16,28):
                self.assertEqual(p.frame(i,patch_cache=cache).tobytes(),plain.frame(i).tobytes())
            self.assertLessEqual(cache.stats()["peak_cached_bytes"],32*1024*1024)


if __name__ == "__main__":
    unittest.main()
