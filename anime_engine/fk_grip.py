"""Solve artist-pivot articulated hand grips to a moving prop after mounts."""
from __future__ import annotations

import math

from .core import IDENTITY, Track, ease, fail, integer, matrix, multiply, number
from .rig import IK, ik_angles, inv_affine, point


def _xy(value,label):
    if not isinstance(value,(list,tuple)) or len(value)!=2:fail(f"{label} needs [x,y]")
    return tuple(number(v,label,-100000,100000) for v in value)


def _nearest(angle,reference):
    return angle+360*round((reference-angle)/360)


def _angle(m):
    return math.degrees(math.atan2(m[1],m[0]))


def _rotate(p,angle):
    r=math.radians(angle);c,s=math.cos(r),math.sin(r)
    return c*p[0]-s*p[1],s*p[0]+c*p[1]


def bake_fk_grips(scene,entries,fps,frames,mounts=()):
    """Bake exact endpoint and orientation constraints on full-canvas FK joints."""
    if not isinstance(entries,list) or len(entries)>8:fail("fk_grips expects up to 8 entries")
    if not entries:return
    if frames+1>10000 or len(entries)*(frames+1)>80000:fail("FK grip sample budget exceeded")
    duration=frames/fps
    layers={l["id"]:l for l in scene["layers"]}
    ids={n:{"id":n,"parent":l.get("parent"),"pivot":_xy(l.get("pivot",[0,0]),"pivot"),
            "track":Track(l.get("transform"),l.get("keyframes"),duration)} for n,l in layers.items()}
    ancestors={}
    for name in ids:
        lineage=set();q=name
        while q is not None:
            if q in lineage or q not in ids:fail("FK grip rig parent cycle or missing parent")
            lineage.add(q);q=ids[q]["parent"]
        ancestors[name]=lineage
    ik=[IK(spec,ids) for spec in scene.get("ik",[])]
    ik_nodes={n for c in ik for n in (c.upper,c.lower,c.target)}
    jobs=[];controlled=set()
    for entry in entries:
        fields={"upper","lower","hand","follow","hand_point","orientation_offset","bend",
                "start_frame","end_frame","fade_in_frames","fade_out_frames","joint_limits"}
        if not isinstance(entry,dict) or not fields<=entry.keys() or set(entry)!=fields:
            fail("fk_grip requires upper/lower/hand, follow, hand_point, orientation_offset, bend, start/end/fade frames, joint_limits")
        names=[entry[key] for key in ("upper","lower","hand")]
        if not all(isinstance(n,str) and n in ids for n in names) or len(set(names))!=3 or set(names)&controlled:
            fail("FK grip needs distinct existing, nonoverlapping artist controls")
        upper,lower,hand=names
        if ids[lower]["parent"]!=upper or ids[hand]["parent"]!=lower:
            fail("FK grip requires upper→lower→hand hierarchy")
        if any(set(names)&ancestors[n] for n in ik_nodes):
            fail("FK grip cannot override an IK chain or its ancestors")
        for n in names:
            node=ids[n];track=node["track"];px,py=node["pivot"]
            # Full-canvas artist controls use neutral x/y=pivot and scale=1;
            # only authored rotations are overridden. Geometry stays fixed.
            if any(any(abs(v-expected)>1e-8 for _,v,_ in track.channels[c])
                   for c,expected in (("x",px),("y",py),("scale",1))):
                fail("FK grip joints require fixed bind pivot translations and unit scale")
        a,b,c=[ids[n]["pivot"] for n in names]
        ab,bc=math.dist(a,b),math.dist(b,c)
        if min(ab,bc)<1:fail("FK grip limb has degenerate bind segment")
        alpha=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))
        beta=math.degrees(math.atan2(c[1]-b[1],c[0]-b[0]))
        follow=entry["follow"]
        if not isinstance(follow,dict) or set(follow)!={"layer","point"}:
            fail("FK grip follow needs layer and local point")
        ref=follow["layer"]
        if not isinstance(ref,str) or ref not in ids:fail("FK grip follow layer does not exist")
        bend=integer(entry["bend"],"FK grip bend",-1,1)
        if bend not in (-1,1):fail("FK grip bend must be -1 or +1")
        start=integer(entry["start_frame"],"FK grip start",0,frames-1)
        end=integer(entry["end_frame"],"FK grip end",start+1,frames)
        fin=integer(entry["fade_in_frames"],"FK grip fade in",0,end-start)
        fout=integer(entry["fade_out_frames"],"FK grip fade out",0,end-start)
        if fin+fout>=end-start:fail("FK grip fades must leave a fully locked interval")
        if start and fin==0:fail("FK grip needs fade in when starting after frame zero")
        if end<frames and fout==0:fail("FK grip needs fade out before the shot ends")
        limits=entry["joint_limits"]
        if not isinstance(limits,dict) or set(limits)!={"upper","lower","hand"}:
            fail("FK grip joint_limits requires upper, lower and hand ranges")
        bounds=[]
        for key in ("upper","lower","hand"):
            lo,hi=_xy(limits[key],"FK grip joint limits")
            if not -360<=lo<=hi<=360:fail("FK grip joint limits must be ordered degrees in [-360,360]")
            bounds.append((lo,hi))
        hp=_xy(entry["hand_point"],"FK grip hand point")
        jobs.append({"names":names,"parent":ids[upper]["parent"],"a":a,"b":b,"c":c,
                     "ab":ab,"bc":bc,"alpha":alpha,"beta":beta,"ref":ref,
                     "rp":_xy(follow["point"],"FK grip target point"),"hp":hp,
                     "offset":number(entry["orientation_offset"],"FK grip orientation",-360,360),
                     "bend":bend,"start":start,"end":end,"fin":fin,"fout":fout,"limits":bounds})
        controlled.update(names)
    for job in jobs:
        if ancestors[job["ref"]]&controlled or (job["parent"] is not None and ancestors[job["parent"]]&controlled):
            fail("FK grip reference/parent cannot depend on an FK grip-controlled chain")
    # Mount tracks were solved before these FK rotations. Changing a
    # mounted object's driver or parent chain now would invalidate the
    # earlier rigid relation, so require independent primary support.
    for mount in mounts:
        if ancestors[mount["driver"]]&controlled or ancestors[mount["layer"]]&controlled:
            fail("FK grip cannot change the driver or payload chain of an already baked grip mount")
    tracks={}
    for n in controlled:
        keys=[{k:v for k,v in row.items() if k!="rotation"} for row in layers[n].get("keyframes",[])]
        keys=[k for k in keys if k.keys()-{"t","ease"}]
        if len(keys)+frames+1>10000:fail("FK grip exceeds keyframe budget")
        tracks[n]=keys

    for i in range(frames+1):
        t=i/fps;locals_={n:node["track"].evaluate(t) for n,node in ids.items()}
        for chain in ik:chain.apply(locals_)
        cache={}
        def world(n):
            if n is None:return IDENTITY
            if n not in cache:
                node=ids[n];cache[n]=multiply(world(node["parent"]),matrix(locals_[n],node["pivot"]))
            return cache[n]
        for j in jobs:
            upper,lower,hand=j["names"]
            weight=0.
            if j["start"]<=i<=j["end"]:
                weight=1.
                if j["fin"]:weight=min(weight,(i-j["start"])/j["fin"])
                if j["fout"]:weight=min(weight,(j["end"]-i)/j["fout"])
                weight=ease("smooth",weight)
            if not weight:continue
            ref=world(j["ref"]);parent=world(j["parent"])
            target=point(ref,*j["rp"])
            local_target=point(inv_affine(parent),*target)
            original=[locals_[n]["rotation"] for n in j["names"]]
            orient=_nearest(_angle(ref)-_angle(parent)+j["offset"],sum(original))
            offset=_rotate((j["hp"][0]-j["c"][0],j["hp"][1]-j["c"][1]),orient)
            wrist=(local_target[0]-offset[0],local_target[1]-offset[1])
            dist=math.dist(j["a"],wrist)
            if not abs(j["ab"]-j["bc"])-1e-6<=dist<=j["ab"]+j["bc"]+1e-6:
                fail(f"{hand}: unreachable FK grip at frame {i}; revise prop/body or fade")
            theta,delta=ik_angles(j["a"],wrist,j["ab"],j["bc"],j["bend"])
            u=_nearest(theta-j["alpha"],original[0])
            l=_nearest(delta-(j["beta"]-j["alpha"]),original[1])
            h=_nearest(orient-u-l,original[2])
            for n,value,old,(lo,hi) in zip(j["names"],(u,l,h),original,j["limits"]):
                value=old+(value-old)*weight
                if not lo-1e-6<=value<=hi+1e-6:
                    fail(f"{n}: FK grip joint angle outside [{lo:g},{hi:g}] at frame {i}: {value:.4g}")
                locals_[n]["rotation"]=value
            cache.clear()
            if weight==1.:
                actual=world(hand)
                if math.dist(point(actual,*j["hp"]),target)>1e-3:
                    fail(f"{hand}: solved FK grip misses target at frame {i}")
                error=math.remainder(_angle(actual)-_angle(ref)-j["offset"],360)
                if abs(error)>1e-5:fail(f"{hand}: solved FK grip orientation mismatch at frame {i}")
        for n in controlled:tracks[n].append({"t":t,"rotation":locals_[n]["rotation"],"ease":"linear"})
    for n,keys in tracks.items():
        keys.sort(key=lambda k:k["t"])
        Track(layers[n].get("transform"),keys,duration)
        layers[n]["keyframes"]=keys
