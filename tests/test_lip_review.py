"""Artist-authored corrections, timing diagnostics, optional real Rhubarb."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image
from anime_engine.core import Scene, SHAPES
from anime_engine.lip_bake import bake_file, quantize
from anime_engine.lip_review import baseline_hash, review_shapes


class LipReviewTests(unittest.TestCase):
    def setUp(self):
        self.shapes=list("BBBBBAXXXX")
        self.review={"version":1,"fps":10,"frames":10,"baseline_sha256":baseline_hash(self.shapes),
                     "silence":[{"start":.12,"end":.32},{"start":.75,"end":1}],
                     "corrections":[{"start_frame":2,"end_frame":3,"shape":"X"},
                                    {"start_frame":5,"end_frame":6,"shape":"C"}]}

    def test_silence_counts_and_precise_artist_spans(self):
        old=copy.deepcopy(self.review)
        final,diagnostics=review_shapes(self.shapes,10,self.review)
        self.assertEqual(final,list("BBXBBCXXXX"))
        self.assertEqual(self.shapes,list("BBBBBAXXXX"))
        self.assertEqual(self.review,old)
        self.assertEqual(diagnostics["declared_silence_frames"],3)
        self.assertEqual(diagnostics["before_silence_nonrest_examples"],[2])
        self.assertEqual(diagnostics["after_silence_nonrest_frames"],0)
        self.assertEqual(diagnostics["changed_frames"],2)
        # Frame intervals touching the edge, but not wholly within silence,
        # must not be counted as false mouth motion.
        self.assertEqual(diagnostics["silence_intervals"][0]["fully_contained_frames"],1)
        self.assertEqual(diagnostics["baseline_sha256"],baseline_hash(self.shapes))

    def test_refuses_stale_grid_collision_invalid_shape_and_times(self):
        edits=[lambda r:r.update(baseline_sha256="stale"),
               lambda r:r.update(fps=12),lambda r:r.update(frames=9),
               lambda r:r["corrections"][1].update(start_frame=2),
               lambda r:r["corrections"][1].update(end_frame=11),
               lambda r:r["corrections"][0].update(shape="Y"),
               lambda r:r["corrections"][0].update(start_frame=True),
               lambda r:r["silence"][1].update(start=.2),
               lambda r:r["silence"][0].update(end=1.1)]
        for edit in edits:
            bad=copy.deepcopy(self.review);edit(bad)
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                review_shapes(self.shapes,10,bad)

    def test_real_scene_pixels_and_atomic_bake(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            cue_data={"mouthCues":[{"start":0,"end":.5,"value":"B"},
                                   {"start":.5,"end":.6,"value":"A"},
                                   {"start":.6,"end":1,"value":"X"}]}
            (root/"cues.json").write_text(json.dumps(cue_data))
            colors={s:(i*20,20,80,255) for i,s in enumerate(sorted(SHAPES))}
            for s,color in colors.items():
                Image.new("RGBA",(8,8),color).save(root/f"{s}.png")
            scene={"version":1,"canvas":{"width":24,"height":24,"fps":10,"duration":1},
                   "layers":[{"id":"mouth","mouths":{s:f"{s}.png" for s in SHAPES},"cues":"cues.json"},
                             {"id":"other","asset":"D.png","transform":{"x":12}}]}
            (root/"source.json").write_text(json.dumps(scene))
            original=(root/"source.json").read_bytes()
            report=bake_file(root/"source.json","mouth",root/"reviewed.json",review=self.review)
            self.assertEqual(report["artist_review"]["changed_frames"],2)
            self.assertEqual((root/"source.json").read_bytes(),original)
            corrected=Scene(root/"reviewed.json")
            for i,shape in enumerate("BBXBBCXXXX"):
                self.assertEqual(corrected.frame(i).getpixel((2,2)),colors[shape])
                self.assertEqual(corrected.frame(i).getpixel((14,2)),colors["D"])
            bad=self.review|{"baseline_sha256":"bad"}
            with self.assertRaises(ValueError):
                bake_file(root/"source.json","mouth",root/"bad.json",review=bad)
            self.assertFalse((root/"bad.json").exists())

    @unittest.skipUnless(os.environ.get("ANIMEI_RHUBARB_TEST_BINARY"),
                         "set explicit trusted local Rhubarb executable for optional real test")
    def test_optional_real_recognizer_synthetic_fixture(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"examples"))
        try:
            from lip_review_demo import make_review
            with tempfile.TemporaryDirectory() as temp:
                report=make_review(Path(temp)/"demo",os.environ["ANIMEI_RHUBARB_TEST_BINARY"])
                metrics=report["corrected"]["artist_review"]
                self.assertGreater(report["baseline"]["source_cues"],0)
                self.assertGreater(metrics["declared_silence_frames"],0)
                self.assertEqual(metrics["after_silence_nonrest_frames"],0)
                # Only explicit silent-frame override spans are allowed.
                self.assertLessEqual(metrics["changed_frames"],metrics["declared_silence_frames"])
        finally:
            sys.path.pop(0)
