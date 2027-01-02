"""Sunbridge — original courier arrives, recognizes a friend and waves.

Original local registered cel artwork and choreography, no external media.
The existing Skylatch costume/face drawings remain independently editable.
"""
from __future__ import annotations
import argparse, math, random, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from anime_engine.core import Scene, matrix
from anime_engine.project_bundle import _rename_noreplace, _target
from anime_engine.rig import point
from examples import skylatch as s
from examples.emberstep import Art, bbox, ik, xf, a, u, write_cel, distal_overlay
from examples.registration_portrait_demo import curve as C

FPS=24
FRAMES=108
FLOOR=796
EXPOSURES=tuple(sorted(set(range(0,90,2))|set(range(90,108,3))|{107}))
SAMPLES=(0,8,16,24,34,42,48,56,62,70,80,88,98,107)
# Approach, left-then-right weight transfer, settle, raise the hand, wave.
BODY=((0,155,566,3),(8,154,574,4),(16,179,560,3),(24,205,574,4),
      (32,233,567,2),(42,267,563,-1),(48,273,563,-1),
      (56,278,555,-2),(62,279,554,-3),(70,280,554,-3),
      (80,280,555,-2),(88,280,555,0),(98,280,554,-1),(107,280,554,-1))
FEET={"near":(6,24,(186,779),(250,779),32,-12),
      "far":(24,44,(120,779),(315,779),43,16)}
ARMS=((0,-26,116,25,113),(8,-39,108,32,105),(16,18,116,-21,116),
      (24,40,109,-37,108),(34,-25,118,23,111),(44,10,119,-13,117),
      (48,21,113,-17,118),(56,86,26,-22,117),(62,92,-49,-14,117),
      (70,96,-44,-13,118),(76,88,-49,-12,118),(82,95,-44,-11,118),
      (88,65,27,-12,117),(98,12,118,-13,117),(107,10,119,-13,117))
HEAD=((0,6),(8,3),(16,3),(24,1),(34,0),(42,-4),(48,-10),(56,-12),
      (62,-9),(76,-7),(88,-4),(98,-4),(107,-4))
FACIAL=((0,"focus"),(18,"blink"),(22,"focus"),(44,"relief"),(52,"smile"),
        (74,"blink"),(78,"smile"))


def foot(name,f):
    lo,hi,start,end,lift,tilt=FEET[name]
    t=max(0,min(1,(f-lo)/(hi-lo)));w=t*t*(3-2*t);arc=math.sin(math.pi*t)**2
    return (start[0]+(end[0]-start[0])*w,779-lift*arc),tilt*arc


def pose(frame):
    f=max(k for k in EXPOSURES if k<=frame)
    x,y,angle=s.track(BODY,f,("x","y","rotation"));root=(x,y)
    near,np=foot("near",f);far,fp=foot("far",f)
    hn=xf(root,angle,(15,0));hf=xf(root,angle,(-15,0))
    sn=xf(root,angle,(20,-116));sf=xf(root,angle,(-20,-114))
    ax,ay=s.track(tuple((r[0],r[1],r[2]) for r in ARMS),f,("x","y"));bx,by=s.track(tuple((r[0],r[3],r[4]) for r in ARMS),f,("x","y"))
    wn=xf(sn,angle,(ax,ay));wf=xf(sf,angle,(bx,by))
    return dict(f=f,root=root,angle=angle,head=xf(root,angle,(4,-127)),
        headrot=s.track(HEAD,f,("rotation",))[0],
        near=(hn,ik(hn,near,s.THIGH,s.SHIN,-1),near),
        far=(hf,ik(hf,far,s.THIGH,s.SHIN,-1),far),near_pitch=np,far_pitch=fp,
        arm=(sn,ik(sn,wn,s.UPPER,s.LOWER,1),wn),back=(sf,ik(sf,wf,s.UPPER,s.LOWER,1),wf))


def palm(p,which,ss):
    # Distinct open hand drawing. The wrist pivots independently of the
    # elbow while waving; keep the original registered wrist center.
    q=dict(p);f=p["f"]
    if which=="arm" and 56<=f<=86:
        q["f"]=40
        sh,e,w=p[which]
        # Slight flexion oscillation, bounded to +/- 12 degrees at the wrist.
        ang=math.degrees(math.atan2(w[1]-e[1],w[0]-e[0]))+12*math.sin((f-56)*math.pi/8)
        q[which]=(sh,xf(w,ang,(-30,0)),w)
    else:q["f"]=0
    return s.hand(q,which,ss)


def coat(p,ss):
    # Source scarf follows the walking momentum, then settles as both boots plant.
    q=dict(p);f=p["f"]
    if f>44:q["f"]=round(44+38*min(1,(f-44)/20))
    return s.torso(q,ss)


def bridge(ss):
    """Original continuous sandstone terrace, distinct from Skylatch's gap."""
    da=Art((-100,0,1180,1920),ss);im=da.canvas();rng=random.Random(6201)
    da.pg(im,[(-50,796),(590,796),(590,960),(-50,960)],("#557076","#253e53"),edge=s.INK,w=1.5)
    da.pg(im,[(-50,765),(590,765),(590,796),(-50,796)],("#d0ba8d","#80918a"),edge="#405a61",w=1.1)
    da.taper(im,[(-50,795),(590,795)],"#f4d0a1",2.15,1.35)
    for x in range(-60,620,46):
        da.line(im,[(x,765),(x-13,794)],"#677b77",1.1)
    # Low rail below the horizon and acanthus-like post ornaments.
    for x in (-25,55,455,535):
        da.pg(im,[(x-6,737),(x+7,737),(x+9,765),(x-8,765)],("#879e95","#536e75"),edge="#405b66",w=.75)
        da.pg(im,[(x-10,735),(x,727),(x+11,735),(x+6,741),(x-6,741)],("#c2b79a","#798b84"),edge="#596c6d",w=.7)
    for x0,x1 in [(-53,62),(448,590)]:
        da.pg(im,[(x0,741),(x1,740),(x1,746),(x0,747)],("#c6ad86","#748a85"),edge="#617a7c",w=.75)
    for j in range(400):
        x=rng.uniform(-48,588);y=rng.uniform(770,956)
        da.taper(im,[(x,y),(x+rng.uniform(2,9),y+rng.uniform(-1,1))],rng.choice(["#a2a58a","#5a747a","#354f62"]),rng.uniform(.45,1.15),.2)
    return da.done(im)


def doc(origins):
    layers=[s.layer("sky-depth",-30,"stage",transform={"x":-100}),
            s.layer("terrace",-22,"bridge",transform={"x":-100})]
    for name in ("near","far"):
        def shadow(f):
            b=pose(f)[name][-1];lift=779-b[1]
            return s.hold(f,x=2*(b[0]+12),y=FLOOR*2,opacity=max(.12,1-lift/48),scale=1+lift/100)
        layers.append(s.layer(name+"-shadow",-19,"shadow",pivot=[100,17],keys=[shadow(f) for f in EXPOSURES]))
    layers += [s.cel_layer("far-leg",-10,origins["far-leg"]),s.cel_layer("near-leg",-9,origins["near-leg"]),
        s.cel_layer("back-sleeve",-8,origins["back-sleeve"]),s.cel_layer("back-hand",-7,origins["back-hand"]),
        s.cel_layer("near-sleeve",-1,origins["near-sleeve"]),s.cel_layer("torso",0,origins["torso"]),
        s.layer("head",-.5,pivot=[110,182],keys=[s.hold(f,x=pose(f)["head"][0]*2,y=pose(f)["head"][1]*2,rotation=pose(f)["headrot"]+pose(f)["angle"]*.45) for f in EXPOSURES],cels=[(f,"head-"+e) for f,e in FACIAL]),
        s.cel_layer("near-forearm",5,origins["near-forearm"]),s.cel_layer("near-hand",6,origins["near-hand"]),
        s.layer("foreground",10,"foreground",transform={"x":-100})]
    return {"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS,"duration":FRAMES/FPS,"background":"#17263d"},"layers":layers,
            "camera":{"keyframes":[s.key(0,x=45,y=-24,scale=1.07),s.key(44,x=-22,y=-25,scale=1.07),s.key(56,x=-27,y=-24,scale=1.09),s.key(107,x=-45,y=-12,scale=1.13)]}}


def audit(scene):
    min_alpha=255;max_error=0.;stance=0;wave_alpha=[];wrist_checks=[]
    def sample(name,q,f):
        lay=scene.ids[name];im=lay["cels"][max(i for i,t in enumerate(lay["times"]) if t<=f/FPS)][1]
        tr=lay["track"].evaluate(f/FPS);x=round(q[0]*2-tr["x"]);y=round(q[1]*2-tr["y"])
        return im.getpixel((x,y))[3] if 0<=x<im.width and 0<=y<im.height else 0
    for f in range(FRAMES):
        p=pose(f);vals=[];planted=0
        for name,l1,l2 in (("near",s.THIGH,s.SHIN),("far",s.THIGH,s.SHIN),("arm",s.UPPER,s.LOWER),("back",s.UPPER,s.LOWER)):
            start,joint,end=p[name];max_error=max(max_error,abs(math.dist(start,joint)-l1),abs(math.dist(joint,end)-l2))
            if name in FEET:
                vals.extend([sample(name+"-leg",q,f) for q in (joint,end)])
                lo,hi,*_=FEET[name]
                if p["f"]<=lo or p["f"]>=hi:
                    if abs(end[1]-779)>1e-8 or abs(p[name+"_pitch"])>1e-8:raise ValueError("stance drift")
                    vals.extend(sample(name+"-leg",(end[0]+x,FLOOR-.9),f) for x in range(-12,40))
                    planted+=1;stance+=1
            else:
                sleeve,hand=("near-sleeve","near-hand") if name=="arm" else ("back-sleeve","back-hand")
                vals.extend((sample(sleeve,start,f),sample(sleeve,a(end,u(joint,end),-4),f),sample(hand,end,f),sample("torso",start,f)))
                if f in SAMPLES:
                    cam=scene.camera.evaluate(f/FPS);cam["x"]+=540;cam["y"]+=960;cm=matrix(cam,(540,960));xy=tuple(map(round,point(cm,end[0]*2,end[1]*2)))
                    if not(0<=xy[0]<1080 and 0<=xy[1]<1920):raise ValueError("wrist cropped")
                    aa=scene.frame(f,layer_ids={hand},transparent=True).getpixel(xy)[3];vals.append(aa)
                    wrist_checks.append({"frame":f,"hand":name,"alpha":aa})
                    if 56<=f<=86 and name=="arm":wave_alpha.append(aa)
        if not planted:raise ValueError(f"no planted foot {f}")
        min_alpha=min(min_alpha,*vals)
        if min(vals)<128:raise ValueError(f"detached joint or sole {f}: {min(vals)}")
    if max_error>1e-6:raise ValueError("limb length drift")
    return dict(frames=FRAMES,exposures=len(EXPOSURES),layers=len(scene.ids),source_pixels=scene.total_pixels,
                planted_foot_frames=stance,max_limb_error_design_px=max_error,minimum_attachment_alpha=min_alpha,
                actual_wrist_samples=wrist_checks,raised_hand_sample_alpha=wave_alpha,
                native_sample_sha256={str(f):s.sha(scene.frame(f).tobytes()) for f in SAMPLES})


def build(target,ss=2):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".sunbridge-") as td:
        out=Path(td)/"sunbridge";out.mkdir()
        s.stage(ss).save(out/"stage.png");bridge(ss).save(out/"bridge.png");s.foliage(ss).save(out/"foreground.png")
        s.shadow_sprite().save(out/"shadow.png")
        for exp in sorted({e for _,e in FACIAL}):s.head_art(exp,ss).save(out/f"head-{exp}.png")
        writers={"far-leg":lambda p:s.leg(p,"far",ss),"near-leg":lambda p:s.leg(p,"near",ss),
            "back-sleeve":lambda p:s.sleeve(p,"back",ss),"back-hand":lambda p:palm(p,"back",ss),
            "near-sleeve":lambda p:s.sleeve(p,"arm",ss),"near-hand":lambda p:palm(p,"arm",ss),"torso":lambda p:coat(p,ss)}
        origins={k:[] for k in writers};origins["near-forearm"]=[]
        for f in EXPOSURES:
            p=pose(f)
            for name,maker in writers.items():
                da,im=maker(p);xy=write_cel(out,f"{name}-{f:03}",da,im);origins[name].append((f,xy))
                if name=="near-sleeve":
                    over,_=distal_overlay(out,f,p,xy);origins["near-forearm"].append((f,over))
        s.write(out/"scene.json",doc(origins));s.write(out/"project.json",{"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},"shots":[{"id":"sunbridge","scene":"scene.json","start":0,"end":FRAMES}]})
        s.write(out/"sunbridge-report.json",audit(Scene(out/"scene.json")))
        _rename_noreplace(out,target)
    return target/"project.json"

if __name__=="__main__":
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True);b=sub.add_parser("build");b.add_argument("out");b.add_argument("--ss",type=int,choices=[1,2],default=2);args=p.parse_args()
    if args.command=="build":print(build(args.out,args.ss))
