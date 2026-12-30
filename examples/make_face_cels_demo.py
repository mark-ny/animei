"""Editable neutral face study: distinct eye cels, eyebrows and mouth expression.

Original artwork adapted from this repository's original ink study.
No voice or speech recognition; these are authored expression drawings.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

from anime_engine.authoring import make_rig
from anime_engine.core import Scene
from anime_engine.paint import paint


def layer(name,shapes,visible=True):
    return {"name":name,"shapes":shapes,"visible":visible}


def path(commands,fill="#FFFDF5",stroke="#252946",width=3):
    return {"type":"path","commands":commands,"fill":fill,"stroke":stroke,"width":width}


def brush(points,width=5,color="#252946"):
    return {"type":"brush","points":points,"stroke":color,"width":width,"smoothing":1}


def eyes_half(cx):
    # A deliberately narrow white opening with an independently drawn iris.
    return [
        path([["M",cx-24,221],["C",cx-12,215,cx+10,215,cx+24,221],
              ["C",cx+7,228,cx-8,228,cx-24,221],["Z"]]),
        {"type":"ellipse","box":[cx-7,218,cx+7,225],"fill":"#252946"},
        {"type":"ellipse","box":[cx-4,218,cx,221],"fill":"white"},
        brush([[cx-23,221,.25],[cx-11,217,.9],[cx+8,217,1],[cx+24,221,.15]],4)
    ]


def eyes_closed(cx):
    return [brush([[cx-24,220,.12],[cx-10,225,.8],[cx+9,225,1],[cx+24,220,.15]],5)]


def layer_tracks(primary,events):
    return [{"frame":0,"layer":primary}]+[{"frame":frame,"layer":name} for frame,name in events]


def make(out):
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    orig=Path(__file__).resolve().parent/"authoring"/"art.json"
    doc=json.loads(orig.read_text())
    face=next(l for l in doc["layers"] if l["name"]=="Face")
    shapes=face["shapes"]
    face["shapes"]=shapes[:3]+shapes[11:12]+shapes[14:16]
    expressive=[
        layer("Left eye open",[shapes[3],shapes[5],shapes[7]]),
        layer("Left eye half",eyes_half(208),False),
        layer("Left eye closed",eyes_closed(208),False),
        layer("Right eye open",[shapes[4],shapes[6],shapes[8]]),
        layer("Right eye half",eyes_half(304),False),
        layer("Right eye closed",eyes_closed(304),False),
        layer("Brows neutral",shapes[9:11]),
        layer("Brows raised",[
            brush([[186,192,.15],[199,181,.8],[215,182,1],[232,188,.15]],7),
            brush([[279,188,.15],[292,182,1],[311,181,.8],[327,192,.15]],7)
        ],False),
        layer("Mouth rested",[brush([[235,271,.15],[248,273,.8],[266,273,.7],[280,269,.12]],4),
                              brush([[250,282,.1],[260,283,.65],[270,281,.1]],3,"#D17F77")]),
        layer("Mouth smile",shapes[12:14],False)
    ]
    at=doc["layers"].index(face)+1
    doc["layers"][at:at]=expressive
    doc["name"]="Original editable expression study"
    art_source=out.parent/(out.name+"-art.json")
    with art_source.open("x") as f:json.dump(doc,f,indent=2)
    paint(art_source,out)
    spec={
      "controls":[{"id":"torso","pivot":[255,395]},
                  {"id":"head","pivot":[255,322],"parent":"torso"},
                  {"id":"wave","pivot":[357,420],"parent":"torso"}],
      "attachments":{"Coat":"torso","Coat Shade":"torso","Neck":"torso",
                     "Face":"head","Hair":"head","Forearm":"wave",
                     "Left eye open":"head","Right eye open":"head",
                     "Brows neutral":"head","Mouth rested":"head"},
      "cel_tracks":{
        "Left eye open":layer_tracks("Left eye open",[(14,"Left eye half"),
          (15,"Left eye closed"),(17,"Left eye half"),(18,"Left eye open"),
          (46,"Left eye half"),(47,"Left eye closed"),(50,"Left eye half"),(51,"Left eye open")]),
        "Right eye open":layer_tracks("Right eye open",[(14,"Right eye half"),
          (15,"Right eye closed"),(17,"Right eye half"),(18,"Right eye open")]),
        "Brows neutral":layer_tracks("Brows neutral",[(29,"Brows raised"),(57,"Brows neutral")]),
        "Mouth rested":layer_tracks("Mouth rested",[(31,"Mouth smile"),(60,"Mouth rested")])
      },
      "landmarks":[{"id":"left_eye_center","point":[208,221],"parent":"head"},
                   {"id":"right_eye_center","point":[304,221],"parent":"head"}]
    }
    spec_file=out/"face-rig.json"
    with spec_file.open("x") as f:json.dump(spec,f,indent=2)
    base=make_rig(out/"layers.json",spec_file,output="face-rest.json",fps=24,duration=3)
    data=json.loads(base.read_text())
    for part in data["layers"]:
        if part["id"]=="head":
            part["keyframes"]=[{"t":.58,"rotation":-2.5},{"t":1.17,"rotation":1},
                              {"t":1.62,"rotation":-3},{"t":2.4,"rotation":1.5},{"t":3,"rotation":0}]
        elif part["id"]=="wave":
            part["keyframes"]=[{"t":1.35,"rotation":-2},{"t":2.25,"rotation":3},{"t":3,"rotation":0}]
    motion=out/"face-motion.json"
    with motion.open("x") as f:json.dump(data,f,indent=2)
    Scene(motion)
    return motion


if __name__=="__main__":
    print(make(sys.argv[1] if len(sys.argv)>1 else "renders/face-cels"))
