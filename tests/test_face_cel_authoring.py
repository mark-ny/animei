"""Named cel tracks switch authored artwork, not opacity fades."""
import json
from pathlib import Path
import tempfile
import unittest

from anime_engine.authoring import make_rig
from anime_engine.core import Scene
from anime_engine.ora import import_ora
from anime_engine.paint import paint


class NamedCelTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.out=self.root/"art";self.spec=self.root/"spec.json"
        self.source=self.root/"art.json"
        def layer(name,color,visible=True,box=[12,12,22,22]):
            return {"name":name,"visible":visible,
                    "shapes":[{"type":"rect","box":box,"fill":color}]}
        self.doc={"width":64,"height":64,"supersampling":1,
                  "layers":[layer("Face","#F2C0A2",box=[4,4,59,59]),
                            layer("Eyes open","#FF0000"),
                            layer("Eyes half","#00FF00",False),
                            layer("Eyes closed","#0000FF",False),
                            layer("Brows","#884488",box=[30,12,40,20]),
                            layer("Brows raised","#663300",False,box=[30,7,40,15]),
                            layer("Fringe","#333333",box=[12,12,13,22])]}
        self.source.write_text(json.dumps(self.doc))
        paint(self.source,self.out)
        self.config={"controls":[{"id":"head","pivot":[32,32]}],
                     "attachments":{"Eyes open":"head","Brows":"head","Face":"head","Fringe":"head"},
                     "cel_tracks":{"Eyes open":[{"frame":0,"layer":"Eyes open"},
                                                {"frame":3,"layer":"Eyes half"},
                                                {"frame":4,"layer":"Eyes closed"},
                                                {"frame":6,"layer":"Eyes half"},
                                                {"frame":7,"layer":"Eyes open"}],
                                   "Brows":[{"frame":0,"layer":"Brows"},
                                            {"frame":4,"layer":"Brows raised"}]}}
    def compile(self,output="scene.json"):
        self.spec.write_text(json.dumps(self.config))
        return make_rig(self.out/"layers.json",self.spec,output,fps=12,duration=1)

    def test_cels_switch_at_exact_frame_and_inherit_parent(self):
        path=self.compile()
        d=json.loads(path.read_text())
        self.assertEqual([x["id"] for x in d["layers"]],
                         ["head","Face","Eyes open","Brows","Fringe"])
        s=Scene(path)
        for frame,color in enumerate(["#FF0000"]*3+["#00FF00","#0000FF","#0000FF","#00FF00"]+["#FF0000"]*5):
            from PIL import ImageColor
            self.assertEqual(s.frame(frame).getpixel((18,18)),ImageColor.getcolor(color,"RGBA"))
        self.assertEqual(s.frame(4).getpixel((12,18)),(51,51,51,255))
        self.assertEqual(s.frame(3).getpixel((35,8)),(242,192,162,255))
        self.assertEqual(s.frame(4).getpixel((35,8)),(102,51,0,255))
        d["layers"][0]["keyframes"]=[{"t":4/12,"x":37,"y":37}]
        path.write_text(json.dumps(d))
        self.assertEqual(Scene(path).frame(4).getpixel((23,23)),(0,0,255,255))

    def test_editable_ora_round_trip(self):
        imported=self.root/"imported"
        import_ora(self.out/"artwork.ora",imported)
        self.spec.write_text(json.dumps(self.config))
        p=make_rig(imported/"layers.json",self.spec,fps=12,duration=1)
        original=Scene(self.compile())
        restored=Scene(p)
        for frame in (0,3,4,7,11):
            self.assertEqual(original.frame(frame).tobytes(),restored.frame(frame).tobytes())

    def test_bad_tracks_rejected_without_publish(self):
        cases=[[], {"Missing":[]}, {"Eyes open":[]},
               {"Eyes open":[{"frame":1,"layer":"Eyes open"}]},
               {"Eyes open":[{"frame":0,"layer":"Eyes closed"}]},
               {"Eyes open":[{"frame":0,"layer":"Eyes open"},{"frame":0,"layer":"Eyes closed"}]},
               {"Eyes open":[{"frame":0,"layer":"Eyes open"},{"frame":12,"layer":"Eyes half"}]},
               {"Eyes open":[{"frame":0,"layer":"Eyes open"},{"frame":True,"layer":"Eyes half"}]},
               {"Eyes open":[{"frame":0,"layer":"Eyes open"},{"frame":1,"layer":"Fringe"}]},
               {"Eyes open":[{"frame":0,"layer":"Eyes open"},{"frame":1,"layer":"Missing"}]},
               {"Eyes open":[{"frame":0,"layer":"Eyes open"},{"frame":1,"layer":[]}]},
               {"Eyes closed":[{"frame":0,"layer":"Eyes closed"}]},
               {"Eyes open":[{"frame":0,"layer":"Eyes open"},{"frame":3,"layer":"Eyes closed"}],
                "Brows":[{"frame":0,"layer":"Brows"},{"frame":3,"layer":"Eyes closed"}]}]
        for c in cases:
            self.config["cel_tracks"]=c
            with self.subTest(c=c),self.assertRaises(ValueError):self.compile()
            self.assertFalse((self.out/"scene.json").exists())

    def test_hidden_alternative_cannot_have_own_attachment(self):
        self.config["attachments"]["Eyes closed"]="head"
        with self.assertRaises(ValueError):self.compile()
        self.assertFalse((self.out/"scene.json").exists())


if __name__=="__main__":
    unittest.main()
