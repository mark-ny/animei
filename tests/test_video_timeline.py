"""Decoded video PTS verification catches VFR with matching aggregate metadata."""
import json
from fractions import Fraction
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from anime_engine.core import Scene
from anime_engine.rendering import render, probe, verify_mp4, _verify_timing


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg absent")
class VideoTimelineTests(unittest.TestCase):
    def test_uneven_pts_rejected_even_with_identical_aggregate_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            manifest=root/"scene.json"
            manifest.write_text(json.dumps({"version":1,"canvas":{"width":64,"height":64,
                "fps":12,"duration":.5},"layers":[{"id":"empty"}]}))
            scene=Scene(manifest)
            good=root/"good.mp4"
            render(scene,good)
            self.assertEqual(verify_mp4(good,scene),6)
            altered=root/"altered.mp4"; final=root/"uneven.mp4"
            original=probe(good)["streams"][0]
            base=Fraction(original["time_base"])
            ticks=int(Fraction(1,12)/base)
            # Shift the second decoded frame by about 1/4 frame. Use a small
            # native timebase and no B frames to retain irregular PTS.
            subprocess.run(["ffmpeg","-v","error","-i",str(good),"-vf",
                f"setpts=PTS+if(eq(N\\,1)\\,{max(1,ticks//4)}\\,0)","-fps_mode","vfr",
                "-enc_time_base",original["time_base"],"-c:v","libx264",
                "-bf","0","-pix_fmt","yuv420p","-video_track_timescale",str(base.denominator),
                str(altered)],check=True,timeout=30)
            # Preserve the last packet's nominal duration on remux so this
            # VFR stream has exactly the same aggregate duration/avg FPS.
            subprocess.run(["ffmpeg","-v","error","-i",str(altered),"-c","copy",
                "-bsf:v",f"setts=duration=if(eq(N\\,5)\\,{ticks}\\,DURATION)",
                str(final)],check=True,timeout=30)
            bad=probe(final)["streams"][0]
            for key in ("codec_name","width","height","avg_frame_rate","nb_frames",
                        "time_base","start_pts","duration_ts"):
                self.assertEqual(bad[key],original[key],key)
            _verify_timing(bad,[],scene)
            with self.assertRaisesRegex(ValueError,"decoded video timeline"):
                verify_mp4(final,scene)


if __name__=="__main__":
    unittest.main()
