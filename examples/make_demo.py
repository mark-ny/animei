"""Generate an original vector-style character rig and scene (no asset downloads)."""
import json
from pathlib import Path
import sys

def path(commands, fill=None, stroke=None, width=3):
    return dict(type="path",commands=commands,fill=fill,stroke=stroke,width=width)
def ellipse(box,fill,stroke=None,width=2):return dict(type="ellipse",box=box,fill=fill,stroke=stroke,width=width)
def rect(box,fill,radius=0,stroke=None,width=2):return dict(type="rect",box=box,fill=fill,radius=radius,stroke=stroke,width=width)
def polygon(points,fill,stroke=None,width=2):return dict(type="polygon",points=points,fill=fill,stroke=stroke,width=width)
def layer(name, shapes):return dict(name=name,shapes=shapes)

def generate(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    ink="#182237";skin="#f4b79b";shade="#d97c75";hair="#263552";cream="#f5ecd9";teal="#237a79"
    # Original stylized art. Fixed coordination enables the same rig to take every cue.
    background=[rect([0,0,540,960],"#112638"),ellipse([-160,25,610,800],"#255568"),ellipse([125,185,430,490],"#e5a977"),rect([25,45,515,915],None,20,"#78b9ac",2),
                polygon([[0,672],[540,540],[540,960],[0,960]],"#133341"),polygon([[0,820],[540,676],[540,960],[0,960]],"#1b4650")]
    body=[path([["M",86,876],["C",92,670,130,590,215,571],["L",322,571],["C",412,590,450,684,456,876],["Z"]],teal,ink,5),
          polygon([[220,571],[271,645],[324,571],[329,819],[204,819]],cream,ink,4),
          polygon([[215,590],[176,645],[213,730],[258,644]],"#2f9290",ink,3),
          polygon([[325,590],[366,645],[329,730],[280,644]],"#2f9290",ink,3),
          rect([189,794,351,835],"#c07767",10,ink,3),
          rect([225,510,317,615],skin,25,ink,4)]
    head=[path([["M",141,338],["C",136,202,195,161,270,165],["C",354,161,408,218,400,338],["L",389,449],["C",381,518,319,563,270,574],["C",214,561,159,512,150,447],["Z"]],skin,ink,5),
          path([["M",151,403],["C",109,363,114,439,153,463],["Z"]],skin,ink,4),
          path([["M",390,403],["C",429,363,426,439,388,463],["Z"]],skin,ink,4),
          path([["M",310,558],["C",355,537,378,481,387,436],["L",372,374],["C",367,469,329,518,288,551],["Z"]],shade),
          path([["M",132,355],["C",96,221,168,122,266,137],["C",355,110,441,212,405,365],["L",370,291],["L",338,328],["L",337,244],["L",284,318],["L",283,248],["L",210,327],["L",208,271],["L",169,368],["Z"]],hair,ink,5),
          path([["M",153,280],["C",163,214,214,163,264,160],["L",219,228],["L",218,199],["Z"]],"#405477"),
          path([["M",314,157],["C",359,167,389,202,397,246],["L",348,203],["Z"]],"#415476"),
          path([["M",266,411],["L",254,449],["L",273,455]],None,"#9a5d5a",3),
          path([["M",195,363],["C",221,349,239,355,250,359]],None,ink,4),
          path([["M",292,359],["C",316,350,340,352,354,365]],None,ink,4),
          ellipse([163,455,204,470],"#e59a8a"),ellipse([336,455,377,470],"#e59a8a")]
    eyes=[]
    for x in (200,305):
        eyes+=[path([["M",x-12,396],["C",x+5,375,x+38,375,x+53,396],["C",x+38,429,x+4,430,x-12,396],["Z"]],"#fff9e9",ink,3),
               ellipse([x+5,381,x+32,426],"#366a77",ink,2),ellipse([x+13,389,x+26,417],ink),ellipse([x+10,386,x+18,395],"#fff9e9")]
    closed=[path([["M",188,399],["C",209,416,231,416,253,399]],None,ink,5),path([["M",293,399],["C",314,416,336,416,358,399]],None,ink,5)]
    mouth=[]
    for k in "ABCDEFGHX":
        # Mouth shape cels have identical origin and dimensions.
        box={"A":[251,482,289,485],"B":[244,478,296,491],"C":[246,475,294,499],"D":[248,468,292,505],"E":[256,472,284,502],"F":[261,472,279,500],"G":[246,479,294,494],"H":[248,474,292,500],"X":[251,484,289,487]}[k]
        decorate=[path([["M",250,486],["C",265,493,278,491,290,484]],None,"#8b413f",3)] if k in "AX" else [ellipse(box,"#823b45",ink,2)]
        if k in "BDGH":decorate.append(rect([box[0]+5,box[1]+3,box[2]-5,box[1]+7],"#fff5e1",2))
        if k in "CDH":decorate.append(ellipse([box[0]+8,box[3]-8,box[2]-8,box[3]-3],"#eb988d"))
        mouth.append(layer("mouth-"+k,decorate))
    doc=dict(name="Animei original ink demo",width=540,height=960,supersampling=2,layers=[layer("background",background),layer("body",body),layer("head",head),layer("eyes",eyes),layer("blink",closed)]+mouth)
    for ink_layer in doc["layers"]:
        if ink_layer["name"]=="blink" or (ink_layer["name"].startswith("mouth-") and ink_layer["name"]!="mouth-X"):
            ink_layer["visible"]=False
    (out/"art.json").write_text(json.dumps(doc,indent=2))
    from anime_engine.paint import paint
    paint(out/"art.json",out/"ink")
    # The nine mouth drawings are alternatives, not simultaneous layers.
    # The authoring file demonstrates individual editable alternatives.
    cues={"mouthCues":[{"start":i*.22,"end":(i+1)*.22,"value":k} for i,k in enumerate("XBCDABEFHXBCDABEFX")]}
    (out/"cues.json").write_text(json.dumps(cues,indent=2))
    def a(i):return f"ink/layer-{i:03d}.png"
    scene={"version":1,"canvas":{"width":540,"height":960,"fps":24,"duration":4,"background":"#112638"},
           "camera":{"keyframes":[{"t":0,"scale":1},{"t":4,"scale":1.055,"x":-2,"y":-15,"ease":"smooth"}]},
           "layers":[
            {"id":"background","asset":a(0),"z":0},
            {"id":"char","keyframes":[{"t":0,"y":18},{"t":.8,"y":0},{"t":2.0,"y":7},{"t":4,"y":0}]},
            {"id":"body","parent":"char","asset":a(1),"z":1},
            {"id":"head-pivot","parent":"char","pivot":[270,565],"transform":{"x":270,"y":565},"keyframes":[{"t":.8,"rotation":-3},{"t":2,"rotation":3},{"t":3.4,"rotation":-2}]},
            {"id":"face","parent":"head-pivot","asset":a(2),"z":2},
            {"id":"eyes","parent":"head-pivot","cels":[{"t":0,"asset":a(3)},{"t":1.1,"asset":a(4)},{"t":1.25,"asset":a(3)},{"t":2.72,"asset":a(4)},{"t":2.86,"asset":a(3)}],"z":3},
            {"id":"mouth","parent":"head-pivot","mouths":{k:a(i+5) for i,k in enumerate("ABCDEFGHX")},"cues":"cues.json","z":4}
           ]}
    (out/"scene.json").write_text(json.dumps(scene,indent=2));return out/"scene.json"
if __name__=="__main__":
    target=Path(sys.argv[1]) if len(sys.argv)>1 else Path("renders/demo")
    print(generate(target))
