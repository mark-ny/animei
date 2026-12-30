"""Original two-joint pinch/grasp/release calibration with a moving prop."""
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

FPS = 24

def make(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out/"sprites").mkdir(exist_ok=True)
    layers, chains, contacts = [], [], []

    def art(name, size, paint):
        img = Image.new("RGBA", size)
        paint(ImageDraw.Draw(img))
        path = f"sprites/{name}.png"
        img.save(out/path)
        return path

    def node(name, tr=None, parent=None, keys=None, z=0, sprite=None, pivot=(0,0)):
        layer = {"id": name, "transform": tr or {}, "z": z}
        if parent: layer["parent"] = parent
        if keys: layer["keyframes"] = keys
        if sprite: layer.update(asset=sprite, pivot=list(pivot))
        layers.append(layer)

    def font(size):
        try: return ImageFont.truetype("DejaVuSans.ttf", size)
        except OSError: return ImageFont.load_default()

    def backdrop(d):
        d.rectangle((0,0,383,511), fill="#182827")
        d.rectangle((0,120,383,392), fill="#39504d")
        d.rounded_rectangle((12,137,371,375), 16, fill="#536a65", outline="#738b83", width=1)
        d.text((22,29),"ANIMEI / ACTING LAB",font=font(21),fill="#efe7d0")
        d.text((22,61),"PROP-RELATIVE PINCH",font=font(14),fill="#a5c9b7")
        d.line((22,88,362,88),fill="#79938c", width=1)
        d.text((22,434),"APPROACH   /   HOLD   /   RELEASE",font=font(13),fill="#efe7d0")
        d.text((22,464),"Independent prop · Two articulated fingers",font=font(11),fill="#a5c9b7")
    node("bg",sprite=art("bg",(384,512),backdrop))
    node("palm",{"x":106,"y":259},z=2,keys=[
        {"t":.5,"x":111,"y":259},
        {"t":1,"x":116,"y":254},
        {"t":1.5,"x":109,"y":259},
        {"t":2,"x":106,"y":259}])

    def hand(d):
        d.rounded_rectangle((3,12,110,104), radius=33, fill="#bd8866", outline="#5c4236",width=2)
        d.rounded_rectangle((0,32,56,83),radius=10,fill="#426961",outline="#263f39",width=2)
        d.line((43,37,43,79), fill="#7b9a88",width=3)
        d.arc((61,32,105,87),30,140,fill="#97694f",width=2)
    node("palm_art",parent="palm",z=2,sprite=art("hand",(114,114),hand),pivot=(84,58))

    # Actual grip surfaces are y +/- 13 in prop-local space. The prop
    # moves independently rather than being a child of either finger's IK.
    node("prop",{"x":193,"y":259,"rotation":-12},keys=[
        {"t":.5,"rotation":-12,"x":193,"y":259},
        {"t":1,"rotation":13,"x":205,"y":252},
        {"t":1.5,"rotation":-6,"x":193,"y":259},
        {"t":2,"rotation":-12,"x":193,"y":259}])
    def cartridge(d):
        d.rounded_rectangle((5,5,79,31),radius=10,fill="#273d46",outline="#12292f",width=2)
        d.rounded_rectangle((58,6,79,30),radius=5,fill="#c09a54")
        d.line((12,10,51,10),fill="#8cafa8",width=2)
        d.rectangle((27,14,47,23),fill="#a7c2b5")
        d.line((63,9,63,27),fill="#836333",width=1)
        d.line((68,9,68,27),fill="#836333",width=1)
    node("prop_art",parent="prop",z=5,sprite=art("cartridge",(85,36),cartridge),pivot=(42,18))

    for name, side, bend, depth in [("index",-1,1,3),("thumb",1,-1,6)]:
        upper, lower, target = f"{name}_upper",f"{name}_lower",f"{name}_target"
        a,b=48,38
        node(upper,{"x":9,"y":side*28},parent="palm")
        node(lower,{"x":a},parent=upper)
        node(target,{"x":69,"y":side*53},parent="palm")
        node(f"{name}_tip",{"x":b},parent=lower)
        node(f"{name}_anchor",{"y":side*13},parent="prop")
        def segment(length, color, nail=False):
            def paint(d):
                d.rounded_rectangle((2,2,length+(11 if nail else 18),20),radius=9,fill=color,outline="#604739",width=2)
                d.line((14,6,length+2,6),fill="#e0b395",width=2)
                if nail:
                    d.rounded_rectangle((length-3,6,length+7,15),radius=4,fill="#e8bea4",outline="#ba8c74")
            return paint
        node(upper+"_art",parent=upper,z=depth,sprite=art(upper,(a+20,23),segment(a,"#c99170")),pivot=(11,11))
        node(lower+"_art",parent=lower,z=depth+1,sprite=art(lower,(b+20,23),segment(b,"#d6a080",True)),pivot=(11,11))
        chains.append({"upper":upper,"lower":lower,"target":target,"upper_length":a,"lower_length":b,"bend":bend})
        contacts.append({"target":target,"start":4/FPS,"end":44/FPS,"fade_in":8/FPS,"fade_out":8/FPS,
            "follow":{"layer":"prop","point":[0,side*13]},
            "joint_limits":{"lower":[0,145] if bend>0 else [-145,0]}})

    scene={"version":1,"canvas":{"width":384,"height":512,"fps":FPS,"duration":2},"layers":layers,"ik":chains}
    recipe={"version":1,"contacts":contacts}
    for name,data in (("base.json",scene),("acting.json",recipe)):
        (out/name).write_text(json.dumps(data,indent=2))
    return out

if __name__=="__main__":
    print(make(sys.argv[1] if len(sys.argv)>1 else "renders/pinch-grip"))
