"""Artist-directed composition paths baked into ordinary scene camera keys."""
from __future__ import annotations

import math

from .core import EASINGS, Track, ease, fail, integer, number


def _point(value,name,width,height):
    if not isinstance(value,list) or len(value)!=2:
        fail(f"{name} needs [x,y]")
    return (number(value[0],name,0,width),number(value[1],name,0,height))


def _pan(focus,screen,scale,roll,w,h):
    """Solve screen-space camera translation for a scene-space focus."""
    x,y=focus[0]-w/2,focus[1]-h/2
    rad=math.radians(roll)
    c,s=math.cos(rad)*scale,math.sin(rad)*scale
    return (screen[0]-w/2-c*x+s*y,screen[1]-h/2-s*x-c*y)


def _covered(pan,scale,roll,w,h):
    # All four viewport corners must be contained by the transformed
    # source canvas, not just the chosen focus point. This is geometric
    # coverage, not a promise that underlying artwork is opaque.
    c,s=math.cos(math.radians(roll))/scale,math.sin(math.radians(roll))/scale
    for x in (0,w):
        for y in (0,h):
            dx,dy=x-w/2-pan[0],y-h/2-pan[1]
            px=w/2+c*dx+s*dy
            py=h/2-s*dx+c*dy
            if not -1e-6<=px<=w+1e-6 or not -1e-6<=py<=h+1e-6:return False
    return True


def bake_framing(scene,spec,fps,frames):
    """Resolve a bounded, artist-authored composition path on the frame grid."""
    if not isinstance(spec,dict) or set(spec)-{"knots","keep_canvas_covered"} or "knots" not in spec:
        fail("camera framing requires knots and optional keep_canvas_covered")
    if not isinstance(scene.get("camera",{}),dict) or scene.get("camera",{}).keys()-{"transform","keyframes"}:
        fail("camera framing requires a standard scene camera")
    previous=scene.get("camera",{})
    if previous.get("keyframes") or previous.get("transform"):
        fail("camera framing would replace an authored camera; use a separate shot")
    fps=integer(fps,"camera framing fps",1,60)
    frames=integer(frames,"camera framing frame count",1,9999)
    w=integer(scene["canvas"]["width"],"canvas width",16,3840)
    h=integer(scene["canvas"]["height"],"canvas height",16,3840)
    guard=spec.get("keep_canvas_covered",True)
    if not isinstance(guard,bool): fail("keep_canvas_covered must be boolean")
    knots=spec["knots"]
    if not isinstance(knots,list) or not 2<=len(knots)<=256:
        fail("camera framing requires 2-256 framing knots")
    rows=[]
    for row in knots:
        if (not isinstance(row,dict) or set(row)-{"frame","focus","screen","scale","rotation","ease"}
                or not {"frame","focus","screen","scale"}<=row.keys()):
            fail("camera framing knot needs frame, focus, screen, scale, optional rotation/ease")
        i=integer(row["frame"],"camera framing knot frame",0,frames)
        focus=_point(row["focus"],"camera focus",w,h)
        screen=_point(row["screen"],"camera screen placement",w,h)
        zoom=number(row["scale"],"camera zoom",.25,4)
        roll=number(row.get("rotation",0),"camera roll",-45,45)
        mode=row.get("ease","smooth")
        if not isinstance(mode,str) or mode not in EASINGS-{"hold"}:
            fail("camera framing requires continuous easing, not hold")
        if rows and i<=rows[-1][0]:fail("camera framing knots must increase strictly")
        rows.append((i,focus,screen,zoom,roll,mode))
    if rows[0][0]!=0 or rows[-1][0]!=frames:
        fail("camera framing must cover frame 0 through shot end")
    keys=[]
    def append(i,focus,screen,zoom,roll):
        pan=_pan(focus,screen,zoom,roll,w,h)
        if guard and not _covered(pan,zoom,roll,w,h):
            fail(f"camera framing exposes source canvas at frame {i}; reduce pan/roll or increase zoom")
        keys.append({"t":i/fps,"x":pan[0],"y":pan[1],"scale":zoom,"rotation":roll,"ease":"linear"})
    for a,b in zip(rows,rows[1:]):
        i,focus,screen,zoom,roll,_=a
        j,newfocus,newscreen,newzoom,newroll,mode=b
        for f in range(i,j):
            q=ease(mode,(f-i)/(j-i))
            mix=lambda u,v:u+(v-u)*q
            append(f,tuple(mix(u,v) for u,v in zip(focus,newfocus)),
                   tuple(mix(u,v) for u,v in zip(screen,newscreen)),
                   mix(zoom,newzoom),mix(roll,newroll))
    i,focus,screen,zoom,roll,_=rows[-1]
    append(i,focus,screen,zoom,roll)
    Track(None,keys,frames/fps)
    scene["camera"]={"keyframes":keys}
