"""Native explorer brings a glowing compass to a two-hand presentation."""
import argparse
import copy
import json
import math
from pathlib import Path
import shutil
from PIL import Image

from anime_engine.acting import compile_file
from anime_engine.core import Scene,local_file,matrix,multiply
from anime_engine.rig import point,inv_affine

FPS=12
FRAMES=66
RIGHT_GRIP=(852,1264.8)
LEFT_GRIP=(228,1264.8)
RIM=(902,1318)
COMPASS=(914,1255)
RIGHT=((708,796.8),(801.6,996),(816,1200))
LEFT=((372,796.8),(278.4,996),(264,1200))


def make(source,out):
    source=Path(source).resolve();out=Path(out);out.mkdir(parents=True,exist_ok=True)
    base=copy.deepcopy(json.loads(source.read_text()))
    base["canvas"].update(fps=FPS,duration=FRAMES/FPS);base.pop("camera",None)
    if (base["canvas"]["width"],base["canvas"]["height"])!=(1080,1920):
        raise ValueError("native bilateral explorer is required")
    by_id={l["id"]:l for l in base["layers"]}
    for side,pts in (("right",RIGHT),("left",LEFT)):
        for suffix,p in zip(("upper","lower","hand"),pts):
            if math.dist(by_id[f"{side}-{suffix}"]["pivot"],p)>1e-6:
                raise ValueError("bilateral explorer pivot contract changed")
    by_id["compass-control"].pop("parent")
    states={"eyes-art":{n:f"eyes-{p}.png" for n,p in (("neutral","neutral"),("right","look-right"),
                   ("left","look-left"),("half","half"),("closed","closed"))},
            "brows-art":{n:f"brows-{n}.png" for n in ("neutral","curious","raised")},
            "mouth-art":{"rest":by_id["mouth-art"]["asset"],"gasp":"mouth-D.png"}}
    # Use only the needed registered assets; native full-canvas variants
    # are intentionally bounded by the engine's decoded asset budget.
    paths={p for group in states.values() for p in group.values()}
    for layer in base["layers"]:
        if "asset" in layer:paths.add(layer["asset"])
        if "cels" in layer:paths.update(c["asset"] for c in layer["cels"])
    for name in paths:
        dest=out/name;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(local_file(source.parent,name),dest)
    def curve(name,channel,limits,speed,rows):
        return {"layer":name,"channel":channel,"limits":limits,"max_speed":speed,
                "knots":[{"frame":r[0],"value":r[1],"velocity":r[2] if len(r)>2 else 0} for r in rows]}
    curves=[
        curve("right-upper","rotation",[-30,8],100,[(0,0),(6,3),(15,-10,-18),(24,-20),(36,-20),
                                                    (48,-15),(60,-18),(66,-18)]),
        curve("right-lower","rotation",[-5,78],150,[(0,0),(6,5),(15,38,65),(24,75),(36,75),
                                                      (48,75),(60,70),(66,70)]),
        curve("right-hand","rotation",[-8,45],95,[(0,0),(6,-3),(15,15,25),(24,35),(36,30),
                                                    (48,40),(60,35),(66,35)]),
        # Left free pose anticipates the object before the FK grip blends
        # into actual registered opposite/top rim contact.
        curve("left-upper","rotation",[-65,5],95,[(0,0),(8,0),(18,-10),(24,-20),
                                                   (30,-22),(66,-22)]),
        curve("left-lower","rotation",[-100,5],120,[(0,0),(8,0),(18,-20),(24,-35),
                                                      (30,-42),(66,-42)]),
        curve("left-hand","rotation",[-45,45],90,[(0,0),(18,0),(24,-5),(30,-2),(66,-2)]),
        curve("torso","rotation",[-5,5],25,[(0,0),(8,2),(24,-2),(38,-3),(48,2),(60,0),(66,0)]),
        curve("torso","x",[525,555],60,[(0,540),(8,548),(24,533),(38,529),(48,545),(60,540),(66,540)]),
        curve("head","rotation",[-8,8],40,[(0,0),(7,5),(24,3),(34,-5),(45,2),(60,0),(66,0)]),
        curve("needle-control","rotation",[0,95],200,[(0,0),(30,0),(43,85),(66,85)]),
        curve("compass-glow","opacity",[0,1],4,[(0,.12),(30,.12),(40,.95),(53,.78),(66,.78)]),
    ]
    def event(f,items):
        return {"frame":f,"cels":{n:{"state":value} for n,value in items.items()}}
    cues=[event(0,{"eyes-art":"neutral","brows-art":"neutral","mouth-art":"rest"}),
          event(4,{"eyes-art":"right","brows-art":"curious"}),
          event(19,{"eyes-art":"neutral"}),
          event(27,{"eyes-art":"left"}),
          event(32,{"brows-art":"raised","mouth-art":"gasp"}),
          event(39,{"eyes-art":"neutral"}),
          event(47,{"eyes-art":"half","mouth-art":"rest"}),
          event(48,{"eyes-art":"closed"}),
          event(49,{"eyes-art":"half"}),
          event(50,{"eyes-art":"neutral","brows-art":"curious"}),
          event(60,{"brows-art":"neutral"})]
    recipe={"version":1,"inbetweens":curves,
            "grip_mounts":[{"layer":"compass-control","driver":"right-hand","start_frame":0,"end_frame":FRAMES,
                            "driver_point":list(RIGHT_GRIP),"payload_point":list(RIGHT_GRIP),"tolerance":.001}],
            "fk_grips":[{"upper":"left-upper","lower":"left-lower","hand":"left-hand",
                         "follow":{"layer":"compass-control","point":list(RIM)},"hand_point":list(LEFT_GRIP),
                         "orientation_offset":-175,"bend":-1,"start_frame":24,"end_frame":FRAMES,
                         "fade_in_frames":6,"fade_out_frames":0,
                         "joint_limits":{"upper":[-90,10],"lower":[-105,15],"hand":[-50,55]}}],
            "performance":{"states":states,"cues":cues},
            "camera_framing":{"knots":[{"frame":0,"focus":[540,960],"screen":[540,960],"scale":1},
                                        {"frame":24,"focus":[660,900],"screen":[658,920],"scale":1.04},
                                        {"frame":44,"focus":[650,850],"screen":[645,875],"scale":1.10},
                                        {"frame":66,"focus":[630,900],"screen":[630,920],"scale":1.06}]}}
    src=out/"bilateral-base.json";src.write_text(json.dumps(base,indent=2))
    rec=out/"bilateral-acting.json";rec.write_text(json.dumps(recipe,indent=2))
    compiled=compile_file(src,rec,out/"bilateral-scene.json")
    scene=Scene(compiled);rgaps=[];lgaps=[];orient=[];joints=[];lengths=[];centers=[];margins=[]
    for f in range(FRAMES+1):
        w=scene.world_matrices(f/FPS)[0];right=w["right-hand"];left=w["left-hand"];prop=w["compass-control"]
        rgaps.append(math.dist(point(right,*RIGHT_GRIP),point(prop,*RIGHT_GRIP)))
        centers.append(point(prop,*COMPASS))
        if f>=30:
            lgaps.append(math.dist(point(left,*LEFT_GRIP),point(prop,*RIM)))
            angle=lambda m:math.degrees(math.atan2(m[1],m[0]))
            orient.append(abs(math.remainder(angle(left)-angle(prop)+175,360)))
        for side,pts in (("right",RIGHT),("left",LEFT)):
            a,b,c=pts;u=w[f"{side}-upper"];v=w[f"{side}-lower"];h=w[f"{side}-hand"]
            pa,pb,pc=point(u,*a),point(v,*b),point(h,*c)
            joints.extend((math.dist(pb,point(u,*b)),math.dist(pc,point(v,*c))))
            lengths.extend((abs(math.dist(pa,pb)-math.dist(a,b)),abs(math.dist(pb,pc)-math.dist(b,c))))
        tr=scene.camera.evaluate(f/FPS);tr["x"]+=540;tr["y"]+=960
        center=point(multiply(matrix(tr,(540,960)),prop),*COMPASS)
        radius=76*tr["scale"]*math.hypot(prop[0],prop[1])
        margins.append(min(center[0],1080-center[0],center[1],1920-center[1])-radius)
    report={"frames":FRAMES,"right_mount_samples":len(rgaps),"max_right_grip_gap_px":max(rgaps),
            "left_locked_samples":len(lgaps),"max_left_grip_gap_px":max(lgaps),
            "max_left_orientation_error_deg":max(orient),"joint_checks":len(joints),
            "max_joint_gap_px":max(joints),"max_length_error_px":max(lengths),
            "compass_center_start":centers[0],"compass_center_end":centers[-1],
            "minimum_projected_ring_margin_px":min(margins),
            "left_rim_alpha":Image.open(out/by_id["compass-ring"]["asset"]).convert("RGBA").getpixel(tuple(round(x) for x in RIM))[3]}
    (out/"bilateral-report.json").write_text(json.dumps(report,indent=2))
    return compiled

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("out")
    a=p.parse_args();print(make(a.source,a.out))
