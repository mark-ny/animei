"""Bake artist-directed C1 cubic curves to ordinary frame-sampled controls."""
from __future__ import annotations

import math

from .core import Track, fail, integer, number
from .dialogue import dialogue_grid, anchor_frame


def _polynomial(p,q,v,w,seconds):
    return (2*p-2*q+seconds*(v+w), -3*p+3*q-seconds*(2*v+w), seconds*v,p)


def _value(poly,u):
    a,b,c,d=poly
    return ((a*u+b)*u+c)*u+d


def _derivative(poly,u,seconds):
    a,b,c,_=poly
    return ((3*a*u+2*b)*u+c)/seconds


def _stationary(poly):
    a,b,c,_=poly
    A,B,C=3*a,2*b,c
    if abs(A)<1e-12:
        if abs(B)>=1e-12:
            yield -C/B
        return
    disc=B*B-4*A*C
    if disc>=0:
        root=math.sqrt(disc)
        # Numerically stable quadratic roots for cancellation-prone curves.
        q=-.5*(B+math.copysign(root,B))
        if q:
            yield q/A
            yield C/q
        else:
            yield -B/(2*A)


def sample_curve(knots,fps,frames,limits,max_speed):
    """Validate full continuous spans, then evaluate exact authored frame keys."""
    fps=integer(fps,"inbetween fps",1,60)
    frames=integer(frames,"inbetween frames",1,9999)
    if not isinstance(limits,list) or len(limits)!=2:
        fail("inbetween limits requires [min,max]")
    lo,hi=[number(v,"inbetween limit",-100000,100000) for v in limits]
    if lo>hi: fail("inbetween limits must increase")
    speed=number(max_speed,"inbetween max_speed",.000001,1000000)
    if not isinstance(knots,list) or not 2<=len(knots)<=1000:
        fail("inbetween requires 2-1000 knots")
    rows=[]
    for knot in knots:
        if not isinstance(knot,dict) or set(knot)-{"frame","value","velocity"} or not {"frame","value"}<=knot.keys():
            fail("inbetween knot needs frame, value and optional velocity")
        i=integer(knot["frame"],"inbetween knot frame",0,frames)
        value=number(knot["value"],"inbetween knot value",lo,hi)
        velocity=number(knot.get("velocity",0),"inbetween knot velocity",-speed,speed)
        if rows and i<=rows[-1][0]:
            fail("inbetween knot frames must strictly increase")
        rows.append((i,value,velocity))
    if rows[0][0]!=0 or rows[-1][0]!=frames:
        fail("inbetween knots must span frame 0 through the shot end")
    if rows[0][2]!=0 or rows[-1][2]!=0:
        fail("inbetween start/end velocities must be zero for held boundaries")
    values=[]
    for (i,p,v),(j,q,w) in zip(rows,rows[1:]):
        seconds=(j-i)/fps
        poly=_polynomial(p,q,v,w,seconds)
        extrema=[0.,1.,*(u for u in _stationary(poly) if 0<u<1)]
        if any(not lo-1e-7<=_value(poly,u)<=hi+1e-7 for u in extrema):
            fail(f"inbetween continuous value limit exceeded in frames {i}-{j}; revise tangent or pose")
        a,b,_,_=poly
        peak=[0.,1.]
        if abs(a)>1e-12:
            u=-b/(3*a)
            if 0<u<1: peak.append(u)
        if max(abs(_derivative(poly,u,seconds)) for u in peak)>speed+1e-7:
            fail(f"inbetween continuous speed limit exceeded in frames {i}-{j}; allow more time or revise tangents")
        values.extend(_value(poly,(f-i)/(j-i)) for f in range(i,j))
    values.append(rows[-1][1])
    return values


def resolve_knots(knots, fps, frames, grid):
    """Resolve sample-anchored knots without altering artist values/tangents."""
    if not isinstance(knots,list) or not 2<=len(knots)<=1000:
        fail("inbetween requires 2-1000 knots")
    out=[]
    for knot in knots:
        if not isinstance(knot,dict):
            fail("inbetween knot needs an object")
        if "anchor" not in knot:
            out.append(knot)
            continue
        if grid is None or "frame" in knot:
            fail("inbetween dialogue anchor requires dialogue metadata and no absolute frame")
        item={k:v for k,v in knot.items() if k!="anchor"}
        item["frame"]=anchor_frame(knot["anchor"],grid,fps,frames)
        out.append(item)
    return out


def bake_curves(layers,entries,fps,frames,check_control,blocked_targets,dialogue=None):
    if not isinstance(entries,list) or len(entries)>128:
        fail("inbetweens expects up to 128 channel curves")
    grid=dialogue_grid(dialogue,fps,frames) if dialogue is not None else None
    curves={}
    for entry in entries:
        if not isinstance(entry,dict) or set(entry)!={"layer","channel","limits","max_speed","knots"}:
            fail("inbetween requires layer, channel, limits, max_speed and knots")
        name,channel=entry["layer"],entry["channel"]
        if not isinstance(name,str) or name not in layers or not isinstance(channel,str):
            fail("inbetween needs an existing layer and transform channel")
        check_control(name,channel)
        if name in blocked_targets and channel in ("x","y"):
            fail(f"{name}: contact/gait would replace inbetween target coordinates")
        if channel in curves.setdefault(name,{}) or any(channel in k for k in layers[name].get("keyframes",[])):
            fail(f"{name}.{channel}: inbetween would replace an authored or compiled channel")
        limits=entry["limits"]
        samples=sample_curve(resolve_knots(entry["knots"],fps,frames,grid),fps,frames,limits,entry["max_speed"])
        # Validate declared bounds using the engine's normal channel contract.
        for limit in limits: Track({channel:limit},duration=frames/fps)
        curves[name][channel]=samples
    for name,channels in curves.items():
        layer=layers[name]
        existing=layer.get("keyframes",[])
        if len(existing)+frames+1>10000:
            fail(f"{name}: inbetween exceeds the 10,000-key budget; split the shot")
        dense=[{"t":i/fps,"ease":"linear",**{c:values[i] for c,values in channels.items()}}
               for i in range(frames+1)]
        keys=sorted([*existing,*dense],key=lambda k:k["t"])
        Track(layer.get("transform"),keys,frames/fps)
        layer["keyframes"]=keys
