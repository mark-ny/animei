"""Bake artist-registered rigid prop mounts onto ordinary scene tracks."""
from __future__ import annotations

import math

from .core import IDENTITY, Track, fail, integer, matrix, multiply, number
from .rig import IK, inv_affine, point

CHANNELS=("x","y","rotation","scale")


def _xy(value,label):
    if not isinstance(value,(list,tuple)) or len(value)!=2:fail(f"{label} needs [x,y]")
    return tuple(number(v,label,-100000,100000) for v in value)


def _local_values(affine,pivot,previous):
    a,b,c,d,e,f=affine
    scale=math.hypot(a,b)
    if scale<1e-10 or abs(c+b)>1e-6*max(1,scale) or abs(d-a)>1e-6*max(1,scale):
        fail("grip mount needs a positive uniform-scale rigid similarity")
    angle=math.degrees(math.atan2(b,a))
    # Preserve continuous local rotation when a wrist crosses ±180 degrees.
    angle+=360*round((previous-angle)/360)
    px,py=pivot
    return {"x":e+a*px+c*py,"y":f+b*px+d*py,"rotation":angle,"scale":scale}


def bake_mounts(scene,mounts,fps,frames):
    """Capture exact driver-relative transform; bake payload grip and hold."""
    if not isinstance(mounts,list) or len(mounts)>16:
        fail("grip_mounts expects up to 16 entries")
    if not mounts:return
    if frames+1>10000 or len(mounts)*(frames+1)>100000:
        fail("grip mount sample budget exceeded; split the shot")
    duration=frames/fps
    layers={l["id"]:l for l in scene["layers"]}
    ids={name:{"id":name,"parent":l.get("parent"),"pivot":_xy(l.get("pivot",[0,0]),"pivot"),
               "track":Track(l.get("transform"),l.get("keyframes"),duration)} for name,l in layers.items()}

    ancestors={}
    for name in ids:
        chain=set();parent=name
        while parent is not None:
            if parent in chain or parent not in ids:fail("grip mount rig parent cycle or missing parent")
            chain.add(parent);parent=ids[parent]["parent"]
        ancestors[name]=chain
    ik=[IK(spec,ids) for spec in scene.get("ik",[])]
    ik_nodes={name for chain in ik for name in (chain.upper,chain.lower,chain.target)}
    parsed={}
    for job in mounts:
        if not isinstance(job,dict) or set(job)!={"layer","driver","start_frame","end_frame","driver_point","payload_point","tolerance"}:
            fail("grip mount requires layer, driver, start/end frame, driver/payload point and tolerance")
        name,driver=job["layer"],job["driver"]
        if not isinstance(name,str) or not isinstance(driver,str) or name not in ids or driver not in ids or name in parsed:
            fail("grip mount needs unique existing payload and driver layers")
        if name in ancestors[driver] or any(name in ancestors[n] for n in ik_nodes):
            fail("grip mount payload cannot control its driver or an IK chain")
        if "mesh" in layers[name] and "weights" in layers[name]["mesh"]:
            fail("grip mount requires a rigid payload control, not a skinned mesh")
        start=integer(job["start_frame"],"mount start frame",0,frames-1)
        end=integer(job["end_frame"],"mount end frame",start+1,frames)
        if any(key["t"]>start/fps+1e-8 and any(c in key for c in CHANNELS)
               for key in layers[name].get("keyframes",[])):
            fail(f"{name}: mount would replace authored transform keys after acquisition")
        parsed[name]={"driver":driver,"start":start,"end":end,
                      "driver_point":_xy(job["driver_point"],"driver grip point"),
                      "payload_point":_xy(job["payload_point"],"payload grip point"),
                      "tolerance":number(job["tolerance"],"mount tolerance",0,10)}
    payloads=set(parsed)
    for name,job in parsed.items():
        if (ancestors[name]-{name})&payloads or ancestors[job["driver"]]&payloads:
            fail("nested or dependent grip mounts are unsupported; use independent payloads")

    tracks={}
    previous={}
    for name in parsed:
        unrelated=[{k:v for k,v in key.items() if k not in CHANNELS}
                   for key in layers[name].get("keyframes",[])]
        unrelated=[key for key in unrelated if key.keys()-{"t","ease"}]
        if len(unrelated)+frames+1>10000:fail("grip mount exceeds keyframe budget")
        tracks[name]=unrelated
        previous[name]=ids[name]["track"].base["rotation"]

    for i in range(frames+1):
        t=i/fps
        locals_={name:node["track"].evaluate(t) for name,node in ids.items()}
        for chain in ik:chain.apply(locals_)
        cache={}
        def world(name):
            if name is None:return IDENTITY
            if name not in cache:
                node=ids[name]
                cache[name]=multiply(world(node["parent"]),matrix(locals_[name],node["pivot"]))
            return cache[name]
        for name,job in parsed.items():
            values={c:locals_[name][c] for c in CHANNELS}
            if i>=job["start"]:
                driver=world(job["driver"])
                if i==job["start"]:
                    payload=world(name)
                    gap=math.dist(point(driver,*job["driver_point"]),point(payload,*job["payload_point"]))
                    if gap>job["tolerance"]+1e-7:
                        fail(f"{name}: grip points do not meet at acquisition (frame {i}, gap {gap:.4g}px)")
                    job["relative"]=multiply(inv_affine(driver),payload)
                if i<=job["end"]:
                    desired=multiply(driver,job["relative"])
                    gap=math.dist(point(driver,*job["driver_point"]),point(desired,*job["payload_point"]))
                    if gap>job["tolerance"]+1e-7:
                        fail(f"{name}: mounted grip gap exceeds tolerance at frame {i}")
                    if i==job["end"]:job["held"]=desired
                else:
                    # Release into a world-space hold, even if the payload's
                    # original parent continues moving independently.
                    desired=job["held"]
                parent=world(ids[name]["parent"])
                values=_local_values(multiply(inv_affine(parent),desired),ids[name]["pivot"],previous[name])
                # Validate actual reconstructed matrix, not just requested
                # attachment. Parent transforms and pivots remain intact.
                actual=multiply(parent,matrix({**locals_[name],**values},ids[name]["pivot"]))
                if max(abs(a-b) for a,b in zip(actual,desired))>1e-5:
                    fail(f"{name}: grip mount cannot reconstruct frame {i}")
            previous[name]=values["rotation"]
            tracks[name].append({"t":t,"ease":"linear",**values})

    for name,keys in tracks.items():
        keys.sort(key=lambda k:k["t"])
        Track(layers[name].get("transform"),keys,duration)
        layers[name]["keyframes"]=keys
