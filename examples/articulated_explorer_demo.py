"""Original explorer: individually registered articulated arm and facial art.

The artwork is drawn locally at full canvas. Mouth A-H/X are artist-authored
viseme drawings, not generated or inferred speech cues. No imported art.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from examples.registration_portrait_demo import canvas,curve,shape,stroke,oval,save,INK
from examples.pose_atlas_demo import backdrop,legs,torso,left_arm,SKIN,SHADE,COAT,DARK,LIGHT,GOLD


def head_base():
    im=canvas()
    shape(im,curve((250,248),(215,232,220,162,235,120),(249,80,284,70,323,71),
                  (373,67,408,95,414,142),(425,188,408,228,416,259),
                  (392,270,372,265,351,249),(318,260,278,270,250,248)),"#202b48",INK,2.5)
    oval(im,(235,157,260,195),"#be7d60",INK,1.6);oval(im,(384,157,409,195),"#b97455",INK,1.6)
    face=curve((251,133),(264,104,289,94,322,97),(359,95,384,111,392,137),
               (399,166,391,194,375,215),(358,235,339,243,321,246),(297,244,273,230,259,210),(246,191,240,159,251,133))
    shape(im,face,SKIN,INK,2.5)
    shape(im,curve((382,126),(401,161,390,193,374,214),(359,235,338,242,321,245),
                  (346,230,365,209,370,184),(375,162,376,143,382,126)),SHADE)
    stroke(im,curve((321,167),(317,178,315,183,315,187),(317,190,323,191,326,188)),"#995d50",1.3)
    for x,y in [(281,186),(287,186),(293,188),(352,188),(359,185),(365,186)]:oval(im,(x-.8,y-.8,x+.8,y+.8),"#a66555")
    shape(im,curve((238,150),(229,115,257,80,303,74),(356,62,397,84,411,124),
                  (417,145,407,164,392,177),(390,155,378,139,364,126),(347,142,325,136,306,122),
                  (286,141,262,150,249,157),(248,169,246,173,243,180),(238,169,236,161,238,150)),"#202b48",INK,2.5)
    shape(im,curve((244,127),(260,94,296,85,324,89),(303,98,284,112,269,130),(260,138,251,144,244,151)),"#4b5e7e")
    shape(im,curve((326,85),(361,82,392,105,400,127),(383,116,363,106,343,103),(334,99,330,92,326,85)),"#526785")
    stroke(im,[(379,123),(389,134)],GOLD,2);stroke(im,[(376,128),(386,139)],"#ffdf91",1.2)
    oval(im,(398,187,409,201),None,GOLD,2)
    return im


def eyes(kind):
    im=canvas()
    for x in (263,339):
        if kind=="closed":
            stroke(im,curve((x,167),(x+9,173,x+26,173,x+34,167)),INK,2.4);continue
        if kind=="half":
            eye=curve((x,167),(x+7,163,x+25,163,x+34,167),(x+23,175,x+9,176,x,167));shape(im,eye,"#f4e7d3",INK,1.5)
            oval(im,(x+13,164,x+23,173),"#356c76",INK,.7);oval(im,(x+17,165,x+21,171),"#18283c")
            stroke(im,curve((x,167),(x+7,163,x+25,163,x+34,167)),INK,2);continue
        dx={"neutral":0,"look-right":5,"look-left":-5}[kind]
        eye=curve((x,167),(x+5,158,x+24,156,x+34,167),(x+24,175,x+9,176,x,167));shape(im,eye,"#f4e7d3",INK,1.5)
        oval(im,(x+11+dx,160,x+25+dx,174),"#356c76",INK,.8);oval(im,(x+15+dx,162,x+22+dx,171),"#18283c")
        oval(im,(x+15+dx,160,x+18+dx,164),"#fff9e6");stroke(im,curve((x,167),(x+6,158,x+23,156,x+34,167)),INK,2)
    return im


def brows(kind):
    im=canvas()
    for i,x in enumerate((263,339)):
        if kind=="raised":stroke(im,curve((x+1,147),(x+10,140-i*2,x+24,141-i*2,x+33,147)),"#40314a",2.6)
        elif kind=="curious":stroke(im,curve((x+1,150-i*4),(x+10,145-i*5,x+24,145-i*4,x+33,150-i*3)),"#40314a",2.6)
        else:stroke(im,curve((x+1,150),(x+10,145,x+24,145,x+33,150)),"#40314a",2.5)
    return im


def mouth(kind):
    im=canvas();lip="#753f4d";dark="#583342";teeth="#f7e6ce";tongue="#d99086"
    if kind=="X":stroke(im,curve((303,209),(315,213,330,213,338,206)),lip,2);return im
    if kind=="A":stroke(im,curve((305,209),(315,207,328,207,336,209)),lip,2.5);return im
    if kind=="B":
        shape(im,curve((303,209),(313,205,328,204,338,208),(333,215,312,217,303,209)),dark,INK,1.2)
        shape(im,[(307,209),(334,208),(332,212),(309,213)],teeth);return im
    if kind=="C":
        shape(im,curve((303,208),(313,205,328,204,338,208),(332,220,311,220,303,208)),dark,INK,1.2)
        shape(im,[(307,208),(334,208),(330,212),(309,212)],teeth);stroke(im,[(312,216),(328,216)],tongue,1.5);return im
    if kind=="D":
        shape(im,curve((303,207),(313,202,328,203,338,207),(336,227,307,227,303,207)),dark,INK,1.3)
        shape(im,[(307,207),(334,207),(331,212),(309,212)],teeth);oval(im,(311,216,329,221),tongue);return im
    if kind=="E":
        oval(im,(307,201,334,222),dark,lip,2);oval(im,(313,203,329,209),teeth);return im
    if kind=="F":oval(im,(313,204,328,217),dark,lip,2);return im
    if kind=="G":
        shape(im,curve((305,207),(314,204,329,204,336,208),(333,215,310,216,305,207)),dark,INK,1.2)
        shape(im,[(309,208),(333,208),(330,212),(310,212)],teeth);stroke(im,[(311,214),(330,213)],tongue,1.4);return im
    if kind=="H":
        shape(im,curve((304,207),(313,204,329,205,337,208),(332,220,311,219,304,207)),dark,INK,1.2)
        oval(im,(312,211,330,217),tongue);stroke(im,[(307,208),(333,208)],teeth,2);return im
    raise ValueError("unknown mouth variant")


def upper_arm():
    im=canvas()
    # Proximal sleeve cap and distal circular elbow overlap. A closing seam
    # at the elbow is intentionally hidden by the rotating forearm cap.
    arm=curve((390,267),(407,267,422,294,430,321),(439,341,450,360,444,373),
        (438,384,424,385,415,375),(404,360,397,336,388,320),
        (378,302,369,283,380,272),(383,269,386,267,390,267))
    shape(im,arm,COAT,INK,3)
    shape(im,curve((411,290),(430,321,440,350,441,365),(438,376,429,377,424,368),
                   (418,346,410,321,403,296),(405,290,407,290,411,290)),DARK)
    stroke(im,curve((388,277),(402,288,410,306,413,316)),LIGHT,1.8)
    return im


def lower_arm():
    im=canvas()
    sleeve=curve((429,348),(442,348,450,358,449,374),(449,397,450,426,452,443),
        (453,453,447,465,435,468),(421,469,414,459,415,444),
        (415,420,410,394,410,376),(408,360,417,350,429,348))
    shape(im,sleeve,COAT,INK,3)
    shape(im,curve((437,356),(448,378,445,401,448,432),(450,441,448,447,442,451),
                   (435,433,434,402,432,386),(427,371,428,358,437,356)),DARK)
    shape(im,[(416,437),(452,437),(453,454),(447,466),(421,467),(415,453)],"#1b4357",INK,2)
    stroke(im,[(420,442),(448,442)],LIGHT,1.4)
    return im


def hand(kind):
    im=canvas()
    # All three hand drawings share exactly the same registered wrist. The
    # open drawing is articulated artwork rather than a scaled relaxed hand.
    if kind=="relaxed":
        pts=curve((423,449),(422,465,420,482,428,493),(435,500,447,497,452,485),
                  (455,474,453,460,448,449),(441,445,430,445,423,449))
        shape(im,pts,SKIN,INK,2);stroke(im,curve((429,472),(433,482,439,488,441,492)),SHADE,1.3)
    elif kind=="half":
        pts=curve((423,449),(423,459,418,470,418,479),(418,486,423,488,427,479),
                  (430,493,438,498,442,488),(446,495,453,491,453,483),(459,487,463,478,459,469),
                  (456,459,451,450,448,449),(440,445,430,445,423,449))
        shape(im,pts,SKIN,INK,2);stroke(im,[(427,479),(434,473)],SHADE,1.2)
    else:
        # Local fingers point downward in the bind pose. The hand rotates
        # with the forearm into the raised wave; thumb plus four fingers.
        pts=curve((423,449),(419,458,414,466,410,475),(406,482,412,486,417,479),
                  (421,474,424,469,426,468),(423,483,421,500,425,504),
                  (430,508,432,500,432,492),(433,486,434,480,435,476),
                  (435,489,434,506,439,510),(445,513,447,505,446,497),
                  (447,489,448,482,449,477),(449,489,452,503,457,504),
                  (463,503,461,495,460,489),(460,481,459,475,460,471),
                  (462,481,468,489,472,485),(476,480,470,469,467,462),
                  (462,451,451,444,441,445),(433,445,427,446,423,449))
        shape(im,pts,SKIN,INK,2);stroke(im,curve((426,468),(435,469,439,474,440,481)),SHADE,1.3)
        stroke(im,curve((441,471),(449,466,456,469,460,471)),SHADE,1.2)
    return im


def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    for name,fn in [("background",backdrop),("legs",legs),("torso-art",torso),("left-arm-art",left_arm),
                    ("head-art",head_base),("upper-arm-art",upper_arm),("lower-arm-art",lower_arm)]:save(fn(),out/f"{name}.png")
    for name in ("neutral","half","closed","look-right","look-left"):save(eyes(name),out/f"eyes-{name}.png")
    for name in ("neutral","raised","curious"):save(brows(name),out/f"brows-{name}.png")
    for name in "ABCDEFGHX":save(mouth(name),out/f"mouth-{name}.png")
    for name in ("relaxed","half","open"):save(hand(name),out/f"hand-{name}.png")
    controls=[{"id":"torso","pivot":[320,465]},{"id":"head","pivot":[320,245],"parent":"torso"},
              {"id":"right-upper","pivot":[390,282],"parent":"torso"},
              {"id":"right-lower","pivot":[429,365],"parent":"right-upper"},
              {"id":"right-hand","pivot":[435,450],"parent":"right-lower"}]
    parts=[{"id":"background","drawing":"background.png"},{"id":"legs","drawing":"legs.png"},
        {"id":"torso-art","drawing":"torso-art.png","control":"torso","anchors":[{"id":"waist","point":[320,465],"control":"torso"}]},
        {"id":"left-arm-art","drawing":"left-arm-art.png","control":"torso"},
        {"id":"head-art","drawing":"head-art.png","control":"head","anchors":[{"id":"head-neck","point":[320,245],"control":"head","visible":False}]},
        {"id":"eyes-art","drawing":"eyes-neutral.png","control":"head","anchors":[{"id":"left-eye","point":[263,167]},{"id":"right-eye","point":[373,167]}],
         "variants":[{"id":n,"drawing":f"eyes-{n}.png"} for n in ("half","closed","look-right","look-left")]},
        {"id":"brows-art","drawing":"brows-neutral.png","control":"head","variants":[{"id":n,"drawing":f"brows-{n}.png"} for n in ("raised","curious")]},
        {"id":"mouth-art","drawing":"mouth-X.png","control":"head","variants":[{"id":n,"drawing":f"mouth-{n}.png"} for n in "ABCDEFGH"]},
        {"id":"upper-arm-art","drawing":"upper-arm-art.png","control":"right-upper","anchors":[{"id":"shoulder","point":[390,282],"control":"right-upper"},{"id":"elbow-proximal","point":[429,365],"control":"right-lower"}]},
        {"id":"lower-arm-art","drawing":"lower-arm-art.png","control":"right-lower","anchors":[{"id":"elbow-distal","point":[429,365],"control":"right-lower"},{"id":"wrist-proximal","point":[435,450],"control":"right-hand"}]},
        {"id":"hand-art","drawing":"hand-relaxed.png","control":"right-hand","anchors":[{"id":"wrist-distal","point":[435,450],"control":"right-hand"}],"variants":[{"id":n,"drawing":f"hand-{n}.png"} for n in ("half","open")]}]
    spec={"version":1,"canvas":{"width":640,"height":800,"fps":24,"frames":96},"controls":controls,"parts":parts,
          "draw_order":[p["id"] for p in parts]}
    (out/"rig-parts.json").write_text(json.dumps(spec,indent=2)+"\n")
    plan={"version":1,"cels":{
          "eyes-art":[{"frame":0,"variant":"base"},{"frame":14,"variant":"half"},{"frame":15,"variant":"closed"},{"frame":17,"variant":"half"},{"frame":18,"variant":"base"},{"frame":22,"variant":"look-right"},{"frame":56,"variant":"base"}],
          "brows-art":[{"frame":0,"variant":"base"},{"frame":22,"variant":"curious"},{"frame":56,"variant":"base"}],
          "hand-art":[{"frame":0,"variant":"base"},{"frame":20,"variant":"half"},{"frame":24,"variant":"open"},{"frame":56,"variant":"half"},{"frame":64,"variant":"base"}]}}
    (out/"variant-plan.json").write_text(json.dumps(plan,indent=2)+"\n")
    from anime_engine.rig_parts import compile_rig
    compile_rig(out/"rig-parts.json",out/"explorer-scene.json")
    return out/"explorer-scene.json"


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("folder")
    print(make(parser.parse_args().folder))
