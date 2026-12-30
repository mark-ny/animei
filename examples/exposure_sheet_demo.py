"""Original registered expression drawings with artist-editable exposure holds.

Adapt the repository's own neutral portrait, not a protected character. The
beats are an attentive glance, blink, recognition, smile and settle. The
face, hair, wardrobe, framing and independent artwork layers stay registered.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from anime_engine.paint import paint
from examples.make_face_cels_demo import brush, eyes_half, eyes_closed, layer, path


def _shift_iris(shapes, amount):
    result = copy.deepcopy(shapes)
    for shape in result:
        x0,y0,x1,y1 = shape["box"]
        shape["box"] = [x0+amount,y0,x1+amount,y1]
    return result


def make(output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() or output.is_symlink():
        raise ValueError("choose a new artwork directory")
    doc = json.loads((Path(__file__).parent/"authoring"/"art.json").read_text())
    original = next(item for item in doc["layers"] if item["name"] == "Face")
    shapes = original["shapes"]
    original["shapes"] = shapes[:3]+shapes[11:12]+shapes[14:16]
    # Separate expressive drawing groups. The glance redraws both irises
    # consistently inside the original inked eyelids; glints follow the gaze.
    eyes_open = [shapes[3],shapes[4],shapes[5],shapes[6],shapes[7],shapes[8]]
    eyes_glance = [shapes[3],shapes[4],*_shift_iris(shapes[5:9],7)]
    variants = [
        layer("Eyes neutral",eyes_open),
        layer("Eyes half",eyes_half(208)+eyes_half(304),False),
        layer("Eyes closed",eyes_closed(208)+eyes_closed(304),False),
        layer("Eyes glance",eyes_glance,False),
        layer("Brows neutral",shapes[9:11]),
        layer("Brows curious",[
            brush([[185,192,.18],[198,184,.8],[213,183,.9],[232,189,.12]],7),
            brush([[279,190,.15],[294,176,.9],[309,178,1],[328,188,.12]],7)
        ],False),
        layer("Mouth rested",[brush([[235,271,.15],[248,273,.8],[266,273,.7],[280,269,.12]],4),
            brush([[249,283,.1],[260,284,.65],[270,281,.1]],3,"#D17F77")]),
        layer("Mouth recognition",[
            path([["M",239,271],["C",251,266,270,266,278,270],
                 ["C",272,280,246,282,239,271],["Z"]], "#773C49", "#252946",3),
            brush([[250,277,.15],[260,278,.65],[270,275,.12]],3,"#E4A09A")
        ],False),
        layer("Mouth smile",shapes[12:14],False)
    ]
    at = doc["layers"].index(original)+1
    doc["layers"][at:at] = variants
    doc["name"] = "Original registered expression exposure study"
    art_source = output.parent/(output.name+"-art.json")
    with art_source.open("x",encoding="utf-8") as stream:
        json.dump(doc,stream,indent=2)
    paint(art_source,output)
    layers=json.loads((output/"layers.json").read_text())
    assets={row["name"]:row["asset"] for row in layers["layers"]}
    def ex(name,hold,note=""):
        return {"drawing":assets[name],"hold":hold,"note":note}
    def static(name):
        return {"id":name.lower().replace(" ","-"),"exposures":[ex(name,72)]}
    data={"version":1,"canvas":{"width":layers["width"],"height":layers["height"],
          "fps":24,"frames":72},"tracks":[
        *[static(name) for name in ("Backdrop","Coat","Coat Shade","Neck","Face")],
        {"id":"eyes","note":"Keep both eye drawings registered; blink before the off-screen glance.",
         "exposures":[ex("Eyes neutral",12,"Attentive hold"),ex("Eyes half",2,"Blink down"),
             ex("Eyes closed",2,"Blink closure"),ex("Eyes half",1,"Blink release"),
             ex("Eyes neutral",12,"Reset gaze"),ex("Eyes glance",20,"Look off-screen"),
             ex("Eyes neutral",23,"Return to viewer")]},
        {"id":"brows","note":"Offset brow curiosity before the mouth changes.",
         "exposures":[ex("Brows neutral",29),ex("Brows curious",20,"Asymmetric recognition"),ex("Brows neutral",23)]},
        {"id":"mouth","note":"Silent expression artwork, not lip-sync recognition.",
         "exposures":[ex("Mouth rested",31),ex("Mouth recognition",5,"Small anticipation"),
             ex("Mouth smile",24,"Payoff"),ex("Mouth rested",12,"Settle")]},
        static("Hair"),static("Forearm")
    ]}
    sheet=output/"exposure-sheet.json"
    with sheet.open("x",encoding="utf-8") as stream:
        json.dump(data,stream,indent=2);stream.write("\n")
    return sheet


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    args=parser.parse_args()
    print(make(args.folder))
