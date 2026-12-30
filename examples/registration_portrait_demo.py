"""Original painted explorer portrait and a separately registered reaction cel.

No imported images or protected character reference. The cropped expression
source simulates an artist drawing at a different scale/angle; its actual
landmark positions are explicitly recorded for the registration exercise.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw

W,H,S=640,800,3
INK="#242038"


def canvas():return Image.new("RGBA",(W*S,H*S))


def coords(points):return [(round(x*S),round(y*S)) for x,y in points]


def curve(start,*segments):
    result=[start];x0,y0=start
    for x1,y1,x2,y2,x3,y3 in segments:
        for i in range(1,31):
            t=i/30;u=1-t
            result.append((u**3*x0+3*u*u*t*x1+3*u*t*t*x2+t**3*x3,
                           u**3*y0+3*u*u*t*y1+3*u*t*t*y2+t**3*y3))
        x0,y0=x3,y3
    return result


def shape(im,points,fill,outline=None,width=2):
    d=ImageDraw.Draw(im);pts=coords(points);d.polygon(pts,fill=fill)
    if outline:d.line(pts+[pts[0]],fill=outline,width=round(width*S),joint="curve")


def stroke(im,points,color,width=2):
    ImageDraw.Draw(im).line(coords(points),fill=color,width=max(1,round(width*S)),joint="curve")


def oval(im,box,fill,outline=None,width=1):
    ImageDraw.Draw(im).ellipse(tuple(round(v*S) for v in box),fill=fill,outline=outline,width=max(1,round(width*S)))


def save(im,path):im.resize((W,H),Image.Resampling.LANCZOS).save(path)


def portrait():
    im=canvas();d=ImageDraw.Draw(im)
    # Quiet atmospheric editorial background; no external textures.
    for y in range(H*S):
        t=y/(H*S-1);a=(42,72,85);b=(19,29,53)
        d.line((0,y,W*S,y),fill=tuple(round(x+(z-x)*t) for x,z in zip(a,b))+(255,))
    oval(im,(63,58,580,578),"#395d70")
    for r,col in [(255,"#527985"),(239,"#426e7b"),(278,"#345161")]:
        oval(im,(322-r,318-r,322+r,318+r),None,col,1.2)
    for x,y in [(79,192),(555,148),(534,450),(94,531),(581,323),(154,67),(451,85)]:
        stroke(im,[(x-4,y),(x+4,y)],"#7898a1",1.2);stroke(im,[(x,y-4),(x,y+4)],"#7898a1",1.2)
    # Back hair, with separate sculpted masses and deliberate soft-blue highlights.
    hair=curve((166,539),(114,472,101,344,131,233),(148,115,234,66,327,70),
               (426,61,510,131,525,241),(552,353,515,461,521,539),
               (526,586,482,612,444,603),(387,621,227,627,166,539))
    shape(im,hair,"#19243d",INK,3.5)
    shape(im,curve((146,278),(124,367,151,442,175,506),(216,562,245,562,268,557),
                  (222,493,206,417,205,327),(201,248,173,203,146,278)),"#24334f")
    shape(im,curve((482,236),(533,312,513,397,487,482),(467,532,463,564,476,588),
                  (504,579,521,550,521,520),(512,446,555,339,506,246)),"#2b3a5a")
    # Jacket shoulders and raised collar. Layered panels, seams and trim instead
    # of a single flat costume silhouette.
    body=curve((48,790),(49,687,99,617,162,594),(210,575,249,565,272,548),
               (318,527,359,534,383,551),(421,575,478,587,513,606),
               (564,633,589,694,592,790))
    shape(im,body,"#256673",INK,3.5)
    shape(im,curve((50,790),(68,693,115,653,176,622),(207,603,247,588,284,571),
                  (244,635,231,740,232,790)),"#397f88")
    shape(im,curve((383,552),(437,583,483,587,514,607),(565,636,588,698,591,790),
                  (531,790,459,790,414,790),(428,709,411,629,383,552)),"#1a4b61")
    # Neck and dark undershirt tucked into sculpted collar.
    shape(im,curve((270,462),(277,500,270,542,255,567),(293,598,347,606,388,564),
                  (369,539,368,498,375,461)),"#c98968",INK,2.5)
    shape(im,curve((271,485),(299,516,341,520,370,482),(367,505,368,532,377,543),
                  (345,563,302,548,276,529)),"#9b584e")
    shape(im,[(256,553),(320,599),(389,554),(414,790),(229,790)],"#263345",INK,2)
    stroke(im,[(320,599),(320,790)],"#61777e",2)
    shape(im,[(165,590),(254,554),(319,602),(255,673),(231,625),(211,695),(186,632)],"#548f93",INK,2.5)
    shape(im,[(389,554),(476,590),(454,640),(425,694),(408,628),(376,676),(321,602)],"#327481",INK,2.5)
    stroke(im,curve((92,714),(130,692,151,675,178,652)),"#6ca9a7",3)
    stroke(im,curve((550,716),(511,694,490,675,464,651)),"#416f80",3)
    stroke(im,[(183,704),(182,776)],"#153f54",3);stroke(im,[(457,704),(458,776)],"#153f54",3)
    for x,y in [(261,679),(381,680),(250,732),(391,733)]:oval(im,(x-3,y-3,x+3,y+3),"#d4b97a","#514b43",1)
    # Ears and asymmetric gold ear adornment.
    oval(im,(148,317,203,399),"#bd7960",INK,2.8);oval(im,(438,317,493,399),"#b9745c",INK,2.8)
    stroke(im,curve((170,343),(154,335,164,375,184,379)),"#8f514c",2.8)
    stroke(im,curve((475,343),(489,338,479,375,460,378)),"#874f4b",2.8)
    oval(im,(472,382,493,406),None,"#f4ce78",3);oval(im,(477,404,488,415),"#f2c56c")
    # Face: broad cheek plane, tapered jaw, asymmetric secondary shade.
    face=curve((185,233),(195,167,243,127,320,131),(400,127,453,167,461,235),
        (469,285,463,347,451,393),(433,459,393,508,325,526),(269,520,212,474,194,411),
        (175,362,174,282,185,233))
    shape(im,face,"#d59a74",INK,3.4)
    shape(im,curve((431,195),(472,252,460,344,450,391),(432,457,392,497,326,523),
                  (383,493,405,444,418,400),(433,349,434,286,422,246),(419,224,415,213,431,195)),"#b97455")
    shape(im,curve((201,228),(214,180,250,155,285,154),(249,196,233,244,228,290),
                  (213,306,198,298,191,281),(190,265,193,246,201,228)),"#e5b38b")
    # Nose plane and fine ink detail; expression layers leave this intact.
    shape(im,[(320,333),(310,392),(324,400),(340,390),(329,373)],"#c48365")
    stroke(im,curve((323,347),(319,363,314,380,312,387),(314,394,326,396,330,391)),"#8d514d",2)
    stroke(im,curve((336,390),(340,389,342,393,344,393)),"#8d514d",1.5)
    # Soft cheek highlight and freckles, deterministic placement.
    shape(im,curve((211,377),(225,369,250,368,267,375),(254,389,226,389,211,377)),"#dc9378")
    shape(im,curve((375,376),(391,368,413,368,429,377),(412,390,392,390,375,376)),"#cd826a")
    for x,y,r in [(237,364,1.5),(248,363,1.2),(260,367,1.4),(386,367,1.2),(399,363,1.5),(411,366,1.2),(308,357,1),(330,356,1)]:
        oval(im,(x-r,y-r,x+r,y+r),"#a66555")
    # Front hair locks, dimensional cut highlights, hairpin. This full-canvas
    # base intentionally contains no eyebrows, eyes or mouth drawing.
    fringe=curve((152,282),(143,212,158,148,203,108),(273,49,369,61,435,94),
        (497,121,521,187,503,259),(490,275,474,291,459,306),(459,259,440,228,415,200),
        (380,227,343,213,308,193),(273,228,232,252,191,271),(187,290,185,310,180,331),
        (166,315,159,298,152,282))
    shape(im,fringe,"#202b48",INK,3.8)
    shape(im,curve((186,166),(216,112,285,93,344,111),(291,125,258,155,231,187),
                  (211,217,183,251,166,264),(162,228,173,193,186,166)),"#354968")
    shape(im,curve((331,104),(386,93,438,126,471,167),(484,192,489,222,481,244),
                   (462,204,425,172,379,158),(359,150,345,131,331,104)),"#3a4b6c")
    shape(im,curve((213,174),(245,132,286,116,319,112),(279,130,252,166,230,194),(223,207,203,232,190,240)),"#526785")
    shape(im,curve((391,122),(425,129,453,150,468,177),(446,161,428,152,408,145),(398,140,395,130,391,122)),"#65748f")
    stroke(im,curve((180,256),(219,221,270,183,308,193)),"#111d39",2)
    stroke(im,curve((315,195),(348,215,387,221,415,200)),"#111d39",2)
    stroke(im,[(456,198),(474,218)],"#eec477",4);stroke(im,[(452,205),(470,225)],"#f4d492",2)
    return im


def eye(im,x,glance=False):
    pts=curve((x,330),(x+15,311,x+64,306,x+91,330),(x+69,351,x+26,353,x,330))
    shape(im,pts,"#f6e8d4",INK,2.3)
    # Iris positional change inside the registered eyelid (no deformation of
    # facial structure). Tiny iris lines and two specular accents are drawn.
    cx=x+(52 if glance else 46);cy=330
    oval(im,(cx-16,cy-16,cx+16,cy+16),"#285c65",INK,1.8)
    oval(im,(cx-12,cy-12,cx+12,cy+12),"#59969b")
    for k in range(12):
        angle=2*math.pi*k/12
        stroke(im,[(cx+9*math.cos(angle),cy+9*math.sin(angle)),(cx+12*math.cos(angle),cy+12*math.sin(angle))],"#336a75",.8)
    oval(im,(cx-8,cy-9,cx+8,cy+9),"#20293e")
    oval(im,(cx-8,cy-11,cx-1,cy-4),"#fcf7e8");oval(im,(cx+5,cy+5,cx+8,cy+8),"#ddf8e8")
    stroke(im,curve((x,330),(x+15,311,x+64,306,x+91,330)),INK,4.0)
    stroke(im,[(x+2,328),(x-5,319)],INK,2.0)


def expression(kind):
    im=canvas();glance=kind=="curious"
    eye(im,195,glance);eye(im,350,glance)
    if glance:
        shape(im,curve((199,296),(217,280,253,280,280,293),(258,286,225,290,199,296)),"#3b2941")
        shape(im,curve((351,281),(380,258,413,265,438,288),(415,276,378,273,351,281)),"#3b2941")
        shape(im,curve((278,433),(295,420,328,421,349,426),(344,445,325,454,305,450),(292,447,284,441,278,433)),"#663f49",INK,2)
        shape(im,curve((283,432),(299,424,328,424,345,428),(334,439,303,440,283,432)),"#f1e0c7")
        stroke(im,curve((302,449),(312,452,325,450,334,445)),"#dc9a8b",2.3)
    else:
        shape(im,curve((199,293),(218,282,251,285,280,295),(259,291,221,291,199,293)),"#3b2941")
        shape(im,curve((351,295),(377,281,414,282,438,293),(414,291,378,291,351,295)),"#3b2941")
        stroke(im,curve((280,432),(303,438,329,438,349,428)),"#713f4d",2.8)
        stroke(im,curve((303,444),(318,449,330,443,337,440)),"#b96e68",1.8)
    return im


def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    base=portrait().resize((W,H),Image.Resampling.LANCZOS)
    neutral=expression("neutral").resize((W,H),Image.Resampling.LANCZOS)
    curious=expression("curious").resize((W,H),Image.Resampling.LANCZOS)
    base.save(out/"base.png");neutral.save(out/"neutral.png");curious.save(out/"canonical-curious.png")
    reference=base.copy();reference.alpha_composite(neutral);reference.save(out/"reference.png")
    # Drawn variant cropped into another coordinate system, as if supplied
    # independently by an artist. Preserve a separate pristine original.
    scale=.84;angle=math.radians(-9);a,b=scale*math.cos(angle),scale*math.sin(angle)
    tx,ty=175-a*320+b*350,120-b*320-a*350;det=a*a+b*b
    inverse=(a/det,b/det,-(a*tx+b*ty)/det,-b/det,a/det,(b*tx-a*ty)/det)
    source=curious.transform((350,240),Image.Transform.AFFINE,inverse,Image.Resampling.BICUBIC)
    source.save(out/"artist-crop.png")
    targets=[("left-eye",(195,330)),("right-eye",(441,330)),("mouth-center",(319,433))]
    anchors=[{"id":ident,"source":[a*x-b*y+tx,b*x+a*y+ty],"target":[x,y]} for ident,(x,y) in targets]
    spec={"version":1,"reference":"reference.png","drawing":"artist-crop.png","max_error_px":0.75,"anchors":anchors}
    (out/"registration.json").write_text(json.dumps(spec,indent=2)+"\n")
    # This references the output of the normal registration command, not the
    # pristine canonical proof. The editable exposure sheet uses real cels.
    sheet={"version":1,"canvas":{"width":W,"height":H,"fps":24,"frames":48},"tracks":[
      {"id":"base","exposures":[{"drawing":"base.png","hold":48}]},
      {"id":"expression","note":"Independent registered reaction cel",
       "exposures":[{"drawing":"neutral.png","hold":16,"note":"Attentive"},
                    {"drawing":"registered/aligned.png","hold":24,"note":"Curiosity and recognition"},
                    {"drawing":"neutral.png","hold":8,"note":"Settle"}]}]}
    (out/"shot-exposure.json").write_text(json.dumps(sheet,indent=2)+"\n")
    return out/"registration.json"


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("folder")
    print(make(parser.parse_args().folder))
