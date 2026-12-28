"""Build a public-safe original articulated actor and a reusable acting recipe."""
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

INK = "#142c36"
LIGHT = "#f5e8bb"
TEAL = "#188b84"
HILITE = "#6dd6c2"


def make(out):
    out = Path(out)
    out.mkdir(parents=True,exist_ok=True)
    assets = out/"sprites"
    assets.mkdir(exist_ok=True)
    layers = []
    def art(name,size,draw):
        im=Image.new("RGBA",size)
        draw(ImageDraw.Draw(im))
        im.save(assets/f"{name}.png")
        return f"sprites/{name}.png"
    def layer(name,parent,tr,z,asset=None,pivot=(0,0)):
        item={"id":name,"transform":tr,"z":z}
        if parent:item["parent"]=parent
        if asset:item.update(asset=asset,pivot=list(pivot))
        layers.append(item)
    def back(d):
        d.rectangle((0,0,539,959),fill="#101c28")
        d.ellipse((40,160,500,780),fill="#17404a")
        d.ellipse((85,741,455,804),fill="#102c32")
        try:
            f=ImageFont.truetype("DejaVuSans-Bold.ttf",26)
            s=ImageFont.truetype("DejaVuSans.ttf",17)
        except OSError:f=s=ImageFont.load_default()
        d.text((45,62),"ANIMEI / ACTING LAB",font=f,fill=LIGHT)
        d.text((45,105),"POSE PHRASES  +  FOLLOW THROUGH",font=s,fill=HILITE)
        d.line((45,142,495,142),fill=HILITE,width=2)
        d.text((45,859),"ANTICIPATE   •   PRESENT   •   SETTLE",font=s,fill=LIGHT)
    layer("bg",None,{},0,art("background",(540,960),back))
    layer("root",None,{"x":270,"y":516},1)
    def limb(kind,color,length,width):
        def draw(d):
            d.rounded_rectangle((1,1,width-2,length-2),radius=width//2-2,fill=color,outline=INK,width=4)
            d.line((width//2-6,17,width//2-6,length-17),fill=HILITE,width=3)
        return art(kind,(width,length),draw)
    thigh=limb("thigh","#377075",100,50)
    shin=limb("shin","#215861",107,46)
    shoe=art("shoe",(86,39),lambda d:d.rounded_rectangle((1,1,84,37),radius=17,fill=LIGHT,outline=INK,width=4))
    for side,x in [("l",-48),("r",48)]:
        layer(f"thigh_{side}","root",{"x":x,"y":15},2,thigh,(25,14))
        layer(f"shin_{side}",f"thigh_{side}",{"x":25,"y":88},3,shin,(23,13))
        layer(f"foot_{side}",f"shin_{side}",{"x":23,"y":94},4,shoe,(43,4))
    layer("chest","root",{},7)
    def torso(d):
        d.rounded_rectangle((1,1,177,186),radius=48,fill=TEAL,outline=INK,width=5)
        d.rounded_rectangle((27,25,152,95),radius=20,fill="#22716f",outline=INK,width=4)
        d.ellipse((69,40,111,82),fill=LIGHT,outline=INK,width=4)
        d.line((26,129,153,129),fill=HILITE,width=3)
    upper=limb("upper","#3a9e93",105,50)
    fore=limb("fore","#26746f",95,45)
    hand=art("hand",(48,53),lambda d:d.rounded_rectangle((1,1,46,51),radius=20,fill=LIGHT,outline=INK,width=4))
    for side,x,rot in [("l",-82,12),("r",82,-12)]:
        layer(f"upper_{side}","chest",{"x":x,"y":-128,"rotation":rot},5 if side=="l" else 8,upper,(25,15))
        layer(f"fore_{side}",f"upper_{side}",{"x":25,"y":91},6 if side=="l" else 9,fore,(22,14))
        layer(f"hand_{side}",f"fore_{side}",{"x":22,"y":80},6 if side=="l" else 10,hand,(24,6))
    layer("torso","chest",{"y":-90},7,art("torso",(180,190),torso),(90,95))
    def head(d):
        d.rounded_rectangle((3,3,181,153),radius=56,fill=LIGHT,outline=INK,width=5)
        d.rounded_rectangle((17,37,168,107),radius=31,fill=INK)
        for x in [57,127]:
            d.ellipse((x-9,59,x+9,77),fill=HILITE)
        d.arc((77,84,107,101),0,180,fill=HILITE,width=3)
        d.line((92,5,92,-1),fill=INK,width=5)
    layer("head","chest",{"y":-180},11,art("head",(185,157),head),(92,134))
    def antenna(d):
        d.line((16,28,16,10),fill=INK,width=5)
        d.ellipse((6,0,26,20),fill=HILITE,outline=INK,width=3)
    layer("antenna","head",{"x":92,"y":6},10,art("antenna",(33,30),antenna),(16,28))
    scene={"version":1,"canvas":{"width":540,"height":960,"fps":24,"duration":5},"layers":layers}
    recipe={"version":1,"poses":{
        "idle":{"upper_l":{"rotation":12},"upper_r":{"rotation":-12},"fore_l":{"rotation":0},"fore_r":{"rotation":0},"chest":{"rotation":0},"head":{"rotation":0}},
        "anticipate":{"chest":{"rotation":4},"head":{"rotation":-5},"upper_r":{"rotation":12},"fore_r":{"rotation":-25}},
        "present":{"chest":{"rotation":-4},"head":{"rotation":4},"upper_r":{"rotation":-66},"fore_r":{"rotation":-30},"hand_r":{"rotation":12}},
        "overshoot":{"chest":{"rotation":-6},"head":{"rotation":5},"upper_r":{"rotation":-72},"fore_r":{"rotation":-35}},
        "rebound":{"upper_r":{"rotation":-64},"fore_r":{"rotation":-27},"chest":{"rotation":-3}},
        "rest":{"upper_r":{"rotation":-12},"fore_r":{"rotation":0},"chest":{"rotation":0},"head":{"rotation":0},"hand_r":{"rotation":0}}
    },"beats":[
        {"at":0,"pose":"idle"},
        {"at":.78,"pose":"anticipate","blend":.35},
        {"at":1.48,"pose":"overshoot","blend":.45,"ease":"ease-out"},
        {"at":1.75,"pose":"rebound","blend":.27},
        {"at":2.03,"pose":"present","blend":.28},
        {"at":4.4,"pose":"rest","blend":.82}
    ],"secondary":[
        {"layer":"head","channel":"rotation","amplitude":.8,"period":2.5,"fade":.4},
        {"layer":"chest","channel":"y","amplitude":2,"period":2.5,"fade":.4},
        {"layer":"antenna","channel":"rotation","amplitude":8,"period":.42,"start":1.4,"end":2.2,"fade":.25}
    ]}
    for name,data in [("base.json",scene),("acting.json",recipe)]:
        (out/name).write_text(json.dumps(data,indent=2))
    return out

if __name__=="__main__":
    print(make(sys.argv[1] if len(sys.argv)>1 else "renders/acting"))
