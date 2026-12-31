"""Linked native turn banks must not draw a speaking intermediate."""
import unittest
from examples.courier_continuous_turn_demo import linked_face, FRAMES, PARTS

class CourierContinuousTurnTest(unittest.TestCase):
    def setUp(self):
        self.silent=range(46,63)
        self.shapes=list("X"*FRAMES)
        self.shapes[18:45]=list("A"*27)
        self.shapes[63:85]=list("B"*22)
    def test_pose_and_mouth_switch_atomic(self):
        bank,cues,frames=linked_face(self.shapes,self.silent)
        for row in frames:
            part=bank[row["state"]]
            self.assertEqual(set(part),set(PARTS))
            self.assertTrue(all(row["pose"] in name for name in part.values()))
            self.assertEqual(part["mouth-art"],f"mouth-{row['pose']}-{row['mouth']}.png")
        self.assertEqual([frames[f]["pose"] for f in (49,50,52,53,55,56)],
                         ["attentive","turn-1","turn-1","turn-2","turn-2","front"])
        self.assertEqual([frames[f]["eyes"] for f in (48,50,51,53,55,56,57)],
                         ["half","half","closed","closed","half","half","up"])
        self.assertEqual([row["mouth"] for row in frames],self.shapes)
        self.assertEqual(cues[0]["frame"],0)
        self.assertEqual(len({c["frame"] for c in cues}),len(cues))
    def test_refuses_speaking_or_unverified_rest_intermediate(self):
        self.shapes[51]="A"
        with self.assertRaises(ValueError):linked_face(self.shapes,self.silent)
        self.shapes[51]="X"
        with self.assertRaises(ValueError):linked_face(self.shapes,range(53,63))
    def test_refuses_wrong_grid(self):
        with self.assertRaises(ValueError):linked_face(self.shapes[:-1],self.silent)
        self.shapes[51]="Q"
        with self.assertRaises(ValueError):linked_face(self.shapes,self.silent)
