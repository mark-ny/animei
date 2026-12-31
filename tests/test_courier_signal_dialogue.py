"""The synthetic dialogue recipe may correct only verified whole-frame silence."""
import unittest
from examples.courier_signal_dialogue_demo import rest_review

class CourierSignalRestTest(unittest.TestCase):
    def test_silent_whole_frames_only(self):
        # 24fps/48kHz = 2,000 samples: edge frames overlap speech, not correction targets.
        grid={"samples":12000,"phrases":[{"start_sample":2500,"end_sample":4500},
                                      {"start_sample":6500,"end_sample":8500}]}
        pcm=[0]*12000
        pcm[3000]=123; pcm[7000]=456
        spans,frames,corrections=rest_review("AAAAAA",pcm,grid)
        self.assertEqual(spans,[(0,2500),(4500,6500),(8500,12000)])
        self.assertEqual(frames,[0,5])
        self.assertEqual(corrections,[{"start_frame":0,"end_frame":1,"shape":"X"},
                                      {"start_frame":5,"end_frame":6,"shape":"X"}])
    def test_exact_rest_unchanged_and_adjacent_coalesced(self):
        grid={"samples":8000,"phrases":[{"start_sample":4000,"end_sample":6000}]}
        self.assertEqual(rest_review("ABAX",[0]*8000,grid)[2],
                         [{"start_frame":0,"end_frame":2,"shape":"X"}])
    def test_nonzero_declared_silence_refused(self):
        grid={"samples":4000,"phrases":[{"start_sample":2000,"end_sample":4000}]}
        with self.assertRaises(ValueError):
            rest_review("AA",[1]+[0]*3999,grid)
