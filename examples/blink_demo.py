"""Original close-up illustrating independent, frame-timed blink/wink cels."""
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw

FPS = 24
SKIN = "#ca9474"
INK = "#30262e"
HAIR = "#252933"
LIGHT = "#e7b18b"
IRIS = "#57766c"


def make(out):
    out = Path(out)
    (out / "sprites").mkdir(parents=True, exist_ok=True)
    layers = []

    def art(name, size, paint):
        # Oversample thin facial lines so each cel remains aligned and clean.
        im = Image.new("RGBA", (size[0]*3, size[1]*3))
        drawn = ImageDraw.Draw(im)
        # Paint on a compact, deterministic drawing-grid; rasterize once.
        class Pen:
            def shape(self, fn, xy, **kw):
                if "width" in kw: kw["width"] *= 3
                if "radius" in kw: kw["radius"] *= 3
                if isinstance(xy[0], (list, tuple)): xy = [(int(x*3),int(y*3)) for x,y in xy]
                else: xy = tuple(int(x*3) for x in xy)
                getattr(drawn,fn)(xy, **kw)
            def ellipse(self,xy,**kw): self.shape("ellipse",xy,**kw)
            def polygon(self,xy,**kw): self.shape("polygon",xy,**kw)
            def line(self,xy,**kw): self.shape("line",xy,**kw)
            def rounded_rectangle(self,xy,**kw): self.shape("rounded_rectangle",xy,**kw)
            def arc(self,xy,start,end,**kw):
                if "width" in kw: kw["width"] *= 3
                drawn.arc(tuple(int(x*3) for x in xy),start,end,**kw)
        paint(Pen())
        filename = f"sprites/{name}.png"
        im.resize(size,Image.Resampling.LANCZOS).save(out / filename)
        return filename

    def layer(name, asset=None, *, parent=None, position=(0,0), pivot=(0,0), z=0):
        node = {"id":name,"transform":{"x":position[0],"y":position[1]},"z":z}
        if parent: node["parent"] = parent
        if asset: node.update(asset=asset, pivot=list(pivot))
        layers.append(node)

    def background(d):
        d.rounded_rectangle((0,0,383,511),radius=8,fill="#233c45")
        d.ellipse((24,35,360,385),fill="#3c6170")
        d.line((26,65,26,447),fill="#72909a",width=1)
        d.line((358,65,358,447),fill="#72909a",width=1)
        d.line((26,447,358,447),fill="#72909a",width=1)
    layer("background",art("bg",(384,512),background),z=0)

    def body(d):
        d.polygon([(112,4),(194,4),(203,60),(286,93),(309,134),(326,252),
                   (0,252),(17,134),(44,93),(108,60)],fill="#344b5d",outline=INK,width=3)
        d.polygon([(112,4),(194,4),(192,77),(157,94),(114,77)],fill=SKIN,outline=INK,width=2)
        d.polygon([(109,58),(157,94),(130,121),(77,80)],fill="#516778",outline=INK,width=2)
        d.polygon([(193,58),(157,94),(181,121),(227,79)],fill="#516778",outline=INK,width=2)
        d.line((157,95,157,252),fill=INK,width=3)
    layer("body",art("body",(327,253),body),position=(29,259),z=1)
    layer("head",position=(192,245),z=2)

    def face(d):
        d.ellipse((3,89,50,163),fill=SKIN,outline=INK,width=3)
        d.ellipse((201,89,248,163),fill=SKIN,outline=INK,width=3)
        d.ellipse((19,14,231,229),fill=SKIN,outline=INK,width=3)
        d.polygon([(26,123),(39,180),(77,226),(125,248),(173,226),(211,180),(224,123)],
                  fill=SKIN)
        d.line([(26,123),(39,180),(77,226),(125,248),(173,226),(211,180),(224,123)],
               fill=INK,width=3)
        d.polygon([(35,148),(47,181),(78,212),(64,185)],fill="#ab765d")
        d.polygon([(217,148),(202,181),(172,212),(185,183)],fill="#ab765d")
        d.line([(128,129),(119,163),(126,167),(138,164)],fill="#9a624e",width=2)
        d.arc((59,150,82,162),200,340,fill=LIGHT,width=2)
        d.arc((170,150,193,162),200,340,fill=LIGHT,width=2)
        d.arc((103,180,146,207),12,168,fill=INK,width=3)
        d.line((120,205,136,205),fill="#a87368",width=2)
    layer("face",art("face",(252,254),face),parent="head",position=(0,0),pivot=(126,218),z=3)

    def hair(d):
        d.polygon([(13,133),(5,59),(24,25),(65,6),(154,2),(216,19),(246,66),(237,131),
                   (216,90),(192,58),(166,92),(176,62),(127,109),(142,57),(85,105),(102,58),
                   (54,91),(38,131),(31,84)],fill=HAIR,outline=INK,width=3)
        d.line([(18,59),(62,29),(128,12),(187,22)],fill="#48525a",width=4)
        d.line([(68,79),(101,34),(154,18)],fill="#48525a",width=2)
        d.line([(174,51),(211,50),(230,80)],fill="#48525a",width=2)
    layer("hair",art("hair",(252,150),hair),parent="head",position=(0,0),pivot=(126,218),z=6)

    def eye(d, state):
        # Outline is a continuous lid contour; all three cels share canvas/pivot.
        if state == "closed":
            d.arc((2,-9,62,24),13,167,fill=INK,width=3)
            return
        top = 3 if state == "open" else 16
        d.ellipse((2,top,62,32),fill="#f8ecd9",outline=INK,width=2)
        if state == "open":
            d.ellipse((22,3,43,31),fill=IRIS,outline=INK,width=1)
            d.ellipse((29,8,39,26),fill=INK)
            d.ellipse((32,7,36,12),fill="#fff2d4")
        else:
            d.ellipse((24,16,43,30),fill=IRIS,outline=INK,width=1)
            d.ellipse((30,16,39,29),fill=INK)
            d.ellipse((31,17,34,19),fill="#fff2d4")
        d.arc((2,top,62,32),180,359,fill=INK,width=3)
    # Eye centers remain in identical coordinates across every cel.
    assets = {state:art(f"eye_{state}",(65,36),lambda d,state=state: eye(d,state))
              for state in ("open","half","closed")}
    for side, x in (("l",-48),("r",47)):
        layer("eye_"+side,assets["open"],parent="head",position=(x,-90),pivot=(32,18),z=5)
        def brow(d):
            d.line([(4,17),(18,9),(37,7),(58,12)],fill=HAIR,width=6)
        layer("brow_"+side,art("brow_"+side,(64,22),brow),parent="head",
              position=(x,-112),pivot=(32,11),z=7)
    scene={"version":1,"canvas":{"width":384,"height":512,"fps":FPS,"duration":4},"layers":layers}

    def event(frame,close=1,hold=1,opening=2):
        return {"frame":frame,"close_frames":close,"hold_frames":hold,"open_frames":opening}
    recipe={"version":1,
            "poses":{"neutral":{"head":{"rotation":0},"brow_l":{"y":-112}},
                     "curious":{"head":{"rotation":-4},"brow_l":{"y":-120}},
                     "relaxed":{"head":{"rotation":2},"brow_l":{"y":-112}}},
            "beats":[{"at":0,"pose":"neutral"},{"at":28/FPS,"pose":"curious","blend":10/FPS},
                     {"at":48/FPS,"pose":"relaxed","blend":12/FPS},
                     {"at":86/FPS,"pose":"neutral","blend":10/FPS}],
            "blinks":[
              {"layer":"eye_l","half":assets["half"],"closed":assets["closed"],
               "events":[event(11),event(31,1,3,2),event(64,1,1,3)]},
              {"layer":"eye_r","half":assets["half"],"closed":assets["closed"],
               "events":[event(11),event(65,1,1,2)]}]}
    for filename, obj in (("base.json",scene),("acting.json",recipe)):
        (out / filename).write_text(json.dumps(obj,indent=2))
    return out

if __name__=="__main__":
    print(make(sys.argv[1] if len(sys.argv)>1 else "renders/blink"))
