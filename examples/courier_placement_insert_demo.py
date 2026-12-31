"""A matched, native close insert of the original courier's capsule seating."""
from __future__ import annotations
import argparse,copy,hashlib,json,math,tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageChops,ImageFilter
from anime_engine.core import Scene, IDENTITY, matrix
from anime_engine.rig import point,inv_affine
from anime_engine.native_ink import NativeInk
from anime_engine.project_bundle import _target,_rename_noreplace
from anime_engine.registered_ora import _snapshot
from anime_engine.timeline import Project
from examples import courier_pickup_demo as original,courier_refinement_demo as revised,courier_observatory_stage as stage_art
from examples.lockbox_insert_demo import Drawing
from examples.courier_place_release_demo import PIVOTS,HAND,HANDLE,PROP

W,H=1080,1920
FPS=24
START,END=44,72
N=END-START
S=5
CENTER=(540,900)
OFFSET=(CENTER[0]-S*PROP[0],CENTER[1]-S*PROP[1])
# Native local raster registrations. These are artist bind-space
# similarities, not enlarged bitmaps. Every original vertex is remapped.
CAP_SIZE=(480,640);CAP_OFFSET=(240-S*PROP[0],370-S*PROP[1])
HAND_SIZE=(640,610);HAND_OFFSET=(300-S*PIVOTS["right-hand"][0],85-S*PIVOTS["right-hand"][1])
SLEEVE_SIZE=(1200,2400);SLEEVE_OFFSET=(-S*480,-S*680)
MARKERS=(("capsule-center","capsule-control",PROP,CAP_OFFSET),
         ("handle","capsule-control",HANDLE,CAP_OFFSET),
         ("panel","capsule-control",(822,1325),CAP_OFFSET),
         ("wrist","right-hand",PIVOTS["right-hand"],HAND_OFFSET),
         ("finger-pin","right-hand",HAND,HAND_OFFSET))
BONES=("torso","right-upper","right-lower")

def map_point(p,offset=OFFSET):
    return tuple(S*v+o for v,o in zip(p,offset))

def mdraw(size,offset,ss):
    d=Drawing(ss=ss,size=size);d.ink=NativeInk(*size,S,offset,supersample=ss);return d

def native_art(out,ss):
    # Re-ink the exact published source capsule outline at 5x path
    # registration, adding only small material marks clipped to its alpha.
    d=mdraw(CAP_SIZE,CAP_OFFSET,ss)
    with patch.object(original,"D",d):
        im=original.capsule()
    alpha=im.getchannel("A");paint=d.canvas()
    for p,c,w in [([(776,1284),(792,1279),(817,1282)],"#ead0a1",.75),
                  ([(778,1290),(821,1289),(821,1334)],"#75918b",.62),
                  ([(782,1337),(818,1336)],"#384c51",.65),
                  ([(771,1301),(770,1329)],"#c7ac82",.8),
                  ([(783,1343),(817,1343)],"#ead0a1",.7)]:
        d.line(paint,p,c,w)
    for x,y in [(774,1288),(826,1288),(774,1340),(826,1340)]:
        d.oval(paint,(x-1.6,y-1.6,x+1.6,y+1.6),"#bda57d","#58615b",.5)
    paint.putalpha(ImageChops.multiply(paint.getchannel("A"),alpha))
    im.alpha_composite(paint);im.putalpha(alpha);d.ink.save(im,out/"capsule-detail.png")
    # Original separately drawn hand states are native re-ink, not a
    # scaled raster or synthetic interpolation between open/pinch.
    def hand_factory(*args,**kwargs):return mdraw(HAND_SIZE,HAND_OFFSET,ss)
    with patch.object(revised,"Drawing",hand_factory):
        for state in ("pinch","open"):
            revised.refined_hand(state,ss=ss).save(out/f"hand-detail-{state}.png")
    def sleeve_factory(*args,**kwargs):return mdraw(SLEEVE_SIZE,SLEEVE_OFFSET,ss)
    with patch.object(revised,"Drawing",sleeve_factory):
        revised.revised_sleeve(compressed=True,ss=ss).save(out/"sleeve-detail.png")
    # Directly re-ink original ledge alpha and the released observatory
    # plinth/color reaction path geometry using the same world similarity.
    d=mdraw((W,H),OFFSET,ss)
    with patch.object(original,"D",d):old=d.ink.finish(original.step())
    def stage_factory(*args,**kwargs):return NativeInk(W,H,S,OFFSET,supersample=ss)
    with patch.object(stage_art,"NativeInk",stage_factory):
        stage_art.pedestal_art(out,old,ss)
    # Native insert uses a wider soft penumbra on the contact light, not
    # a flat amber sticker. Retain the independent engraved glyph paint.
    light_path=out/"stage-reaction-full.png"
    with Image.open(light_path) as src:light=src.convert("RGBA")
    with Image.open(out/"stage-plinth-full.png") as src:ledge=src.convert("RGBA")
    top=light.crop((0,0,W,1500))
    soft=ImageChops.multiply(top.getchannel("A").filter(ImageFilter.GaussianBlur(16)),ledge.getchannel("A").crop((0,0,W,1500)))
    top.putalpha(soft);light.paste(top,(0,0));light.save(light_path)
    return old

def camera_matrix(scene,frame):
    tr=scene.camera.evaluate(frame/FPS);tr["x"]+=W/2;tr["y"]+=H/2
    return matrix(tr,(W/2,H/2))

def world_control(source,name,offset):
    pivot=PIVOTS[name] if name!="capsule-control" else PROP
    bind=map_point(pivot,offset)
    keys=[]
    for f in range(START,END+1):
        w=source.world_matrices(f/FPS)[0][name]
        p=map_point(point(w,*pivot));angle=math.degrees(math.atan2(w[1],w[0]))
        if abs(math.hypot(w[0],w[1])-1)>1e-8:raise ValueError("native mapping requires rigid unit world control "+name)
        keys.append({"t":(f-START)/FPS,"x":p[0],"y":p[1],"rotation":angle,"ease":"linear"})
    # Track.base remains neutral for skin binding, t=0 evaluated keys hold pose.
    return {"id":name,"pivot":list(bind),"transform":{"x":bind[0],"y":bind[1]},"keyframes":keys}

def write(path,doc):path.write_text(json.dumps(doc,indent=2)+"\n")

def alpha_at(asset,xy):
    with Image.open(asset) as im:return im.convert("RGBA").getpixel(tuple(round(v) for v in xy))[3]

def build(source,out,ss=2):
    if "audio" in json.loads(Path(source).read_text()):raise ValueError("this original insert recipe accepts silent scenes only")
    p,doc,size,blobs=_snapshot(source);target=_target(out,folder=True)
    if size!=(W,H) or doc["canvas"]["fps"]!=FPS or doc["canvas"]["duration"]!=5:
        raise ValueError("registered native 120-frame observatory action required")
    by={l["id"]:l for l in doc["layers"]}
    required={"stage-far","stage-floor","stage-arch","step-front","stage-seated-light","right-hand","capsule-control",
              "right-sleeve-bend-art","hand-art",*BONES}
    if not required<=by.keys() or by["capsule-control"]["pivot"]!=list(PROP):raise ValueError("original observatory and capsule registration required")
    for name in ("right-hand",*BONES):
        if math.dist(by[name]["pivot"],PIVOTS[name])>1e-7:raise ValueError("bind pivot differs")
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".courier-place-insert-") as td:
        root=Path(td)/"story";wide=root/"wide";insert=root/"insert";wide.mkdir(parents=True);insert.mkdir()
        for name,data in blobs.items():
            dst=wide/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
        wide_path=wide/"observatory-place-scene.json";wide_path.write_bytes(p.read_bytes())
        source_scene=Scene(wide_path)
        # Background is the original soft, static environment plate
        # reframed from the exact source layers; foreground art is native.
        plate=copy.deepcopy(doc);plate.pop("camera",None);plate.pop("audio",None)
        plate["layers"]=[copy.deepcopy(by[n]) for n in ("stage-far","stage-floor","stage-arch")]
        tmp=wide/"background-identity.json";write(tmp,plate)
        bg=Scene(tmp).frame(0);tmp.unlink()
        bg=bg.transform((W,H),Image.Transform.AFFINE,(1/S,0,-OFFSET[0]/S,0,1/S,-OFFSET[1]/S),Image.Resampling.BICUBIC)
        bg.filter(ImageFilter.GaussianBlur(9)).save(insert/"observatory-depth.png")
        old_seat=native_art(insert,ss)
        rows=[{"id":"background","asset":"observatory-depth.png","z":-10},
              {"id":"ledge","asset":"stage-plinth-full.png","z":-5},
              {"id":"seated-light","asset":"stage-reaction-full.png","z":-4,"transform":{"opacity":0},
               "keyframes":[{"t":(f-START)/FPS,"opacity":source_scene.world_matrices(f/FPS)[1]["stage-seated-light"],"ease":"linear"}
                            for f in range(START,END+1)]}]
        for n in BONES:rows.append(world_control(source_scene,n,SLEEVE_OFFSET))
        rows.extend([world_control(source_scene,"capsule-control",CAP_OFFSET),world_control(source_scene,"right-hand",HAND_OFFSET)])
        mesh=copy.deepcopy(by["right-sleeve-bend-art"]["mesh"])
        mesh["vertices"]=[list(map_point(v,SLEEVE_OFFSET)) for v in mesh["vertices"]]
        rows.append({"id":"sleeve-art","asset":"sleeve-detail.png","mesh":mesh,"z":1})
        rows.append({"id":"capsule-art","asset":"capsule-detail.png","parent":"capsule-control","z":2})
        rows.append({"id":"hand-art","parent":"right-hand","z":3,"cels":[{"t":0,"asset":"hand-detail-pinch.png"},
            {"t":(57-START)/FPS,"asset":"hand-detail-open.png"}]})
        for f in range(START,END):
            state=next(c["asset"] for c in reversed(by["hand-art"]["cels"]) if c["t"]<=f/FPS+1e-9)
            if state!=("hand-pinch.png" if f<=56 else "hand-open.png"):raise ValueError("source exposure clock differs")
            if source_scene.world_matrices(f/FPS)[1]["right-sleeve-bend-art"]!=1:raise ValueError("source sleeve exposure differs")
        ins_path=insert/"insert-scene.json"
        write(ins_path,{"version":1,"canvas":{"width":W,"height":H,"fps":FPS,"duration":N/FPS,"background":"#273d4b"},"layers":rows})
        ins=Scene(ins_path)
        # Exact original skinned mesh vertex trajectory is preserved in
        # the native ink similarity, independently of the raster quality.
        old_mesh=source_scene.ids["right-sleeve-bend-art"]["mesh"];new_mesh=ins.ids["sleeve-art"]["mesh"]
        pins=[];errors=[];vertices=[];grips=[];released=[];light_errors=[];cuts=[];seat=[]
        for name,layer,loc,offset in MARKERS:
            asset="capsule-detail.png" if layer=="capsule-control" else "hand-detail-pinch.png"
            prior_asset=wide/("capsule-art.png" if layer=="capsule-control" else "hand-pinch.png")
            al=(alpha_at(prior_asset,loc),alpha_at(insert/asset,map_point(loc,offset)))
            if min(al)<128:raise ValueError("non-visible native matched landmark "+name)
            pins.append({"id":name,"source_alpha":al[0],"insert_alpha":al[1]})
        for name,prior_name,detail_name,loc,offset in (
                ("open-wrist","hand-open.png","hand-detail-open.png",PIVOTS["right-hand"],HAND_OFFSET),
                ("sleeve-wrist","right-sleeve-bend-art.png","sleeve-detail.png",PIVOTS["right-hand"],SLEEVE_OFFSET)):
            al=(alpha_at(wide/prior_name,loc),alpha_at(insert/detail_name,map_point(loc,offset)))
            if min(al)<128:raise ValueError("native wrist registration lacks visible ink")
            pins.append({"id":name,"source_alpha":al[0],"insert_alpha":al[1]})
        support=map_point((800,1350))
        if alpha_at(insert/"stage-plinth-full.png",support)<128 or old_seat.getpixel(tuple(round(v) for v in support))[3]<128:
            raise ValueError("ledge lacks actual native support ink")
        for f in range(START,END+1):
            ow,oo=source_scene.world_matrices(f/FPS);nw,no=ins.world_matrices((f-START)/FPS)
            for name,layer,loc,offset in MARKERS:
                wanted=map_point(point(ow[layer],*loc));actual=point(nw[layer],*map_point(loc,offset))
                errors.append(math.dist(actual,wanted))
            om=old_mesh.deform(f/FPS,"right-sleeve-bend-art",ow,source_scene.bind,IDENTITY)
            nm=new_mesh.deform((f-START)/FPS,"sleeve-art",nw,ins.bind,IDENTITY);new_mesh.check_pose(nm)
            vertices.extend(math.dist(map_point(a),b) for a,b in zip(om,nm))
            e=math.dist(point(nw["right-hand"],*map_point(HAND,HAND_OFFSET)),point(nw["capsule-control"],*map_point(HANDLE,CAP_OFFSET)))
            if f<=56:grips.append(e)
            else:released.append(e)
            if f>=48:seat.append(math.dist(point(nw["capsule-control"],*map_point(PROP,CAP_OFFSET)),CENTER))
            light_errors.append(abs(oo["stage-seated-light"]-no["seated-light"]))
        for f,label in ((START,"wide-to-insert"),(END,"insert-to-wide")):
            # Compare actual screen projection after removing the source
            # camera and applying the declared magnifying similarity;
            # temporal step is a real preceding/current frame difference.
            a=source_scene.world_matrices((f-1)/FPS)[0];b=source_scene.world_matrices(f/FPS)[0]
            ins_w=ins.world_matrices((f-START)/FPS)[0]
            cam=camera_matrix(source_scene,f);res=[];step=[];velocity=[]
            v0,v1=(START,START+1) if f==START else (END-1,END)
            sw0=source_scene.world_matrices(v0/FPS)[0];sw1=source_scene.world_matrices(v1/FPS)[0]
            iw0=ins.world_matrices((v0-START)/FPS)[0];iw1=ins.world_matrices((v1-START)/FPS)[0]
            for name,layer,loc,offset in MARKERS:
                screen=point(cam,*point(b[layer],*loc));expected=map_point(point(inv_affine(cam),*screen))
                actual=point(ins_w[layer],*map_point(loc,offset));res.append(math.dist(expected,actual))
                step.append({"id":name,"native_step_px":math.dist(map_point(point(a[layer],*loc)),actual)})
                s0,s1=[map_point(point(w[layer],*loc)) for w in (sw0,sw1)]
                i0,i1=[point(w[layer],*map_point(loc,offset)) for w in (iw0,iw1)]
                velocity.append(math.dist(tuple(v-u for u,v in zip(s0,s1)),tuple(v-u for u,v in zip(i0,i1))))
            cuts.append({"cut":label,"frame":f,"normalized_same_frame_projection_max_error_px":max(res),"wide_camera_scale":source_scene.camera.evaluate(f/FPS)["scale"],"max_normalized_velocity_error_px_per_frame":max(velocity),"cross_cut_source_step":step})
        if max(errors+vertices+grips+seat+light_errors+[c["max_normalized_velocity_error_px_per_frame"] for c in cuts])>1e-6:raise ValueError("native match or contact differs")
        shots=[{"id":"wide-setup","scene":"wide/observatory-place-scene.json","start":0,"end":START},
               {"id":"close-seat-release","scene":"insert/insert-scene.json","start":0,"end":N},
               {"id":"wide-payoff","scene":"wide/observatory-place-scene.json","start":END,"end":120}]
        write(root/"project.json",{"version":1,"canvas":{"width":W,"height":H,"fps":FPS},"shots":shots})
        project=Project(root/"project.json")
        if project.frames!=120:raise ValueError("source timeline changed")
        report={"frames":120,"fps":FPS,"insert_source_frames":[START,END],"insert_scale":S,"insert_offset":OFFSET,
            "source_scene_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"source_assets":len(blobs),
            "pin_alpha":pins,"ledge_alpha":alpha_at(insert/"stage-plinth-full.png",support),"landmark_checks":len(errors),"max_landmark_error_px":max(errors),
            "mapped_mesh_vertices":len(vertices),"max_mesh_vertex_error_px":max(vertices),"mesh_triangles_checked":len(mesh["triangles"])*(N+1),
            "grip_checks":len(grips),"max_grip_gap_px":max(grips),"max_seated_drift_px":max(seat),
            "final_released_gap_px":released[-1],"max_light_opacity_error":max(light_errors),"cuts":cuts,
            "note":"Native path re-ink foreground, exact source skinned mesh and timing. Soft original background plate intentionally resampled; authored illustration, no physical reconstruction."}
        write(root/"story-report.json",report)
        _rename_noreplace(root,target)
    return target/"project.json"

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("source");parser.add_argument("out");a=parser.parse_args();print(build(a.source,a.out))
