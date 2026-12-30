"""Original front-facing robot side-step phrase, with staged weight transfers."""
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
from contact_demo import make as make_rig

FPS=24
DURATION=4.5
STEPS=[
    ("right",6,24,310,32),
    ("left",30,48,190,26),
    ("right",54,72,370,32),
    ("left",78,96,250,26),
]

def make(directory):
    out=make_rig(directory)
    scene=json.loads((out/"base.json").read_text())
    scene["canvas"]["duration"]=DURATION
    root=next(layer for layer in scene["layers"] if layer["id"]=="root")
    root["transform"]={"x":190,"y":604}
    # The pelvis shifts toward support, rises through drive, then lowers
    # on touchdown; the contact compiler owns only the two feet.
    body=[(6,177,611),(15,192,600),(24,215,609),(30,232,610),
          (39,247,600),(48,250,607),(54,237,611),(63,252,600),
          (72,275,609),(78,292,610),(87,307,600),(96,310,607),
          (108,310,604)]
    root["keyframes"]=[{"t":i/FPS,"x":x,"y":y} for i,x,y in body]

    img=Image.new("RGBA",(540,960),"#102432")
    d=ImageDraw.Draw(img)
    d.rounded_rectangle((20,201,520,827),radius=30,fill="#183e48",outline="#284e55",width=2)
    try:
        title=ImageFont.truetype("DejaVuSans-Bold.ttf",30)
        sans=ImageFont.truetype("DejaVuSans.ttf",18)
    except OSError:
        title=sans=ImageFont.load_default()
    d.text((45,66),"ANIMEI / GAIT LAB",font=title,fill="#fae8bb")
    d.text((45,112),"SIDE-STEP • SUPPORT / SWING",font=sans,fill="#8ee0c9")
    d.line((45,150,495,150),fill="#8ee0c9",width=2)
    d.line((45,807,495,807),fill="#8ee0c9",width=2)
    for x in (130,190,250,310,370):
        d.line((x,771,x,817),fill="#93afac",width=1)
        d.ellipse((x-8,767,x+8,783),outline="#8ee0c9",width=2)
    d.text((45,858),"FOUR STEPS / TWO LOCKED IK CHAINS",font=sans,fill="#fae8bb")
    img.save(out/"sprites"/"background.png")

    poses={}
    beats=[]
    # Upper-body counter-motion and a small head tilt anticipate each
    # lateral foot lift; settle at the end rather than loop abruptly.
    for i, frame in enumerate((6,15,24,30,39,48,54,63,72,78,87,96,108)):
        sign=-1 if i//3%2==0 else 1
        if frame==108: sign=0
        pose=f"beat_{frame}"
        poses[pose]={"chest":{"rotation":4*sign},
                     "head":{"rotation":-3*sign},
                     "arm_l":{"rotation":110+12*sign},
                     "arm_r":{"rotation":70+12*sign},
                     "fore_l":{"rotation":-8*sign},
                     "fore_r":{"rotation":8*sign}}
        prev=beats[-1]["at"] if beats else 0
        t=frame/FPS
        beats.append({"at":t,"pose":pose,"blend":t-prev})
    recipe={"version":1,"poses":poses,"beats":beats,"gait":{
        "feet":{"left":{"target":"pin_l","point":[130,775]},
                "right":{"target":"pin_r","point":[250,775]}},
        "steps":[{"foot":side,"start":a/FPS,"end":b/FPS,
                  "point":[x,775],"lift":lift} for side,a,b,x,lift in STEPS]}}
    for name,data in (("base.json",scene),("acting.json",recipe)):
        (out/name).write_text(json.dumps(data,indent=2))
    return out

if __name__=="__main__":
    print(make(sys.argv[1] if len(sys.argv)>1 else "renders/gait-phrase"))
