"""Original tabletop hand/pen control fixture, not a finished animation.

Generate local neutral artwork, reach, two ink strokes, and lift.
"""
import json
import math
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

FPS = 24
FRAMES = 48
NIB = (25, 48)
STROKES = [
    [(10, (169, 329)), (18, (216, 248)), (27, (263, 329))],
    [(33, (191, 295)), (40, (241, 295))],
]


def sampled_stroke(path, frame):
    """Independent authoring of matching progressive ink cels."""
    for (a, p), (b, q) in zip(path, path[1:]):
        if a <= frame <= b:
            f = (frame-a)/(b-a)
            f = f*f*(3-2*f)
            return tuple(x+(y-x)*f for x,y in zip(p,q))
    return path[-1][1]


def make(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out/"sprites").mkdir(exist_ok=True)
    layers = []
    def art(name, size, draw):
        im = Image.new("RGBA",size)
        draw(ImageDraw.Draw(im))
        im.save(out/"sprites"/f"{name}.png")
        return f"sprites/{name}.png"
    def layer(name, transform=None, parent=None, z=1, asset=None, pivot=(0,0), keys=None):
        d = {"id":name,"z":z,"transform":transform or {}}
        if parent: d["parent"]=parent
        if asset: d.update(asset=asset,pivot=list(pivot))
        if keys: d["keyframes"]=keys
        layers.append(d)
    def font(size, bold=False):
        try: return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",size)
        except OSError: return ImageFont.load_default()
    def background(d):
        d.rectangle((0,0,383,511),fill="#17343a")
        d.rectangle((0,110,383,439),fill="#53766e")
        d.line((0,438,383,438),fill="#9ab29c",width=3)
        d.rounded_rectangle((117,164,352,414),radius=10,fill="#385852")
        d.rounded_rectangle((110,156,344,407),radius=7,fill="#f3ecda")
        for y in range(192,391,25):
            d.line((125,y,328,y),fill="#d9d7cb",width=1)
        d.line((132,181,132,391),fill="#e3bfae",width=1)
        d.text((22,27),"ANIMEI / CONTACT LAB",font=font(20,True),fill="#f4e9cb")
        d.text((22,59),"GRIP → NIB → INK",font=font(13),fill="#b0d6cb")
        d.line((22,85,362,85),fill="#b0d6cb",width=1)
        d.text((22,463),"REACH  /  WRITE  /  LIFT",font=font(14),fill="#f4e9cb")
    layer("background",z=0,asset=art("background",(384,512),background))

    # Each stroke reveals only as its tip passes; no marks during aerial travel.
    ix, iy = 146, 232
    cels=[]
    for i in range(FRAMES):
        im=Image.new("RGBA",(138,117))
        d=ImageDraw.Draw(im)
        for path in STROKES:
            a,b=path[0][0],path[-1][0]
            if i<a: continue
            pts=[sampled_stroke(path,j) for j in range(a,min(i,b)+1)]
            pts=[(x-ix,y-iy) for x,y in pts]
            if len(pts)>1:
                d.line(pts,fill="#263d44",width=4,joint="curve")
            x,y=pts[0];d.ellipse((x-1.5,y-1.5,x+1.5,y+1.5),fill="#263d44")
            x,y=pts[-1];d.ellipse((x-1.5,y-1.5,x+1.5,y+1.5),fill="#263d44")
        fn=f"sprites/ink-{i:02}.png";im.save(out/fn)
        cels.append({"t":i/FPS,"asset":fn})
    layers.append({"id":"ink","transform":{"x":ix,"y":iy},"z":1,"cels":cels})

    shoulder={"x":78,"y":180}
    base_keys=[{"t":10/FPS,"x":82,"y":181},
               {"t":27/FPS,"x":88,"y":185},
               {"t":40/FPS,"x":84,"y":182},
               {"t":2,"x":78,"y":180}]
    layer("shoulder_root",shoulder,keys=base_keys,z=2)
    def sleeve(d,length,width,color):
        cx=width//2;cy=width//2
        d.rounded_rectangle((2,2,length+width-3,width-3),radius=cy-2,
                            fill=color,outline="#1c353b",width=3)
        d.line((cx+6,cy-7,length+cx-11,cy-7),fill="#80aea2",width=3)
        d.line((length+cx-9,5,length+cx-9,width-6),fill="#244b4b",width=3)
    upper=art("sleeve_upper",(144,44),lambda d:sleeve(d,100,44,"#346967"))
    lower=art("sleeve_lower",(146,38),lambda d:sleeve(d,108,38,"#47827c"))
    layer("upper",{},"shoulder_root",3)
    layer("upper_art",{},"upper",3,upper,(22,22))
    layer("lower",{"x":100},"upper",4)
    layer("lower_art",{},"lower",4,lower,(19,19))

    # Authored angle and free motion. Boundary poses coincide with the path,
    # but the interior of each stroke is determined by the contact compiler.
    # Nib is a target-local marker at (25,48) measured from the wrist.
    pose_rows=[
        (0,(121,209),-12),(5,(137,258),-8),
        (10,(169,329),-2),(18,None,9),(27,(263,329),16),
        (30,(233,274),6),(33,(191,295),-2),(40,(241,295),8),
        (44,(250,262),-11),(48,(233,241),-19),
    ]
    def root_at(frame):
        t=frame/FPS
        keys=[{"t":0,**shoulder},*base_keys]
        for a,b in zip(keys,keys[1:]):
            if a["t"]<=t<=b["t"]:
                w=(t-a["t"])/(b["t"]-a["t"])
                w=w*w*(3-2*w)
                return {k:a[k]+(b[k]-a[k])*w for k in ("x","y")}
        return {k:keys[-1][k] for k in ("x","y")}
    target_keys=[]
    for frame, nib, rot in pose_rows:
        key={"t":frame/FPS,"rotation":rot,"ease":"smooth"}
        if nib is not None:
            root=root_at(frame)
            rad=math.radians(rot)
            dx=NIB[0]*math.cos(rad)-NIB[1]*math.sin(rad)
            dy=NIB[0]*math.sin(rad)+NIB[1]*math.cos(rad)
            key.update(x=nib[0]-root["x"]-dx,y=nib[1]-root["y"]-dy)
        target_keys.append(key)
    layer("grip",{},"shoulder_root",5,keys=target_keys)
    layer("nib",{"x":NIB[0],"y":NIB[1]},"grip",5)

    # Three separate parts preserve the local grip and pen occlusion.
    # The back palm and fingers are original stylized neutral artwork.
    def palm(d):
        d.rounded_rectangle((23,26,67,62),radius=15,fill="#c48d62",outline="#674735",width=2)
        d.polygon([(18,34),(35,24),(50,29),(64,43),(65,61),(51,71),(31,62),(17,49)],
                  fill="#c48d62",outline="#674735",width=2)
        d.arc((36,36,60,62),30,135,fill="#956444",width=2)
        d.arc((23,39,41,60),65,148,fill="#956444",width=1)
    layer("hand_palm",{},"grip",6,art("palm",(90,89),palm),(22,42))

    def pen(d):
        # Pen's actual tip coordinate equals the rig nib marker.
        a=(17,9);b=(61,88)
        d.line((a[0],a[1],b[0]-5,b[1]-9),fill="#23353f",width=10)
        d.line((a[0]+2,a[1]-1,b[0]-4,b[1]-11),fill="#a2b3b0",width=3)
        d.polygon([(b[0]-10,b[1]-14),(b[0]-3,b[1]-17),b],fill="#d4aa70",outline="#413c32")
        d.polygon([(b[0]-4,b[1]-6),(b[0]-1,b[1]-7),b],fill="#23353f")
    layer("pen",{},"grip",7,art("pen",(80,100),pen),(36,40))

    def fingers(d):
        # Curled index/thumb foreground passes in front of the shaft.
        d.rounded_rectangle((33,26,62,41),radius=7,fill="#d29a6f",outline="#674735",width=2)
        d.rounded_rectangle((39,38,66,53),radius=7,fill="#ce956c",outline="#674735",width=2)
        d.rounded_rectangle((39,49,56,62),radius=6,fill="#c48d62",outline="#674735",width=2)
        d.arc((53,29,60,38),190,355,fill="#99664b",width=1)
        d.arc((56,41,63,50),190,355,fill="#99664b",width=1)
    layer("fingers",{},"grip",8,art("fingers",(90,89),fingers),(22,42))

    scene={"version":1,"canvas":{"width":384,"height":512,"fps":FPS,"duration":2},
           "layers":layers,"ik":[{"upper":"upper","lower":"lower","target":"grip",
                                    "upper_length":100,"lower_length":108,"bend":1}]}
    recipe={"version":1,"contacts":[
        {"target":"grip","start":path[0][0]/FPS,"end":path[-1][0]/FPS,"offset":list(NIB),
         "path":[{"t":i/FPS,"point":list(p),"ease":"smooth"} for i,p in path]}
        for path in STROKES]}
    for name,data in (("base.json",scene),("acting.json",recipe)):
        (out/name).write_text(json.dumps(data,indent=2))
    return out


if __name__=="__main__":
    print(make(sys.argv[1] if len(sys.argv)>1 else "renders/pen"))
