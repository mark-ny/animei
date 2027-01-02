"""Relay Release: independently registered open/curl/grip hand cels and blink acting.

Uses unchanged published Relaylight source art; no generator/model calls.
Separate hand and face finishing authored using source texture and local masks.
"""
from __future__ import annotations
import argparse, math, tempfile, copy
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
from anime_engine.core import Scene, matrix
from anime_engine.rig import point
from anime_engine.project_bundle import _target, _rename_noreplace
from examples import brace_step as b, relaylight as r

HAND_SIZE=(208,152)
# Cels are held drawings, not interpolated cross-fades, and include a common
# wrist pivot. Coordinates in the original crop, not the transformed screen.
WRIST=(37,76)
HAND_TRACK=((0,"relax"),(14,"open"),(26,"curl"),(29,"grip"),
            (85,"curl"),(89,"open"),(105,"relax"))
FACE_TRACK=((0,"focus"),(12,"focus-half"),(14,"focus-blink"),
            (16,"focus-half"),(18,"focus"),(56,"focus-half"),(57,"focus-blink"),
            (60,"focus-half"),(62,"focus"),(115,"smile"),(126,"smile-half"),
            (128,"smile-blink"),(131,"smile-half"),(133,"smile"))
SAMPLE_FRAMES=(0,14,20,24,28,29,42,64,84,85,89,105,119,126,128,131,133,143)

def _cel_at(track,f):
    return next(name for at,name in reversed(track) if at<=f)

def _mapped_hand(src, variant):
    """Map the alternate painted hand to the approaching wrist.

    Mirrored transpose puts thumb beneath the knuckles, matching the
    original front fist orientation. The source wrist is always at
    (66,41), mapped to the target wrist (37,76). The independent curled
    intermediate uses a smoothly bent finger field while preserving palm.
    """
    # Source rear-hand: upper wrist (66,41), thumb right, fingers down.
    # A transposed field reverses the handed silhouette for the other hand.
    # Input crop translated and resampled only once from the original art.
    sx=0.77; sy=.92
    def uv(x,y):
        if variant=="curl":
            # Distal segment flexes downward; the first 65 pixels are
            # identical to the open palm. Compress and curve only digits.
            z=max(0,x-104)
            xx=x+z*z*.008
            yy=y-z*z*.0037
        elif variant=="relax":
            z=max(0,x-96)
            xx=x+z*z*.0035
            yy=y-z*z*.0008
        else:
            xx=x; yy=y
        return (66+(yy-WRIST[1])/sy, 41+(xx-WRIST[0])/sx)
    quads=[]
    for y0 in range(0,HAND_SIZE[1],8):
        y1=min(y0+8,HAND_SIZE[1])
        for x0 in range(0,HAND_SIZE[0],8):
            x1=min(x0+8,HAND_SIZE[0])
            q=[uv(x0,y0),uv(x0,y1),uv(x1,y1),uv(x1,y0)]
            quads.append(((x0,y0,x1,y1),tuple(c for pt in q for c in pt)))
    return src.transform(HAND_SIZE, Image.Transform.MESH, quads, Image.Resampling.BICUBIC)

def hand_cels(out,parts):
    front=Image.open(out/"part-front-hand.png").convert("RGBA")
    rear=Image.open(out/"part-rear-hand.png").convert("RGBA")
    grip=Image.new("RGBA",HAND_SIZE); grip.alpha_composite(front)
    grip.save(out/"part-hand-grip.png")
    for name in ("open","curl","relax"):
        alternate=_mapped_hand(rear,name)
        # Blend the front wrist's original painted cuff and lower-arm
        # texture to the newly registered palm. Do not carry the old fist's
        # knuckles into alternate cels. A spatial mask protects the source
        # transition; grip drawing retains its complete unmodified crop.
        mask=Image.new("L",HAND_SIZE)
        for x in range(HAND_SIZE[0]):
            a=round(255*(1-r.smooth((x-23)/21)))
            ImageDraw.Draw(mask).line((x,0,x,HAND_SIZE[1]),fill=a)
        im=Image.composite(grip,alternate,mask)
        im.save(out/f"part-hand-{name}.png")
    # Retain the original crop registration but remove the curled
    # knuckle portion from the forearm's overlapping segmentation.
    arm_path=out/"part-front-arm.png"
    im=Image.open(arm_path).convert("RGBA"); clip=Image.new("L",im.size)
    bx=parts["front-arm"]["box"][0]
    pix=clip.load();by=parts["front-arm"]["box"][1]
    for x in range(im.width):
        sx=bx+x
        # Wrist anchor at (885,595). Original fist rises above the
        # forearm along the distal top edge. The horizontal taper alone
        # left a visible pointed highlight in the insert. Cut only that
        # knuckle residue, feather across the actual anatomical cuff and
        # preserve visible alpha at the registered center.
        along=1-r.smooth((sx-885)/15)
        w=r.smooth((sx-863)/23)
        top=553+17*w;bottom=638-15*w
        for y in range(im.height):
            sy=by+y
            contour=r.smooth((sy-top)/4)*(1-r.smooth((sy-bottom+4)/4))
            pix[x,y]=round(255*along*((1-w)+w*contour))
    im.putalpha(ImageChops.multiply(im.getchannel("A"),clip));im.save(arm_path)

def _lid_patch(im, eye, level):
    """Paint independently registered lid contours in the original crop.

    Replace only the visible iris and lash opening with neighboring
    texture; retain brow, hair, nose, lower cheek and silhouette.
    """
    outline,outer,mid,inner,texture_delta=eye
    sz=im.size
    original=im.copy()
    patch=Image.new("L",sz);d=ImageDraw.Draw(patch)
    d.polygon(outline,fill=255)
    patch=patch.filter(ImageFilter.GaussianBlur(1.1))
    dx,dy=texture_delta
    skin=im.transform(sz,Image.Transform.AFFINE,(1,0,dx,0,1,dy),Image.Resampling.BICUBIC)
    if outer[0]>335:
        skin=Image.blend(skin,Image.new("RGBA",sz,(62,36,31,255)),.36)
    skin.putalpha(original.getchannel("A"))
    if level=="half":
        # Half closure masks the upper iris and retains a narrow lower
        # slit of the original eye. It is an individually held cel.
        cutoff=Image.new("L",sz)
        d=ImageDraw.Draw(cutoff)
        x0=min(v[0] for v in outline);x1=max(v[0] for v in outline)
        y0=min(v[1] for v in outline);y1=max(v[1] for v in outline)
        for x in range(x0,x1+1):
            u=(x-x0)/max(1,x1-x0)
            ycut=outer[1]*(1-u)+inner[1]*u+2*math.sin(math.pi*u)-3
            for y in range(y0-3,y1+4):
                d.point((x,y),fill=round(255*(1-r.smooth((y-ycut)/3))))
        patch=ImageChops.multiply(patch,cutoff)
    im=Image.composite(skin,im,patch)
    ss=4;line=Image.new("RGBA",(sz[0]*ss,sz[1]*ss));ld=ImageDraw.Draw(line)
    points=[]
    for i in range(33):
        u=i/32;w=1-u
        pts=(w*w*outer[0]+2*w*u*mid[0]+u*u*inner[0],
             w*w*outer[1]+2*w*u*mid[1]+u*u*inner[1]-(3 if level=="half" else 0))
        points.append(tuple(round(v*ss) for v in pts))
    # Natural lash width tapers at both corners.
    for i,(p0,p1) in enumerate(zip(points,points[1:])):
        thickness=(.65+1.45*math.sin(math.pi*(i+.5)/32))*ss
        ld.line((p0,p1),fill=(48,27,25,235),width=max(1,round(thickness)))
    im.alpha_composite(line.resize(sz,Image.Resampling.LANCZOS))
    im.putalpha(original.getchannel("A"))
    return im

def face_cels(out):
    # Independent manually measured contours for the two expression sources.
    focus=(
       ([(282,241),(287,243),(294,246),(306,249),(317,251),(324,253),
         (330,258),(324,264),(315,268),(307,270),(297,266),(290,260),(284,251)],
         (283,245),(308,265),(328,258),(-3,27)),
       ([(341,263),(349,259),(356,257),(360,262),(357,271),(352,276),(343,273)],
         (341,267),(350,269),(358,261),(-24,9)))
    smile=(
       ([(281,239),(288,240),(297,241),(308,241),(318,242),(326,246),
         (330,252),(324,260),(315,263),(305,261),(293,255),(286,250)],
         (282,242),(305,263),(328,251),(-3,26)),
       ([(340,258),(347,252),(354,249),(360,250),(358,263),(351,269),(342,265)],
         (341,261),(350,264),(358,253),(-24,12)))
    for name,base,eyes in (("focus","part-head.png",focus),("smile","part-head-smile.png",smile)):
        original=Image.open(out/base).convert("RGBA")
        for v in ("closed","half"):
            im=original.copy()
            for eye in eyes: im=_lid_patch(im,eye,v)
            im.save(out/f"part-head-{name}-{'blink' if v=='closed' else 'half'}.png")

def scene_doc(parts,pivot,out):
    d=b.scene_doc(parts,pivot,out)
    ls={x["id"]:x for x in d["layers"]}
    h=ls["front-hand"];h.pop("asset")
    h["cels"]=[{"t":f/r.FPS,"asset":f"part-hand-{a}.png"} for f,a in HAND_TRACK]
    assets={"focus":"part-head.png","smile":"part-head-smile.png"}
    ls["head"]["cels"]=[{"t":f/r.FPS,"asset":assets.get(a,f"part-head-{a}.png")} for f,a in FACE_TRACK]
    # Stronger intentional framing, matching the release choreography:
    # wide observation, a real grip insert (not a scaled exported video),
    # return to body mechanics, then the close reaction.
    d["camera"]["keyframes"]=[r.k(0,x=-25,y=-40,scale=1.15),
       r.k(22,x=-42,y=-45,scale=1.2),
       r.k(23,"hold",x=-650,y=-105,scale=2.75),
       r.k(43,x=-631,y=-96,scale=2.8),
       r.k(44,"hold",x=-42,y=-45,scale=1.2),
       r.k(64,x=-47,y=-43,scale=1.22),
       r.k(118,x=-30,y=-40,scale=1.18),
       r.k(119,"hold",x=-225,y=204,scale=2.05),
       r.k(143,x=-240,y=217,scale=2.14)]
    return d

def audit(scene,wide_scene,parts,pivot,quick):
    # All original contact and stance verification, including every
    # mesh sample, plus cel registration at each exposure transition.
    report=b.audit(wide_scene,parts,pivot,draw_samples=False)
    # The all-body reference checks above deliberately use the uncut wide
    # camera to measure actual feet and wrist seams even across the insert.
    # Independently verify final frame crop and native visible hand/lever
    # contact in the real camera. No sampled hand center outside the frame.
    live=[]
    for f in range(scene.frames):
        cam=scene.camera.evaluate(f/r.FPS)
        if abs(cam["x"])>scene.width*(cam["scale"]-1)/2 or abs(cam["y"])>scene.height*(cam["scale"]-1)/2:
            raise ValueError(f"uncovered frame edge {f}")
        cam["x"]+=540;cam["y"]+=960;cm=matrix(cam,(540,960))
        w=scene.world_matrices(f/r.FPS)[0]
        grip=point(w["front-arm-target"],*r.GRIP_OFFSET)
        xy=tuple(map(round,point(cm,*grip)))
        if b.CONTACT_START<=f<=b.CONTACT_END:
            if not(0<=xy[0]<1080 and 0<=xy[1]<1920):
                raise ValueError(f"grip cropped {f}")
            if f in (29,35,43,44,52,64,75,84):
                av=[scene.frame(f,layer_ids={n},transparent=True).getpixel(xy)[3] for n in ("front-hand","lever")]
                if min(av)<128:raise ValueError(f"actual grip alpha {f}: {av}")
                live.append(dict(frame=f,alpha=av))
    report["actual_camera_contact_samples"]=live
    report["wide_camera_audit"]=True
    reg=[]
    for f,a in HAND_TRACK:
        im=scene.image(f"part-hand-{a}.png")
        # Every new drawn silhouette has a visible registered wrist.
        alpha=im.getpixel(WRIST)[3]
        if alpha<128:raise ValueError(f"hidden wrist {f}/{a}: {alpha}")
        w=scene.world_matrices(f/r.FPS)[0]
        cam=scene.camera.evaluate(f/r.FPS);cam["x"]+=540;cam["y"]+=960
        xy=tuple(map(round,point(matrix(cam,(540,960)),*point(w["front-arm-target"],0,0))))
        aa=scene.frame(f,layer_ids={"front-hand"},transparent=True).getpixel(xy)[3]
        if aa<128:raise ValueError(f"native seam {f}/{a}: {aa}")
        reg.append(dict(frame=f,cel=a,wrist_alpha=aa))
    report["hand_exposure_checks"]=reg
    report["face_exposures"]=list(FACE_TRACK)
    report["sample_rgba_sha256"]={str(f):r.sha(scene.frame(f).tobytes()) for f in SAMPLE_FRAMES} if not quick else {}
    return report

def build(target,quick=False):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".relay-release-") as tmp:
        out=Path(tmp)/"relay-release";out.mkdir()
        parts=r.masks(out);pivot=r.render_prop(out)
        hand_cels(out,parts);face_cels(out)
        final=scene_doc(parts,pivot,out)
        r.dump(out/"scene.json",final)
        wide=copy.deepcopy(final);wide["camera"]=b.scene_doc(parts,pivot,out)["camera"]
        r.dump(out/"wide-audit-scene.json",wide)
        r.dump(out/"project.json",{"version":1,"canvas":{"width":1080,"height":1920,"fps":r.FPS},
          "shots":[{"id":"relay-release","scene":"scene.json","start":0,"end":b.FRAMES}]})
        r.dump(out/"relay-release-report.json",audit(Scene(out/"scene.json"),Scene(out/"wide-audit-scene.json"),parts,pivot,quick))
        (out/"wide-audit-scene.json").unlink()
        _rename_noreplace(out,target)
    return target/"project.json"

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="command",required=True)
    bb=sub.add_parser("build");bb.add_argument("out");bb.add_argument("--quick",action="store_true")
    args=p.parse_args();print(build(args.out,args.quick))

if __name__=="__main__":main()
