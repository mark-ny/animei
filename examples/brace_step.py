"""Brace Step: full body painted animation of a step, load, lever, recovery.

Reuses the already published original Relaylight character and station art;
new choreography and contact timing are authored locally. No model calls.
"""
from __future__ import annotations
import argparse
import math
import tempfile
from pathlib import Path

from anime_engine.core import Scene, Track, matrix
from anime_engine.project_bundle import _rename_noreplace, _target
from anime_engine.rig import point, cross
from examples import relaylight as r

FPS = 24
FRAMES = 144
CONTACT_START = 29
CONTACT_END = 84
# Deliberate lead-foot plant, then a rear-foot recovery step. Feet are
# registered at their original anatomical ankles; sole rotation is zero
# throughout stance. Source-local units, converted to native pixels.
FOOT_PHASES = {
    "front-leg": (7, 25, (630., 1290.), (770., 1290.), 100., -9.),
    "rear-leg": (89, 109, (65., 1283.), (365., 1283.), 115., 12.),
}
SAMPLES = (0, 7, 15, 24, 29, 38, 49, 60, 72, 84, 89,
           98, 109, 117, 123, 132, 143)


def values(rows, f, names):
    tr = Track(dict(zip(names, rows[0][1:])),
               [r.k(row[0], **dict(zip(names, row[1:]))) for row in rows],
               FRAMES/FPS)
    v = tr.evaluate(f/FPS)
    return tuple(v[n] for n in names)


def foot(name, f):
    lo, hi, a, b, lift, tilt = FOOT_PHASES[name]
    u = max(0., min(1., (f-lo)/(hi-lo)))
    w = r.smooth(u)
    arch = math.sin(math.pi*u)**2
    return ((a[0]+(b[0]-a[0])*w, a[1]+(b[1]-a[1])*w-lift*arch),
            tilt*arch)


def pose(f):
    dx, dy, tilt = values((
        (0,-92,38,-4),(6,-96,61,-8),(14,-72,55,-2),
        (25,-24,42,2),(29,0,26,1),(36,3,48,4),
        (52,-6,90,7),(65,-26,112,10),(76,-20,96,7),
        (84,24,82,4),(90,58,72,3),(99,110,58,0),
        (109,100,43,-4),(119,91,-5,-9),(131,90,-9,-8),(143,90,-6,-8)),f,
        ("x","y","rotation"))
    hip = r.add(r.HIP,(dx,dy))
    lever_angle = values(((0,r.START_ANGLE),(29,r.START_ANGLE),(38,r.START_ANGLE-9),
                (64,-170),(71,-166),(143,-166)),f,("rotation",))[0]
    grip = r.add(r.PIVOT,r.rotate((r.LEVER_LENGTH,0),lever_angle))
    grip_rot=values(((0,0),(29,0),(38,-3),(64,-26),
                     (72,-14),(84,-12),(143,-12)),f,("rotation",))[0]
    off=r.rotate(r.GRIP_OFFSET,grip_rot)
    contact=((grip[0]-r.ACTOR[0])/r.SCALE-off[0],
             (grip[1]-r.ACTOR[1])/r.SCALE-off[1])
    # Approach separated from the stationary handle, then exact physical
    # contact through the load and detent; explicitly let go and retract.
    if f < CONTACT_START:
        wx,wy=values(((0,730,635),(7,720,652),(15,760,575),
                      (25,859,570),(CONTACT_START,*contact)),f,("x","y"))
        wrist=(wx,wy)
        wrist_rot=values(((0,12),(15,-10),(29,0)),f,("rotation",))[0]
    elif f <= CONTACT_END:
        wrist=contact; wrist_rot=grip_rot
    else:
        wrist=values(((CONTACT_END,*contact),(91,748,660),(101,704,730),
                      (114,630,687),(126,625,676),(143,627,679)),f,("x","y"))
        wrist_rot=values(((84,-12),(100,35),(114,56),(143,56)),f,("rotation",))[0]
    starts={};targets={};rotations={}
    for name,(a,b,c) in r.CHAINS.items():
        starts[name]=r.add(hip,r.rotate(r.sub(a,r.HIP),tilt if name.endswith("arm") else tilt*.45))
        if name=="front-arm":
            targets[name]=wrist
            rotations[name]=wrist_rot
        elif name=="rear-arm":
            sx,sy=values(((0,-20,0),(10,-34,-18),(24,16,10),(38,12,-8),
                          (64,-30,-16),(84,14,0),(100,78,-35),(114,50,-20),
                          (143,50,-20)),f,("x","y"))
            targets[name]=r.add(r.add(hip,r.rotate(r.sub(c,r.HIP),tilt)),(sx,sy))
            rotations[name]=tilt*.5
        else:
            targets[name],rotations[name]=foot(name,f)
    head=values(((0,-5),(7,4),(17,-2),(29,0),(46,7),(64,10),
                 (75,-8),(85,-5),(98,1),(110,-7),(123,-11),(143,-9)),f,
                ("rotation",))[0]
    return dict(hip=hip,tilt=tilt,starts=starts,targets=targets,rotations=rotations,
                grip=grip,lever_angle=lever_angle,headrot=head)


def check_reach():
    for f in range(FRAMES+1):
        p=pose(f)
        for name in r.CHAINS:
            l1,l2,*_=r.chainspec(name)
            d=math.dist(p["starts"][name],p["targets"][name])
            if not abs(l1-l2)+1e-5<d<l1+l2-1e-5:
                raise ValueError(f"unreachable {name} frame {f}: {d:.2f} of {l1+l2:.2f}")


def scene_doc(parts,pivot,out):
    check_reach()
    # Preserve the original source registration, meshes and layer order.
    # The new motion is fully authored and independent of the old tracks.
    d=r.scene_doc(parts,pivot,out)
    d["canvas"]["duration"]=FRAMES/FPS
    layers={x["id"]:x for x in d["layers"]}
    sampled=[pose(f) for f in range(FRAMES+1)]
    def sample(name,fn):
        layers[name]["keyframes"]=[r.k(f,"linear",**fn(p,f)) for f,p in enumerate(sampled)]
    sample("hips",lambda p,f:dict(x=p["hip"][0],y=p["hip"][1],rotation=p["tilt"]))
    sample("lever",lambda p,f:dict(rotation=p["lever_angle"]))
    sample("neck-control",lambda p,f:dict(rotation=p["headrot"]))
    for name in r.CHAINS:
        sample(name+"-upper",lambda p,f,name=name:dict(x=p["starts"][name][0],y=p["starts"][name][1]))
        sample(name+"-target",lambda p,f,name=name:dict(
            x=p["targets"][name][0],y=p["targets"][name][1],rotation=p["rotations"][name]))
    for leg in ("front","rear"):
        name=leg+"-leg"
        def shadow(p,f,name=name):
            x,y=p["targets"][name]
            start=r.CHAINS[name][2][1]
            lift=max(0.,start-y)
            return dict(x=r.ACTOR[0]+r.SCALE*(x+35),
                        y=r.ACTOR[1]+r.SCALE*1462,
                        opacity=max(.22,1-lift/150),scale=.63+lift*.001)
        sample(leg+"-shadow",shadow)
    layers["head"]["cels"]=[{"t":0,"asset":"part-head.png"},
                           {"t":115/FPS,"asset":"part-head-smile.png"}]
    lights={
        "lamp-aura":((0,0),(62,0),(68,.9),(73,.45),(82,.78),(143,.8)),
        "room-wash":((0,0),(61,0),(79,.7),(143,.65)),
        "socket-glow":((0,0),(62,0),(69,.85),(84,.4),(143,.45)),
        "reflected-face-light":((0,0),(62,0),(80,.55),(143,.42)),
    }
    for name,rows in lights.items():
        layers[name]["keyframes"]=[r.k(f,opacity=v) for f,v in rows]
    # Full body uninterrupted throughout both contacts and stepping. Only
    # after both boots are planted is the close reaction allowed to cut in.
    d["camera"]["keyframes"]=[r.k(0,x=12,y=-10,scale=1.04),
             r.k(64,x=5,y=-10,scale=1.04),r.k(118,x=5,y=-10,scale=1.04),
             r.k(119,"hold",x=-225,y=204,scale=2.05),
             r.k(143,x=-240,y=217,scale=2.14)]
    return d


def audit(scene,parts,pivot,draw_samples=True):
    worst=0.; grip_gap=0.; area=1e9; triangles=0; stance=0
    max_swing={key:0. for key in FOOT_PHASES}
    support=[]
    seams=[]; soles=[]; grips=[]; free=[]
    for f in range(FRAMES):
        t=f/FPS;p=pose(f);world=scene.world_matrices(t)[0]
        planted=[]
        for name,chain in zip(r.CHAINS,scene.ik):
            target=point(world[chain.target],0,0)
            worst=max(worst,math.dist(point(world[chain.lower],chain.b,0),target))
            m=scene.ids[name]["mesh"]
            dest=m.deform(t,name,world,scene.bind,(1,0,0,1,0,0))
            m.check_pose(dest)
            for a,b,c in m.triangles:
                area=min(area,cross(dest[a],dest[b],dest[c])/cross(m.vertices[a],m.vertices[b],m.vertices[c]))
                triangles+=1
            if name in FOOT_PHASES:
                lo,hi,a,b,*_=FOOT_PHASES[name]
                if f<=lo or f>=hi:
                    expected=a if f<=lo else b
                    if math.dist(target,r.add(r.ACTOR,(r.SCALE*expected[0],r.SCALE*expected[1])))>1e-5:
                        raise ValueError(f"stance drift {f}/{name}")
                    if abs(p["rotations"][name])>1e-8:raise ValueError("stance tilt")
                    stance+=1;planted.append(name)
                else:
                    max_swing[name]=max(max_swing[name],(a[1]-p["targets"][name][1])*r.SCALE)
        if not planted: raise ValueError("no planted foot")
        support.append(planted)
        hand=point(world["front-arm-target"],*r.GRIP_OFFSET)
        lever=point(world["lever"],pivot[0]+r.LEVER_LENGTH,pivot[1])
        if CONTACT_START<=f<=CONTACT_END:
            grip_gap=max(grip_gap,math.dist(hand,lever))
        if f in (0,15,25,29,52,64,84,98,109,117):
            cam=scene.camera.evaluate(t);cam["x"]+=540;cam["y"]+=960
            cm=matrix(cam,(540,960))
            for name in r.CHAINS:
                distal=name.replace("arm","hand").replace("leg","boot")
                xy=tuple(map(round,point(cm,*point(world[name+"-target"],0,0))))
                if not (0<=xy[0]<1080 and 0<=xy[1]<1920):
                    raise ValueError(f"cropped joint {f}/{name}")
                av=[scene.frame(f,layer_ids={n},transparent=True).getpixel(xy)[3] for n in (name,distal)]
                if min(av)<128: raise ValueError(f"joint alpha {f}/{name}: {av}")
                seams.append(dict(frame=f,chain=name,alpha=av))
            for name in planted:
                boot=name.replace("leg","boot")
                qs=(((720,1448),(805,1450),(900,1455),(978,1450))
                    if boot=="front-boot" else ((45,1426),(100,1435),(160,1445),(240,1450)))
                plane=scene.frame(f,layer_ids={boot},transparent=True)
                box=parts[boot]["box"]
                av=[]
                for x,y in qs:
                    xy=tuple(map(round,point(cm,*point(world[boot],x-box[0],y-box[1]))))
                    av.append(plane.getpixel(xy)[3])
                if min(av)<128:raise ValueError(f"sole alpha {f}/{boot}: {av}")
                soles.append(dict(frame=f,boot=boot,alpha=av))
            if CONTACT_START<=f<=CONTACT_END:
                xy=tuple(map(round,point(cm,*hand)))
                av=[scene.frame(f,layer_ids={n},transparent=True).getpixel(xy)[3] for n in ("front-hand","lever")]
                if min(av)<128:raise ValueError(f"grip alpha {f}: {av}")
                grips.append(dict(frame=f,alpha=av))
            if f in (0,109,117):
                xy=tuple(map(round,point(cm,*lever)))
                av=scene.frame(f,layer_ids={"front-hand"},transparent=True).getpixel(xy)[3]
                if av>8:raise ValueError(f"free grip center still covered {f}: {av}")
                free.append(dict(frame=f,hand_alpha_at_lever_center=av,
                                 center_separation_native_px=math.dist(hand,lever)))
    if max(worst,grip_gap)>1e-4:raise ValueError(f"IK/contact drift {worst}/{grip_gap}")
    return dict(frames=scene.frames,assets=len(scene.assets),triangles_checked=triangles,
                min_triangle_ratio=area,maximum_ik_gap_native_px=worst,
                maximum_grip_gap_native_px=grip_gap,stance_frames_checked=stance,
                at_least_one_support_every_frame=all(support),
                max_swing_native_px=max_swing,
                hip_horizontal_range_native_px=(max(pose(f)["hip"][0] for f in range(FRAMES))-min(pose(f)["hip"][0] for f in range(FRAMES)))*r.SCALE,
                hip_vertical_range_native_px=(max(pose(f)["hip"][1] for f in range(FRAMES))-min(pose(f)["hip"][1] for f in range(FRAMES)))*r.SCALE,
                actual_joint_seams=seams,actual_stance_soles=soles,actual_grips=grips,
                actual_free_grip=free,
                sample_rgba_sha256={str(f):r.sha(scene.frame(f).tobytes()) for f in SAMPLES} if draw_samples else {})


def build(target,quick=False):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".brace-step-") as tmp:
        out=Path(tmp)/"brace-step";out.mkdir()
        parts=r.masks(out);pivot=r.render_prop(out)
        r.dump(out/"scene.json",scene_doc(parts,pivot,out))
        r.dump(out/"project.json",{"version":1,"canvas":{"width":1080,"height":1920,"fps":FPS},
            "shots":[{"id":"brace-step","scene":"scene.json","start":0,"end":FRAMES}]})
        r.dump(out/"brace-step-report.json",audit(Scene(out/"scene.json"),parts,pivot,not quick))
        _rename_noreplace(out,target)
    return target/"project.json"


def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build");b.add_argument("out");b.add_argument("--quick",action="store_true")
    args=p.parse_args();print(build(args.out,args.quick))


if __name__=="__main__":main()
