"""Original full-figure explorer with independently drawn registered arm poses.

The original character identity, outfit, legs and head remain locked. Draw
new full-canvas right-arm cels for rest, chest gesture and wave; the artist
explicitly chooses their per-pose depth ordering. No external reference art.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from PIL import ImageDraw
from examples.registration_portrait_demo import W,H,S,canvas,shape,stroke,curve,oval,save,INK

SKIN="#d59a74";SHADE="#b97455";COAT="#397f88";DARK="#245968";LIGHT="#78b0ad";GOLD="#f3c978"


def backdrop():
    im=canvas();d=ImageDraw.Draw(im)
    for y in range(H*S):
        t=y/(H*S-1);a=(48,79,90);b=(20,32,53)
        d.line((0,y,W*S,y),fill=tuple(round(x+(z-x)*t) for x,z in zip(a,b))+(255,))
    oval(im,(62,64,578,580),"#355969")
    for r,col in [(250,"#567582"),(267,"#426575"),(280,"#345061")]:oval(im,(320-r,322-r,320+r,322+r),None,col,1)
    for x,y in [(98,170),(533,178),(103,439),(560,429),(511,92),(141,85)]:
        stroke(im,[(x-4,y),(x+4,y)],"#7f9da8",1);stroke(im,[(x,y-4),(x,y+4)],"#7f9da8",1)
    oval(im,(181,720,459,757),"#142638");oval(im,(211,726,423,749),"#10202f")
    return im


def legs():
    im=canvas()
    # Straight planted stance, distinct near/far trouser panels and knee folds.
    shape(im,curve((254,460),(273,454,302,454,323,465),(324,507,316,559,309,591),
                   (305,625,298,684,297,713),(279,717,258,717,245,707),
                   (248,664,248,611,244,579),(241,531,244,488,254,460)),"#28364d",INK,3)
    shape(im,curve((323,466),(341,453,367,457,386,465),(397,506,398,550,395,589),
                   (396,627,405,683,402,712),(382,718,358,718,347,710),
                   (348,663,344,621,337,582),(331,541,324,505,323,466)),"#202d45",INK,3)
    shape(im,[(253,481),(275,490),(266,579),(260,609),(267,707),(246,706),(244,579)],"#3c4c60")
    shape(im,[(361,480),(380,480),(391,582),(389,622),(400,709),(378,710),(370,617),(365,578)],"#33445a")
    for pts in [((254,570),(271,575),(289,572)),((257,585),(278,588),(299,581)),((346,574),(363,579),(385,574)),((350,590),(370,595),(393,586))]:stroke(im,list(pts),"#526178",1.6)
    shape(im,[(252,514),(282,516),(281,554),(253,550)],"#33445a",INK,1.5)
    stroke(im,[(252,517),(283,518)],"#657482",1.5)
    # Boots with toe blocks and laces; both soles fixed across all poses.
    shape(im,curve((245,697),(260,704,285,705,297,697),(302,716,297,728,287,735),
                   (266,739,224,740,215,735),(214,722,226,713,245,709)),"#15253a",INK,2.5)
    shape(im,curve((348,697),(363,704,389,705,402,697),(408,713,427,718,429,729),
                   (430,737,399,739,371,738),(348,737,343,722,348,697)),"#15253a",INK,2.5)
    stroke(im,[(217,731),(286,731)],"#70818a",2);stroke(im,[(352,732),(426,731)],"#70818a",2)
    for y in (710,716,722):stroke(im,[(254,y),(276,y+1)],"#9ba8a5",1.5);stroke(im,[(363,y),(386,y+1)],"#9ba8a5",1.5)
    return im


def torso():
    im=canvas()
    shape(im,curve((300,220),(305,242,305,254,290,266),(314,283,336,283,351,265),(336,250,338,236,340,220)),SKIN,INK,2)
    shape(im,curve((301,229),(316,242,330,242,339,228),(339,242,337,251,344,259),(326,266,309,260,302,252)),SHADE)
    coat=curve((233,276),(253,260,282,257,294,249),(313,270,334,273,348,249),
               (370,259,398,261,410,279),(414,328,395,365,386,401),
               (385,439,391,463,390,480),(347,498,295,497,252,480),
               (254,443,259,416,252,385),(243,349,222,312,233,276))
    shape(im,coat,COAT,INK,3)
    shape(im,[(293,252),(320,282),(348,252),(365,477),(274,477)],"#29394c",INK,2)
    shape(im,curve((236,278),(257,270,280,263,294,251),(278,303,280,353,282,405),
                  (279,436,275,463,273,482),(255,481,249,476,252,461),(263,424,256,394,250,369),(236,331,228,303,236,278)),"#519696")
    shape(im,curve((348,251),(371,261,394,263,408,280),(416,323,396,366,387,403),
                  (385,441,391,467,388,481),(375,486,361,486,351,484),(362,405,361,339,348,251)),DARK)
    shape(im,[(234,277),(293,251),(320,282),(280,330),(267,302),(259,333),(248,292)],"#70a9a8",INK,2)
    shape(im,[(348,251),(409,280),(392,300),(381,333),(371,305),(356,330),(321,282)],"#4b8e94",INK,2)
    stroke(im,[(320,284),(320,475)],"#859a9a",1.4)
    for y in (336,378,420):oval(im,(316,y-3,322,y+3),GOLD,"#665348",.8)
    # Diagonal travel strap and front pockets add depth cues to a crossing arm.
    shape(im,[(263,317),(272,312),(369,468),(358,473)],"#9b7763",INK,1.5)
    stroke(im,[(267,315),(363,470)],"#d5a77e",1)
    shape(im,[(257,395),(283,398),(283,437),(255,435)],"#478489",INK,1.5)
    shape(im,[(357,398),(384,395),(386,435),(358,437)],"#316d79",INK,1.5)
    stroke(im,[(256,402),(283,405)],"#9bc4bf",1.2);stroke(im,[(358,405),(384,402)],"#84a8a8",1.2)
    shape(im,[(252,465),(389,465),(390,483),(252,483)],"#323d50",INK,2)
    shape(im,[(311,463),(335,463),(335,483),(311,483)],GOLD,INK,1.5);shape(im,[(316,468),(330,468),(330,478),(316,478)],"#323d50")
    return im


def head():
    im=canvas()
    # Stable explorer identity from the earlier portrait: copper complexion,
    # navy side-swept hair, teal eyes, gold hairpin and one hoop earring.
    shape(im,curve((250,248),(215,232,220,162,235,120),(249,80,284,70,323,71),
                  (373,67,408,95,414,142),(425,188,408,228,416,259),
                  (392,270,372,265,351,249),(318,260,278,270,250,248)),"#202b48",INK,2.5)
    oval(im,(235,157,260,195),"#be7d60",INK,1.6);oval(im,(384,157,409,195),"#b97455",INK,1.6)
    face=curve((251,133),(264,104,289,94,322,97),(359,95,384,111,392,137),
               (399,166,391,194,375,215),(358,235,339,243,321,246),(297,244,273,230,259,210),(246,191,240,159,251,133))
    shape(im,face,SKIN,INK,2.5)
    shape(im,curve((382,126),(401,161,390,193,374,214),(359,235,338,242,321,245),
                  (346,230,365,209,370,184),(375,162,376,143,382,126)),SHADE)
    # Extra facial depth and eye detail at the smaller full-body scale.
    for x in (263,339):
        eye=curve((x,167),(x+5,158,x+24,156,x+34,167),(x+24,175,x+9,176,x,167))
        shape(im,eye,"#f4e7d3",INK,1.5);oval(im,(x+11,160,x+25,174),"#356c76",INK,.8)
        oval(im,(x+15,162,x+22,171),"#18283c");oval(im,(x+15,160,x+18,164),"#fff9e6")
        stroke(im,curve((x,167),(x+6,158,x+23,156,x+34,167)),INK,2)
        stroke(im,curve((x+1,150),(x+10,145,x+24,145,x+33,150)),"#40314a",2.5)
    stroke(im,curve((321,167),(317,178,315,183,315,187),(317,190,323,191,326,188)),"#995d50",1.3)
    stroke(im,curve((303,209),(315,213,330,213,338,206)),"#743e4b",2)
    for x,y in [(281,186),(287,186),(293,188),(352,188),(359,185),(365,186)]:oval(im,(x-.8,y-.8,x+.8,y+.8),"#a66555")
    # Swept curls and highlight locks; hairpin stays identical in every pose.
    shape(im,curve((238,150),(229,115,257,80,303,74),(356,62,397,84,411,124),
                  (417,145,407,164,392,177),(390,155,378,139,364,126),(347,142,325,136,306,122),
                  (286,141,262,150,249,157),(248,169,246,173,243,180),(238,169,236,161,238,150)),"#202b48",INK,2.5)
    shape(im,curve((244,127),(260,94,296,85,324,89),(303,98,284,112,269,130),(260,138,251,144,244,151)),"#4b5e7e")
    shape(im,curve((326,85),(361,82,392,105,400,127),(383,116,363,106,343,103),(334,99,330,92,326,85)),"#526785")
    stroke(im,[(379,123),(389,134)],GOLD,2);stroke(im,[(376,128),(386,139)],"#ffdf91",1.2)
    oval(im,(398,187,409,201),None,GOLD,2)
    return im


def left_arm():
    im=canvas()
    # Relaxed locked far arm: anatomically continuous shoulder, elbow, cuff.
    shape(im,curve((237,276),(222,282,215,302,209,328),(201,358,192,394,193,433),
                   (193,449,199,463,215,465),(228,461,231,448,231,433),
                   (230,401,242,361,249,333),(256,309,255,290,237,276)),DARK,INK,3)
    shape(im,curve((228,290),(215,316,205,349,202,382),(199,399,199,419,201,431),(210,425,217,402,224,375),(230,344,242,306,228,290)),COAT)
    shape(im,[(193,433),(231,433),(230,455),(196,457)],"#1b4357",INK,2)
    stroke(im,[(199,438),(225,438)],LIGHT,1.5)
    shape(im,curve((200,456),(199,465,196,479,202,491),(205,498,213,502,222,497),
                  (229,491,231,478,229,467),(227,461,228,457,226,456)),SKIN,INK,2)
    stroke(im,curve((205,469),(208,482,212,491,214,494)),SHADE,1.3)
    return im


def right_arm(pose):
    im=canvas()
    if pose=="rest":
        sleeve=curve((390,271),(409,272,424,298,432,326),(441,358,445,398,451,432),
            (456,452,449,468,433,469),(420,468,414,454,414,442),(412,415,406,385,400,365),
            (392,338,374,305,379,286),(381,278,386,273,390,271))
        shape(im,sleeve,COAT,INK,3)
        shape(im,curve((417,301),(435,341,437,384,443,421),(444,434,440,444,433,447),(423,429,421,400,416,378),(411,344,404,320,417,301)),DARK)
        shape(im,[(415,438),(452,436),(451,462),(420,468)],"#1b4357",INK,2)
        stroke(im,[(420,442),(446,441)],LIGHT,1.4)
        shape(im,curve((423,467),(422,475,421,487,428,497),(435,505,447,501,452,489),
                  (455,484,455,471,450,462),(441,464,429,467,423,467)),SKIN,INK,2)
        stroke(im,curve((429,478),(434,487,438,491,440,496)),SHADE,1.3)
    elif pose=="cross":
        # Upper arm points down-right, forearm folds across the coat. The
        # shoulder/upper arm, elbow and wrist form one contiguous silhouette.
        sleeve=curve((390,270),(410,269,428,290,436,316),(447,344,457,371,447,389),
            (437,403,413,398,391,391),(367,383,345,376,322,371),(309,365,311,350,321,341),
            (329,332,341,333,355,338),(379,346,401,355,415,360),
            (403,332,381,312,379,290),(378,279,383,273,390,270))
        shape(im,sleeve,COAT,INK,3)
        shape(im,curve((410,294),(431,322,442,352,442,375),(441,388,432,392,418,390),
                      (390,380,360,371,336,363),(349,353,358,350,383,360),(405,369,420,377,429,373),(429,349,419,323,410,294)),DARK)
        stroke(im,curve((415,360),(420,371,419,378,413,383)),"#235465",1.8)
        shape(im,[(324,338),(347,342),(336,376),(314,370)],"#1b4357",INK,2)
        stroke(im,[(328,344),(341,347)],LIGHT,1.5)
        # Palm and four fingers curled gently against the jacket, thumb up.
        hand=curve((318,345),(306,343,298,335,293,329),(288,324,282,329,285,336),
                   (289,342,294,347,294,349),(284,349,271,344,264,348),(258,353,266,358,272,360),
                   (266,362,265,367,271,370),(268,374,273,378,279,378),(278,383,290,386,300,382),
                   (311,379,319,376,319,368),(319,359,323,351,318,345))
        shape(im,hand,SKIN,INK,2)
        stroke(im,[(272,360),(286,363)],SHADE,1.1);stroke(im,[(272,370),(286,371)],SHADE,1.1);stroke(im,[(280,379),(292,376)],SHADE,1.1)
    elif pose=="wave":
        # Bent forearm rises from a wide articulated elbow; sleeve folds and
        # skin palm are independent authored shapes, not a stretched rest arm.
        sleeve=curve((390,270),(408,268,425,289,444,309),(455,320,465,333,472,340),
            (469,315,470,286,474,263),(477,252,491,249,502,255),(512,261,512,271,509,286),
            (510,320,520,364,503,383),(488,398,467,394,448,382),(422,365,391,333,383,309),
            (377,291,378,276,390,270))
        shape(im,sleeve,COAT,INK,3)
        shape(im,curve((409,293),(436,320,458,345,479,365),(491,374,499,369,502,356),(506,339,499,310,499,291),
                        (509,317,520,365,502,383),(489,396,467,391,447,377),(431,365,416,347,409,331)),DARK)
        stroke(im,curve((471,340),(478,352,484,361,492,362)),"#245465",1.7)
        shape(im,[(474,265),(508,265),(509,285),(473,285)],"#1b4357",INK,2)
        stroke(im,[(478,271),(505,271)],LIGHT,1.4)
        # Open palm, separately articulated fingertip arcs. Four fingers plus
        # thumb, no extra anatomy; palm connects directly to cuff.
        hand=curve((480,264),(472,258,465,248,460,239),(454,229,460,224,466,231),
                   (470,235,476,242,479,244),(478,232,472,210,475,205),
                   (478,199,484,203,486,211),(489,220,490,228,492,231),
                   (492,217,489,201,493,194),(498,188,503,196,503,204),
                   (504,215,505,224,506,230),(508,217,511,203,516,202),
                   (523,202,520,211,519,220),(518,230,516,237,517,239),
                   (521,229,525,222,530,225),(536,229,529,244,525,252),
                   (520,264,510,270,501,270),(491,270,485,268,480,264))
        shape(im,hand,SKIN,INK,2)
        stroke(im,curve((479,244),(488,244,493,248,495,255)),SHADE,1.2)
        stroke(im,curve((495,247),(505,242,512,243,516,247)),SHADE,1.2)
    else:raise ValueError("unknown pose")
    return im


def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    for name,im in [("background",backdrop()),("legs",legs()),("torso",torso()),("head",head()),("left-arm",left_arm())]:save(im,out/f"{name}.png")
    for name in ("rest","cross","wave"):save(right_arm(name),out/f"right-{name}.png")
    fixed=[("head-center","head",[320,172]),("torso-center","torso",[320,390]),("left-foot","legs",[260,722]),
           ("right-foot","legs",[384,722]),("right-shoulder","right-arm",[390,282])]
    moving=[("right-elbow","right-arm"),("right-wrist","right-arm"),("right-palm","right-arm")]
    markers=[{"id":name,"layer":layer,"fixed":point,"max_drift_px":0} for name,layer,point in fixed]+[
             {"id":name,"layer":layer} for name,layer in moving]
    def layers(name,order):return [{"id":part,"drawing":f"right-{name}.png" if part=="right-arm" else f"{part}.png"} for part in order]
    rest_order=["background","legs","right-arm","torso","left-arm","head"]
    front_order=["background","legs","torso","left-arm","head","right-arm"]
    rows=[]
    for name,order,points,note in [
        ("rest",rest_order,[[429,365],[435,450],[440,483]],"Relaxed grounded stance, far arm behind torso"),
        ("cross",front_order,[[430,378],[327,357],[297,365]],"Hand-to-chest gesture visibly crosses garment depth"),
        ("wave",front_order,[[481,366],[490,274],[500,250]],"Raised open palm, forearm folds at elbow")]:
        row={"id":name,"layers":layers(name,order),"landmarks":{**{n:p for n,_,p in fixed},**{n:p for (n,_),p in zip(moving,points)}},"note":note}
        rows.append(row)
    atlas={"version":1,"canvas":{"width":W,"height":H,"fps":24},"locked_layers":["background","legs","torso","left-arm","head"],"landmarks":markers,"poses":rows}
    sequence={"version":1,"poses":[{"pose":"rest","hold":12,"note":"Establish character"},{"pose":"cross","hold":16,"note":"Gesture to chest"},
             {"pose":"wave","hold":16,"note":"Wave payoff"},{"pose":"rest","hold":12,"note":"Return"}]}
    (out/"atlas.json").write_text(json.dumps(atlas,indent=2)+"\n")
    (out/"sequence.json").write_text(json.dumps(sequence,indent=2)+"\n")
    return out/"atlas.json"


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("folder")
    print(make(parser.parse_args().folder))
