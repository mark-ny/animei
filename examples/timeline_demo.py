"""Create an original silent two-scene / three-shot storyboard proof.

A night hiker raises a lantern: wide setup, close detail, wide return.
Generated artwork is an original neutral calibration asset, not a stock image.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw

W, H, S = 384, 216, 2


def _drawing():
    image = Image.new("RGBA", (W*S, H*S))
    d = ImageDraw.Draw(image)
    def points(seq):
        return [(round(x*S), round(y*S)) for x,y in seq]
    def box(coords):
        return tuple(round(v*S) for v in coords)
    def polygon(seq, color):
        d.polygon(points(seq), fill=color)
    def ellipse(coords, color, outline=None, width=1):
        d.ellipse(box(coords), fill=color, outline=outline, width=max(1,round(width*S)))
    def line(seq, color, width=1):
        d.line(points(seq), fill=color, width=max(1,round(width*S)), joint="curve")
    def rect(coords, color, radius=0, outline=None, width=1):
        d.rounded_rectangle(box(coords), radius=round(radius*S), fill=color,
                            outline=outline, width=max(1,round(width*S)))
    return image, polygon, ellipse, line, rect


def _save(image, path):
    image.resize((W,H), Image.Resampling.LANCZOS).save(path)


def background(path, close=False):
    im, polygon, ellipse, line, rect = _drawing()
    d=ImageDraw.Draw(im)
    for y in range(H*S):
        t=y/(H*S-1)
        a,b=(17,25,47),(74,93,120)
        d.line((0,y,W*S,y),fill=tuple(round(x+(z-x)*t) for x,z in zip(a,b))+(255,))
    for x,y,r in [(26,19,.6),(58,44,1),(91,14,.75),(133,28,.6),(172,12,1),
                  (220,27,.6),(247,9,.8),(283,39,1),(327,22,.7),(359,11,1),(371,62,.6)]:
        ellipse((x-r,y-r,x+r,y+r),"#D9E7E9")
    ellipse((42,21,81,60),"#F3DEB8")
    ellipse((49,17,85,53),"#202B44")
    polygon([(0,120),(72,63),(102,92),(136,73),(213,121),(268,82),(384,131),(384,216),(0,216)],"#31465D")
    polygon([(0,143),(75,105),(132,137),(212,112),(261,134),(320,99),(384,142),(384,216),(0,216)],"#21384D")
    polygon([(0,180),(63,167),(113,179),(173,160),(205,168),(267,157),(309,168),(384,159),(384,216),(0,216)],"#172C35")
    line([(0,180),(63,167),(113,179),(173,160),(205,168),(267,157),(309,168),(384,159)],"#496266",2)
    if close:
        polygon([(0,181),(123,164),(208,179),(302,161),(384,175),(384,216),(0,216)],"#101F2D")
    _save(im, path)


def hiker(path, close=False):
    im, pg, el, ln, rc = _drawing()
    if not close:
        # Character silhouette + original layered ink: consistent scarf,
        # hairstyle and warm amber lantern in both independently authored views.
        pg([(213,151),(227,148),(228,174),(221,181),(214,180)],"#273B46")
        pg([(233,150),(244,151),(250,178),(244,183),(236,180)],"#273B46")
        rc((208,177,225,183),"#101B25",3); rc((235,178,253,185),"#101B25",3)
        pg([(205,119),(219,109),(241,112),(252,150),(205,157)],"#47777B")
        ln([(210,129),(215,152)],"#547C7C",2)
        rc((215,103,239,115),"#D9A16A",5)
        el((209,80,244,114),"#CF986A", "#19283B",1)
        pg([(209,100),(205,88),(212,77),(225,74),(238,79),(243,89),(233,89),(225,85),(216,92),(215,101)],"#263144")
        el((233,94,236,97),"#162635")
        pg([(213,110),(240,108),(243,117),(228,119),(216,129),(216,118)],"#BD6C48")
        pg([(243,119),(260,124),(274,113),(278,118),(263,134),(247,130)],"#426B71")
        el((272,111,281,120),"#D3A16F")
        ln([(278,117),(278,125),(287,125),(287,117)],"#A6A78F",2)
        rc((276,124,289,141),"#694E3B",3,"#D99953")
        rc((279,127,286,138),"#FFC46B",2)
        ln([(275,141),(290,141)],"#202A2C",2)
    else:
        pg([(40,216),(53,143),(79,123),(140,115),(193,135),(215,216)],"#47777B")
        pg([(105,122),(147,120),(157,139),(113,147),(95,178),(98,147)],"#BD6C48")
        rc((101,102,147,127),"#D39C6F",11)
        el((77,44,161,121),"#CF986A","#19283B",2)
        pg([(80,100),(69,70),(75,51),(90,38),(116,34),(136,40),(153,51),(163,68),
            (140,65),(121,58),(103,71),(99,92),(89,105)],"#263144")
        ln([(84,61),(102,47),(122,45)],"#40536A",3)
        el((139,80,146,88),"#162635")
        ln([(138,101),(145,103),(151,100)],"#8F5448",1.5)
        pg([(186,145),(237,137),(259,104),(277,113),(249,158),(194,177)],"#426B71")
        el((253,96,277,116),"#D3A16F")
        ln([(263,108),(263,125),(292,125),(292,108)],"#A6A78F",4)
        rc((255,123,302,181),"#694E3B",6,"#D99953",2)
        rc((264,134,291,170),"#FFC46B",4)
        ln([(250,179),(306,179)],"#202A2C",4)
        ln([(270,128),(270,174),(285,174),(285,128)],"#BE8348",2)
    _save(im,path)


def glow(path,cx,cy,r):
    im,_,el,_,_ = _drawing()
    # Real alpha-composited soft rings, no external image.
    for k in range(r,0,-1):
        a=round(55*(1-k/r)**1.8)
        el((cx-k,cy-k,cx+k,cy+k),(255,172,69,a))
    _save(im,path)


def _write(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2);stream.write("\n")


def make_demo(root):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    for name, close in [("wide",False),("detail",True)]:
        directory=root/name;directory.mkdir()
        background(directory/"background.png",close)
        hiker(directory/"hiker.png",close)
        glow(directory/"glow.png",278 if close else 283,151 if close else 132,50 if close else 28)
        _write(directory/"scene.json",{"version":1,"canvas":{"width":W,"height":H,"fps":24,"duration":2},
            "camera":{"keyframes":[{"t":0,"scale":1},{"t":2,"scale":1.025,"x":-1,"y":1}]},
            "layers":[{"id":"background","asset":"background.png"},
                      {"id":"hiker","asset":"hiker.png"},
                      {"id":"lantern-glow","asset":"glow.png","transform":{"opacity":0.3},
                       "keyframes":[{"t":0.4,"opacity":0.85},{"t":1,"opacity":0.55},{"t":1.5,"opacity":0.95},{"t":2,"opacity":0.65}]}]})
    project=root/"project.json"
    _write(project,{"version":1,"canvas":{"width":W,"height":H,"fps":24},"shots":[
        {"id":"establish","scene":"wide/scene.json","start":6,"end":30},
        {"id":"lantern-detail","scene":"detail/scene.json","start":4,"end":28},
        {"id":"return","scene":"wide/scene.json","start":34,"end":46}]})
    return project


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    args=parser.parse_args()
    print(make_demo(args.folder))
