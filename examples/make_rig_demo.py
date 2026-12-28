"""Original neutral rig diagnostics: IK reach, weighted sleeve, expression mesh.
This is an engine demo, not the Mak'sWebsites brand character.
"""
from __future__ import annotations
import json,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from make_demo import generate

def grid(xs,ys):
    vs=[[x,y] for y in ys for x in xs];n=len(xs);ts=[]
    for j in range(len(ys)-1):
        for i in range(n-1):
            a=j*n+i;b=a+1;c=a+n;d=c+1;ts.extend([[a,b,d],[a,d,c]])
    return vs,ts

def make(out):
    out=Path(out);generate(out)
    # This pose follows the v0.1 original illustrative figure, not any existing brand.
    arm=Image.new("RGBA",(166,58));d=ImageDraw.Draw(arm)
    d.rounded_rectangle((1,3,164,55),radius=25,fill="#237a79",outline="#182237",width=4)
    d.polygon([(16,10),(138,10),(157,20),(138,28),(18,30)],fill="#36928e")
    d.line([(20,42),(133,42)],fill="#145a61",width=3)
    d.rounded_rectangle((141,6,164,53),radius=8,fill="#15464f",outline="#182237",width=3)
    arm.save(out/"ink/arm.png")
    hand=Image.new("RGBA",(64,44));d=ImageDraw.Draw(hand)
    d.rounded_rectangle((2,4,36,39),radius=12,fill="#f4b79b",outline="#182237",width=3)
    d.rounded_rectangle((22,11,61,21),radius=5,fill="#f4b79b",outline="#182237",width=2)
    d.rounded_rectangle((17,22,35,32),radius=4,fill="#d97c75",outline="#182237",width=2)
    hand.save(out/"ink/hand.png")
    xs=[0,20,45,65,75,85,95,105,125,145,166];ys=[0,14,29,44,58]
    vertices,triangles=grid(xs,ys)
    weights=[]
    for x,y in vertices:
        b=max(0,min(1,(x-52)/66));weights.append({"upper":1-b,"lower":b})
    eyes_v,eyes_tri=grid([172,200,235,270,305,342,370],[370,396,431])
    eye_delta=[[0,(398-y)*.75] for x,y in eyes_v]
    mouth_v,mouth_tri=grid([239,251,270,289,301],[472,485,501])
    mouth_delta=[[(x-270)*.17, -9 if x<258 or x>282 else 4] for x,y in mouth_v]
    scene=json.loads((out/"scene.json").read_text())
    scene["canvas"].update(duration=5,fps=24)
    scene["camera"]={"keyframes":[{"t":0,"scale":1},{"t":5,"scale":1.02,"y":-3}]}
    def a(i):return f"ink/layer-{i:03d}.png"
    title=Image.new("RGBA",(540,960));d=ImageDraw.Draw(title)
    try:f=ImageFont.truetype("DejaVuSans-Bold.ttf",22);small=ImageFont.truetype("DejaVuSans.ttf",15)
    except OSError:f=ImageFont.load_default();small=f
    d.text((50,70),"ANIMEI  /  ARTICULATION",font=f,fill="#f5ecd9")
    d.text((50,900),"IK REACH  •  SKIN MESH  •  EXPRESSION",font=small,fill="#9cc9bd")
    title.save(out/"ink/title.png")
    scene["layers"]=[
        {"id":"background","asset":a(0),"z":0},
        {"id":"char","transform":{"x":-40,"y":0},"keyframes":[{"t":2,"y":-5},{"t":5,"y":0}]},
        {"id":"body","parent":"char","asset":a(1),"z":1},
        {"id":"upper","parent":"char","transform":{"x":362,"y":620}},
        {"id":"lower","parent":"upper","transform":{"x":85,"y":0}},
        {"id":"reach","parent":"char","transform":{"x":389,"y":776},"keyframes":[{"t":.35,"x":389,"y":776},{"t":.8,"x":464,"y":741},{"t":1.25,"x":510,"y":674},{"t":1.7,"x":517,"y":593},{"t":2.15,"x":483,"y":518},{"t":2.6,"x":453,"y":491},{"t":3.0,"x":453,"y":491},{"t":3.45,"x":483,"y":518},{"t":3.85,"x":517,"y":593},{"t":4.15,"x":510,"y":674},{"t":4.5,"x":464,"y":741},{"t":4.9,"x":389,"y":776}]},
        {"id":"sleeve","parent":"char","asset":"ink/arm.png","transform":{"x":362,"y":591},"mesh":{"vertices":vertices,"triangles":triangles,"weights":weights},"z":2},
        {"id":"hand","parent":"lower","asset":"ink/hand.png","pivot":[7,22],"transform":{"x":81,"y":0},"z":3},
        {"id":"head-pivot","parent":"char","pivot":[270,565],"transform":{"x":270,"y":565},"keyframes":[{"t":1.8,"rotation":-4},{"t":2.6,"rotation":-2},{"t":3.5,"rotation":3},{"t":5,"rotation":0}]},
        {"id":"face","parent":"head-pivot","asset":a(2),"z":4},
        {"id":"eyes","parent":"head-pivot","asset":a(3),"z":5,"mesh":{"vertices":eyes_v,"triangles":eyes_tri,"morphs":{"blink":eye_delta},"morph_keys":{"blink":[{"t":.96,"value":0},{"t":1.08,"value":1},{"t":1.2,"value":0},{"t":3.8,"value":0},{"t":3.9,"value":1},{"t":4,"value":0}]}}},
        {"id":"mouth","parent":"head-pivot","asset":a(13),"z":6,"mesh":{"vertices":mouth_v,"triangles":mouth_tri,"morphs":{"smile":mouth_delta},"morph_keys":{"smile":[{"t":0,"value":0},{"t":1.9,"value":1},{"t":3.4,"value":1},{"t":4.8,"value":0}]}}},
        {"id":"title","asset":"ink/title.png","z":9}]
    scene["ik"]=[{"upper":"upper","lower":"lower","target":"reach","upper_length":85,"lower_length":81,"bend":1}]
    (out/"rig-scene.json").write_text(json.dumps(scene,indent=2));return out/"rig-scene.json"
if __name__=="__main__":print(make(Path(sys.argv[1] if len(sys.argv)>1 else "renders/rig")))
