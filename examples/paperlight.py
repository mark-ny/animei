"""Paperlight — original Rainlight keeper opens a folded flower letter.

A silent, native HD, three-camera-beat illustration. Bilateral grip
registration, independently inked paper fold and hands, no external media.
"""
from __future__ import annotations
import argparse, hashlib, json, math, random, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
from anime_engine.core import Scene, Track, matrix
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.rig import point
from examples import emberstep as e, rainlight as r
from examples.registration_portrait_demo import curve as C

SIZE=(1080,1920); FPS=24; FRAMES=144; UPPER=135.; LOWER=130.
# Medium, matched-action insert, then face/letter together. Only actual
# paper and arm controls are sampled to the shared cel exposures.
CUT_IN=44; CUT_OUT=91
EXPOSURES=tuple(sorted(set(range(0,30,4))|set(range(30,90,2))|set(range(90,144,4))|{CUT_IN,CUT_OUT,143}))
SAMPLES=(0,12,24,31,38,43,44,51,59,68,77,86,90,91,98,110,126,143)
FACIAL=((0,'down'),(8,'focus'),(20,'half'),(22,'closed'),(24,'half'),
        (26,'focus'),(37,'discover'),(44,'focus'),(76,'discover'),
        (88,'surprise'),(98,'relief'),(107,'smile-half'),(109,'smile-closed'),
        (112,'smile'),(128,'smile-half'),(130,'smile-closed'),(132,'smile'))
# (center x, center y, projected half width, fold depth, roll)
PAPER=((0,313,704,40,27,-7),(12,313,701,40,27,-7),(26,319,671,42,29,-5),
       (40,320,646,44,30,-4),(50,320,650,49,29,-4),(64,322,644,75,17,2),
       (76,324,637,91,4,6),(84,323,641,92,0,3),(90,323,640,91,1,3),
       (104,321,620,85,0,0),(118,311,625,86,0,-3),(143,314,622,86,0,-2))
# Root (neck x/y, scale, body lean); broad shoulders actually move and rotate.
BODY=((0,211,461,.86,-2),(14,212,465,.858,-1),(28,214,472,.865,3),
      (40,219,477,.865,4),(60,222,481,.87,5),(84,220,472,.866,3),
      (96,219,463,.867,-1),(113,214,457,.872,-3),(130,214,461,.864,-2),
      (143,217,458,.87,-1))
HEAD=((0,8),(15,10),(28,13),(40,16),(58,19),(76,12),
      (87,8),(96,-2),(112,-7),(121,-3),(134,-5),(143,-3))

def sha(data):return hashlib.sha256(data).hexdigest()
def write(p,obj):p.write_text(json.dumps(obj,indent=2)+'\n')
def key(f,**v):return {'t':f/FPS,'ease':'smooth',**v}
def hold(f,**v):return {'t':f/FPS,'ease':'hold',**v}
def n(p):return [p[0]*2,p[1]*2]
def track(rows,f,names):
    return Track(dict(zip(names,rows[0][1:])),[key(row[0],**dict(zip(names,row[1:]))) for row in rows],FRAMES/FPS,defaults=dict(zip(names,rows[0][1:]))).evaluate(f/FPS)
def current(f):return max(i for i in EXPOSURES if i<=f)
def paper_points(p):
    c=(p['x'],p['y']);w=p['width'];d=p['depth'];ang=p['roll']
    # Fold line rises towards the camera; projected four-corner sheets
    # broaden as opening angle changes. Both grip pins lie inside paper.
    t=lambda q:e.xf(c,ang,q)
    left=t((-w,0));right=t((w,0))
    corners=[t(q) for q in [(-w-5,-65),(0,-65-d),(w+5,-65),(w+5,65),(0,65-d),(-w-5,65)]]
    return left,right,corners
def pose(frame):
    f=current(frame)
    b=track(BODY,f,('x','y','scale','rotation'));p=track(PAPER,f,('x','y','width','depth','roll'))
    root=(b['x'],b['y']);s=b['scale'];rot=b['rotation']
    def t(q):
        return e.xf(root,rot,((q[0]-r.NECK[0])*s,(q[1]-r.NECK[1])*s))
    sh1=t((106,548));sh2=t((294,535))
    left,right,corners=paper_points(p)
    # Wrists lie just outside the held edges; curves return to exact
    # thumb/index pinch landmarks in the same independent paper coordinates.
    w1=e.xf(left,p['roll'],(-34,12));w2=e.xf(right,p['roll'],(34,13))
    k1=e.ik(sh1,w1,UPPER,LOWER,1);k2=e.ik(sh2,w2,UPPER,LOWER,1)
    return dict(f=f,body=b,paper=p,head=track(HEAD,f,('rotation',))['rotation'],
                left=(sh1,k1,w1),right=(sh2,k2,w2),pin_l=left,pin_r=right,corners=corners)

def stage(a):
    """Window onto a misty lake. Warm room rim light, distant terrain and
    near foreground table are separate art rather than generic backdrop."""
    im=a.canvas()
    a.pg(im,[(0,0),(540,0),(540,960),(0,960)],('#29394f','#b29b86'),edge=None)
    # Cool morning, lake reflected route and layered silhouettes.
    a.oval(im,(340,90,443,193),'#f8d5a7')
    for y,pts,col in [(440,[(0,260),(62,199),(118,228),(189,148),(244,240),(311,182),(381,263),(449,217),(540,249)],'#788d95'),
        (525,[(0,356),(74,285),(147,322),(216,276),(300,351),(375,294),(443,334),(540,275)],'#4b6978')]:
        ridge=[]
        rng=random.Random(y)
        for x,q in zip(pts,pts[1:]):
            for j in range(10):
                t=j/10;v=e.mix(x,q,t);ridge.append((v[0],v[1]+rng.uniform(-5,5)*math.sin(t*math.pi)))
        ridge.append(pts[-1]);a.pg(im,ridge+[(540,y),(0,y)],(col,'#657a82'),edge=None)
    a.pg(im,[(0,404),(540,404),(540,680),(0,680)],('#9aa8a9','#557784'),edge=None)
    rng=random.Random(552)
    for i in range(90):
        y=rng.uniform(412,666);x=rng.uniform(-10,540);w=rng.uniform(9,110)*(y-365)/275
        co='#d8c2a3' if 310<x<450 else '#718e94'
        a.taper(im,C((x,y),(x+w*.2,y-1,x+w*.7,y+1,x+w,y)),co,.55+(y-412)*.003,.15)
    # Branch just outside the window, drawn as curved taper with sparse plum blossoms.
    a.taper(im,C((540,320),(505,243,490,215,417,181),(390,164,355,129,344,96)),'#4b5260',5,1)
    for start,end in [((488,231),(450,143)),((432,190),(389,173)),((383,148),(365,110)),((509,267),(530,177))]:
        a.taper(im,C(start,(*e.mix(start,end,.25),*e.mix(start,end,.68),*end)),'#515962',2,.35)
        for i in range(4):
            x=end[0]+math.cos(i*math.pi/2)*5;y=end[1]+math.sin(i*math.pi/2)*5
            a.oval(im,(x-4,y-4,x+4,y+4),'#e4aaa2')
        a.oval(im,(end[0]-2,end[1]-2,end[0]+2,end[1]+2),'#edc999')
    # Deep wood reveal plus angled cross members; slight worn grain.
    a.pg(im,[(0,0),(61,0),(61,658),(0,699)],('#876e67','#393b48'),edge='#35404c',w=1.7,axis='x')
    a.pg(im,[(478,0),(540,0),(540,665),(478,640)],('#625c62','#353d4a'),edge='#3d4350',w=1.6,axis='x')
    a.pg(im,[(0,0),(540,0),(540,66),(0,82)],('#8f796a','#4e5156'),edge='#44444e',w=2)
    a.pg(im,[(0,632),(540,614),(540,664),(0,690)],('#ab8a72','#715a57'),edge='#4c454e',w=1.5)
    a.line(im,[(59,88),(59,630)],'#d1a488',1.7);a.line(im,[(0,650),(540,632)],'#dcaf87',1.4)
    # Lower dark room and long warm diagonal light. Real depth; no interface.
    a.pg(im,[(0,689),(540,664),(540,960),(0,960)],('#625d5f','#273949'),edge=None)
    a.pg(im,[(404,683),(540,670),(540,855),(261,960),(114,960)],('#927461','#5b5158'),edge=None)
    for y in (728,805,896):
        a.line(im,[(0,y),(540,y-17)],'#4a4e56',1.2)
        a.taper(im,[(0,y+2),(540,y-15)],'#9b8171',.9,.2)
    return a.done(im)

def foreground(a):
    im=a.canvas()
    a.pg(im,[(0,877),(540,899),(540,960),(0,960)],('#82634e','#3d4149'),edge='#333c46',w=2)
    a.taper(im,[(0,883),(540,905)],'#e1b288',1.8,.9)
    # Cropped teacup left anchors the room without confusing the letter action.
    a.oval(im,(-25,865,104,911),'#374650')
    a.oval(im,(-19,859,96,899),'#ae8d77','#403f46',1.2)
    p=C((1,800),(17,811,58,812,79,800),(84,826,78,860,65,872),
        (42,881,14,876,7,865),(1,842,-2,813,1,800))
    a.pg(im,p,('#a69e8e','#51707a'),edge='#334d59',w=1.4)
    a.oval(im,(0,789,80,816),'#7c8b87','#dfc39a',1.3)
    a.oval(im,(6,795,75,812),'#8a644c','#465556',.7)
    a.taper(im,C((16,818),(17,839,21,854,31,861)),'#e2ca9a',2,.5)
    return a.done(im)

def sleeve(p,side,ss):
    sh,k,w=p[side];far=side=='right'
    widths=(38,26,15) if far else (43,30,16)
    h0,h1,k0,k1,b0,b1,v1,v2,p1,p2,mid=e.bone_outline((sh,k,w),widths)
    da=e.Art(e.bbox((sh,k,w),57),ss);im=da.canvas()
    # Tailored sleeve head: a rounded shoulder crown and an organic outer
    # bend. The inside compression fold is shorter, not a rigid tube joint.
    def side(start,center,end,d1,d2,perp,sig,rad):
        before=e.a(center,d1,-rad);after=e.a(center,d2,rad)
        return C(start,(*e.a(e.mix(start,before,.23),perp,sig*4),
                        *e.a(e.mix(start,before,.66),perp,sig*5),*before),
                 (*e.a(before,d1,rad*.8),*e.a(after,d2,-rad*.75),*after),
                 (*e.a(e.mix(after,end,.28),perp,sig*3),*e.mix(after,end,.74),*end))
    left=side(h0,k0,b0,v1,v2,p2,1,33)
    cap=C(b0,(*e.a(b0,v2,4),*e.a(b1,v2,4),*b1))
    right=side(b1,k1,h1,(-v2[0],-v2[1]),(-v1[0],-v1[1]),p1,-1,29)
    shoulder=C(h1,(*e.a(e.a(sh,v1,-26),p1,-widths[0]*.75),
                   *e.a(e.a(sh,v1,-26),p1,widths[0]*.75),*h0))
    q=left+cap[1:]+right[1:]+shoulder[1:]
    da.pg(im,q,('#526a74','#304958') if far else ('#6f8989','#3f5967'),edge=None,axis='x')
    # The crown is an unoutlined sewn overlap; outer arms retain tapered
    # ink but no hard shoulder-cap ring across the torso.
    da.taper(im,left,'#293e4d',1.25,.85)
    da.taper(im,right[:max(1,len(right)*3//4)],'#2e4553',1.2,.15)
    da.taper(im,cap,'#283d4b',1.15,.9)
    # Sculpt the contour with a broad tapered light plane and separate
    # compression folds. Avoid uniformly wide light strips along the arm.
    hi0=e.a(sh,p1,-8);hi1=e.a(sh,p1,-29 if not far else -23)
    ek0=e.a(k,mid,-3);ek1=e.a(k,mid,-18)
    hw0=e.a(w,p2,-3);hw1=e.a(w,p2,-9)
    shape=side(hi0,ek0,hw0,v1,v2,p2,1,29)+side(hw1,ek1,hi1,(-v2[0],-v2[1]),(-v1[0],-v1[1]),p1,-1,24)
    shape+=C(hi1,(*e.a(hi1,v1,-16),*e.a(hi0,v1,-15),*hi0))[1:]
    da.pg(im,shape,('#78908e','#506b73') if not far else ('#607782','#435d68'),edge=None)
    # Softly tapered shoulder, inner elbow and directional drape.
    da.taper(im,C(e.a(sh,p1,-24),(*e.a(e.a(sh,v1,27),p1,-24),
                 *e.a(e.mix(sh,k,.62),p1,-20),*e.a(k,mid,-12))),
             '#94a59d' if not far else '#768c92',1.7,.18)
    for offset in (-13,-2,10):
        q0=e.a(k,v2,offset);q1=e.a(e.a(q0,mid,13),v2,7);q2=e.a(e.a(q0,mid,-15),v2,-5)
        da.taper(im,C(q1,(*e.a(q0,v2,3),*e.a(q0,v2,-4),*q2)),'#293e50',1.45,.15)
    da.taper(im,C(e.a(k,mid,-14),(*e.a(e.mix(k,w,.25),p2,-12),
                 *e.a(e.mix(k,w,.62),p2,-10),*e.a(w,p2,-8))),
             '#a9b0a0' if not far else '#7a8d94',1.25,.2)
    front=e.a(w,v2,4);back=e.a(w,v2,-20)
    da.pg(im,[e.a(back,p2,17),e.a(front,p2,16),e.a(front,p2,-16),e.a(back,p2,-17)],('#c3a886','#7a6665'),edge='#4f424a',w=1.1,axis='x')
    da.line(im,[e.a(front,p2,12),e.a(front,p2,-12)],'#e7c79a',1.2)
    da.taper(im,[e.a(back,p2,12),e.a(back,p2,-12)],'#e8cba0',1.4,.55)
    # Subtle stitching follows cuff along forearm.
    for z in (-9,-3,3,9):
        v=e.a(e.a(back,v2,7),p2,z);q=e.a(v,v2,5)
        da.line(im,[v,q],'#a17d6f',.65)
    return da,im

def hand(p,side,ss,thumb_only=False):
    # Local positive x from wrist toward paper. The right hand mirrors
    # one pose but receives darker independent skin shading and crease layout.
    pin=p['pin_l' if side=='left' else 'pin_r'];w=p[side][-1];rot=p['paper']['roll']
    far=side=='right';sign=-1 if far else 1
    # Coordinates anchored to held point (0,0). Wrist exactly (-34,12/13)
    # and pad at (-2,0) remain in their respective layers throughout.
    t=lambda q:e.xf(pin,rot,(sign*q[0],q[1]))
    T=lambda q:[t(v) for v in q]
    da=e.Art(e.bbox(T([(-48,-28),(29,-28),(29,36),(-48,36)]),8),ss);im=da.canvas()
    color=('#b9896f','#8b5e55') if far else ('#d9ac88','#ad745f')
    edge='#6f4d4f'
    if not thumb_only:
        # Wrist, broad thenar/palm, articulated fingers wrap behind paper.
        palm=C((-42,2),(-35,-1,-29,-4,-25,-7),(-17,-13,-10,-9,-6,-5),
               (2,-7,6,-8,11,-7),(16,-6,19,-1,17,3),
               (18,8,16,13,13,14),(15,18,12,22,7,22),
               (8,27,3,31,-2,28),(-10,28,-17,23,-25,21),
               (-32,20,-39,19,-42,18),(-45,14,-45,6,-42,2))
        da.pg(im,T(palm),color,edge=edge,w=1.1,axis='x')
        da.pg(im,T(C((-34,1),(-26,-2,-17,-6,-10,-4),(-6,-1,-7,9,-13,14),
                    (-19,20,-29,17,-34,15))),('#e3bc96','#b6816c') if not far else ('#ce9d7d','#a16c59'),edge=None)
        for q in [C((0,4),(6,1,11,2,15,4)),C((1,10),(5,8,10,10,14,12)),
                  C((-3,17),(4,15,8,17,11,20)),C((-4,24),(0,23,3,25,3,27))]:
            da.taper(im,T(q),'#926052',.8,.22)
        da.taper(im,T(C((-25,17),(-18,18,-11,15,-9,12))),'#93655a',.85,.25)
    else:
        # Thumb overlies the letter edge, pinched opposing fingertips behind.
        # Bend varies slightly as the folded panels become flat.
        flex=max(0,min(1,(p['paper']['width']-40)/52))
        q=C((-30,5),(-22,-7,-11,-13,-4,-12),
            (3,-12,6,-7,6,-1+2*flex),(5,3,1,6,-4,6),
            (-10,7,-13,1,-18,0),(-22,1,-26,5,-30,5))
        da.pg(im,T(q),('#e7bc95','#b67764') if not far else ('#d2a17e','#9a6556'),edge=edge,w=.9,axis='x')
        da.pg(im,T(C((-3,-10),(1,-10,4,-8,4,-5),(3,-2,0,0,-3,-1),
                    (-5,-3,-5,-8,-3,-10))),('#f2c9ac','#ce9c86'),edge='#956c62',w=.55)
        da.taper(im,T(C((-18,-1),(-14,-5,-10,-7,-7,-7))),'#b67f67',.8,.2)
        da.taper(im,T(C((-22,1),(-17,-1,-9,1,-7,3))),'#dba581',.75,.2)
    return da,im

def letter(p,ss):
    c=(p['paper']['x'],p['paper']['y']);rot=p['paper']['roll'];w=p['paper']['width'];d=p['paper']['depth']
    q=p['corners'];a,b,c1,d1,e1,f1=q
    da=e.Art(e.bbox(q,14),ss);im=da.canvas()
    t=lambda q:e.xf(c,rot,q)
    T=lambda q:[t(v) for v in q]
    # Distinct inside panels with physically legible center hinge; the
    # lower half is fixed-size in height while projected width changes.
    da.pg(im,[a,b,e1,f1],('#c5b499','#e9d7b4'),edge='#88735f',w=1.1,axis='x')
    da.pg(im,[b,c1,d1,e1],('#fff0cf','#cfba9e'),edge='#88735f',w=1.1,axis='x')
    da.line(im,[b,e1],'#8c796a',.8)
    da.taper(im,T([(-w,-61),(0,-62-d),(w,-61)]),'#fff4d9',1.2,.6)
    # Alternating light and darker paper borders, not machine-perfect white.
    for sig in (-1,1):
        for y in (-53,48):
            da.taper(im,T([(sig*(w-7),y),(sig*10,y-d*(1-10/max(w,1)))]),'#c9ab86',.65,.2)
    # The flower is printed in the projected crease coordinates throughout
    # the fold. It is first foreshortened in the narrow center, not a pop-in.
    # Map each side into projected width with center ridge registration.
    def F(x,y):
        return t((x*w/92,y-d*(1-abs(x)/92)))
    def Q(path):return [F(x,y) for x,y in path]
    stem=C((-36,46),(-12,22,3,6,26,-26))
    da.taper(im,Q(stem),'#70695b',1.7,.35)
    for st,en in [((-15,25),(-38,2)),((7,5),(36,8)),((22,-18),(49,-38))]:
        side=e.normal(e.u(st,en));m=e.mix(st,en,.52)
        da.pg(im,Q(C(st,(*e.a(m,side,8),*e.a(m,side,10),*en),
                          (*e.a(m,side,-10),*e.a(m,side,-7),*st))),
              ('#94886a','#625f59'),edge='#7a705f',w=.55)
        da.taper(im,Q([st,m,en]),'#d1bd8d',.6,.15)
    for x,y,rad in [(26,-27,13),(-37,-2,11),(48,-38,7)]:
        for i in range(5):
            v=(math.cos(i*2*math.pi/5+.3),math.sin(i*2*math.pi/5+.3));side=e.normal(v)
            ce=(x,y);tip=e.a(ce,v,rad)
            q2=C(ce,(*e.a(e.a(ce,v,rad*.48),side,rad*.49),*e.a(tip,side,rad*.51),*tip),
                   (*e.a(tip,side,-rad*.45),*e.a(e.a(ce,v,rad*.45),side,-rad*.46),*ce))
            da.pg(im,Q(q2),('#c8a19a','#9e6a73'),edge='#926b6b',w=.45)
        cx,cy=F(x,y);da.oval(im,(cx-2.6,cy-2.6,cx+2.6,cy+2.6),'#d7b775','#9b7e65',.6)
        for z in (-1,1):da.line(im,[F(x,y),F(x+z*4,y-5)],'#d8ba86',.55)
    return da,im

def body_assets(out,ss):
    ra=r.Art(ss)
    # Original established wardrobe and face identity remain editable.
    for name,im in [('coat',r.coat(ra)),('collar',r.collar(ra)),('scarf',r.scarf(ra,(93,679)))]:
        bb=im.getbbox();im.crop(bb).save(out/(name+'.png'))
        yield name,bb
def head_assets(out,ss):
    ra=r.Art(ss);base=r.face_base(ra);back=r.back_hair(ra);front=r.fringe(ra)
    for name,im,region in [('hair-back',back,'hair-back'),('face-base',base,'head'),
                          ('fringe',front,'fringe'),('earring',r.earring(ra),'earring'),
                          ('face-warm',r.clipped_warm(base),'head')]:
        r.save(out,name,im,r.CROPS[region])
    for expr in sorted({v for _,v in FACIAL}):r.save(out,'face-'+expr,r.expression(ra,expr),r.CROPS['face-ink'])
    neck=r.neck(ra);bb=neck.getbbox();neck.crop(bb).save(out/'neck.png')
    for i,tail in enumerate(((73,381),(61,380),(51,369),(64,390))):
        r.save(out,f'lock-{i}',r.loose_lock(ra,tail),r.CROPS['lock'])
    return bb

def doc(origins,bb,neck):
    L=e.layer
    bodykeys=[];headkeys=[]
    for f in EXPOSURES:
        p=pose(f);b=p['body']
        bodykeys.append(hold(f,x=b['x']*2,y=b['y']*2,scale=b['scale'],rotation=b['rotation']))
        headkeys.append(hold(f,x=b['x']*2,y=b['y']*2,scale=b['scale'],rotation=p['head']))
    o=lambda name:{'x':bb[name][0],'y':bb[name][1]}
    h=lambda name:{'x':r.CROPS[name][0],'y':r.CROPS[name][1]}
    cel=lambda name,z:e.cel_layer(name,z,origins[name])
    # Complete re-inked sleeves avoid separated joint seams. Camera cuts
    # are authored state changes, not a video splice.
    return {'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS,'duration':FRAMES/FPS,'background':'#3a5360'},
       'layers':[L('stage',-20,'stage'),
        L('body-control',-10,pivot=n(r.NECK),keys=bodykeys),
        L('head-control',-9,pivot=n(r.NECK),keys=headkeys),
        L('back-hair',-8,'hair-back','head-control',h('hair-back')),
        L('coat',-5,'coat','body-control',o('coat')),
        L('scarf',-4,'scarf','body-control',o('scarf')),
        L('neck',-3,'neck','head-control',{'x':neck[0],'y':neck[1]}),
        L('collar',-2,'collar','body-control',o('collar')),
        L('face-base',0,'face-base','head-control',h('head')),
        L('face-warm',1,'face-warm','head-control',h('head'),keys=[key(0,opacity=.20),key(90,opacity=.36),key(143,opacity=.48)]),
        L('face-ink',2,parent='head-control',transform=h('face-ink'),cels=[(f,'face-'+v) for f,v in FACIAL]),
        L('fringe',3,'fringe','head-control',h('fringe')),
        L('lock',4,parent='head-control',transform=h('lock'),cels=[(0,'lock-0'),(24,'lock-1'),(44,'lock-2'),(64,'lock-1'),(84,'lock-0'),(100,'lock-3'),(118,'lock-1'),(138,'lock-0')]),
        L('earring-control',5,parent='head-control',pivot=n((116,334)),transform={'x':232,'y':668},keys=[key(0,rotation=0),key(28,rotation=4),key(46,rotation=-7),key(64,rotation=5),key(86,rotation=-3),key(100,rotation=9),key(113,rotation=-5),key(134,rotation=1),key(143,rotation=0)]),
        L('earring',6,'earring','earring-control',h('earring')),
        cel('left-sleeve',7),cel('right-sleeve',8),cel('left-hand',9),cel('right-hand',10),
        cel('letter',11),cel('left-thumb',12),cel('right-thumb',13),
        L('foreground',14,'foreground')],
       'camera':{'keyframes':[key(0,x=0,y=0,scale=1),key(43,x=-25,y=-8,scale=1.045),
           hold(44,x=-185,y=-635,scale=1.85),key(90,x=-190,y=-620,scale=1.88),
           hold(91,x=-90,y=-20,scale=1.25),key(143,x=-103,y=7,scale=1.32)]}}

def validate(s):
    rows=[];worst=0.;amin=255;projected=[]
    for f in range(FRAMES):
        p=pose(f)
        def sample(name,xy):
            lay=s.ids[name];idx=max(i for i,t in enumerate(lay['times']) if t<=f/FPS)
            img=lay['cels'][idx][1];v=lay['track'].evaluate(f/FPS)
            x=round(xy[0]*2-v['x']);y=round(xy[1]*2-v['y'])
            return img.getpixel((x,y))[3] if 0<=x<img.width and 0<=y<img.height else 0
        al=[]
        for side,pin in [('left',p['pin_l']),('right',p['pin_r'])]:
            sh,k,w=p[side];v=e.u(k,w)
            worst=max(worst,abs(math.dist(sh,k)-UPPER),abs(math.dist(k,w)-LOWER))
            al += [sample(side+'-sleeve',sh),sample(side+'-sleeve',e.a(w,v,-4)),
                   sample(side+'-hand',w),sample(side+'-hand',pin),
                   sample(side+'-thumb',pin),sample('letter',pin)]
        amin=min(amin,*al)
        if min(al)<130:raise ValueError(f'registration at {f}: {al}')
        if f in SAMPLES:
            cam=s.camera.evaluate(f/FPS);cam['x']+=540;cam['y']+=960;cm=matrix(cam,(540,960))
            pair=[]
            for side,pin in [('left',p['pin_l']),('right',p['pin_r'])]:
                x,y=point(cm,*n(pin));xy=round(x),round(y)
                if not (0<=xy[0]<1080 and 0<=xy[1]<1920):raise ValueError(f'letter grip offscreen {f} {xy}')
                for layer in (side+'-thumb','letter'):
                    pair.append(s.frame(f,layer_ids={layer},transparent=True).getpixel(xy)[3])
                wx,wy=point(cm,*n(p[side][-1]));wxy=round(wx),round(wy)
                if not (10<=wxy[0]<1070 and 10<=wxy[1]<1910):
                    raise ValueError(f'cropped wrist in camera beat {f} {wxy}')
                pair.append(s.frame(f,layer_ids={side+'-hand'},transparent=True).getpixel(wxy)[3])
            if min(pair)<100:raise ValueError(f'projected paper pinch {f}: {pair}')
            projected.append({'frame':f,'alpha':pair})
        rows.append({'frame':f,'register':p,'source_contact_alpha':al})
    if worst>1e-6:raise ValueError('bone length mismatch')
    return {'frames':FRAMES,'decoded_source_pixels':s.total_pixels,'exposures_each':len(EXPOSURES),
            'bone_length_error':worst,'min_source_contact_alpha':amin,'projected_grip':projected,
            'poses':rows,'sample_sha256':{str(f):sha(s.frame(f).tobytes()) for f in SAMPLES}}

def build(target,ss=2):
    target=_target(target,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.paperlight-') as td:
        out=Path(td)/'paperlight';out.mkdir()
        stage(e.Art(ss=ss)).save(out/'stage.png')
        foreground(e.Art(ss=ss)).save(out/'foreground.png')
        bb=dict(body_assets(out,ss));neck=head_assets(out,ss)
        writers={'left-sleeve':lambda p:sleeve(p,'left',ss),'right-sleeve':lambda p:sleeve(p,'right',ss),
                 'left-hand':lambda p:hand(p,'left',ss),'right-hand':lambda p:hand(p,'right',ss),
                 'letter':lambda p:letter(p,ss),'left-thumb':lambda p:hand(p,'left',ss,True),
                 'right-thumb':lambda p:hand(p,'right',ss,True)}
        origins={name:[] for name in writers}
        for f in EXPOSURES:
            p=pose(f)
            for name,maker in writers.items():
                da,im=maker(p);xy=e.write_cel(out,f'{name}-{f:03}',da,im)
                origins[name].append((f,xy))
        write(out/'scene.json',doc(origins,bb,neck))
        write(out/'project.json',{'version':1,'canvas':{'width':1080,'height':1920,'fps':FPS},
                                  'shots':[{'id':'paperlight','scene':'scene.json','start':0,'end':FRAMES}]})
        write(out/'paperlight-report.json',validate(Scene(out/'scene.json')))
        _rename_noreplace(out,target)
    return target/'project.json'

def sheet(video,out,all_frames=False):
    frames=list(range(FRAMES)) if all_frames else list(SAMPLES)
    cols=8 if all_frames else 6;w,h=(135,240) if all_frames else (180,320)
    cell=h+22;grid=Image.new('RGB',(w*cols,cell*math.ceil(len(frames)/cols)),'#1c2938')
    draw=ImageDraw.Draw(grid);count=SIZE[0]*SIZE[1]*3;full=hashlib.sha256();hashes=[];nn=0
    p=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-i',str(video),'-map','0:v:0',
                        '-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        while True:
            data=p.stdout.read(count)
            if not data:break
            if len(data)!=count or nn>=FRAMES:raise ValueError('incomplete decode')
            full.update(data);hashes.append(sha(data))
            if nn in frames:
                i=frames.index(nn);x=i%cols*w;y=i//cols*cell
                grid.paste(Image.frombytes('RGB',SIZE,data).resize((w,h),Image.Resampling.LANCZOS),(x,y))
                draw.text((x+4,y+h+4),f'Frame {nn:03}',fill='white')
            nn+=1
        p.stdout.close()
        if p.wait(timeout=30) or nn!=FRAMES:raise ValueError('native video incomplete')
    finally:
        if p.poll() is None:p.kill();p.wait()
    target=_target(out,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.paperlight-sheet-') as td:
        dest=Path(td)/'sheet.png';grid.save(dest);_rename_noreplace(dest,target)
    return {'decoded_frames':nn,'distinct_frames':len(set(hashes)),'rgb24_sha256':full.hexdigest(),'sheet_sha256':sha(target.read_bytes())}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);subs=parser.add_subparsers(dest='cmd',required=True)
    b=subs.add_parser('build');b.add_argument('out');b.add_argument('--ss',type=int,choices=(1,2),default=2)
    s=subs.add_parser('sheet');s.add_argument('video');s.add_argument('out');s.add_argument('--all',action='store_true')
    x=parser.parse_args(argv)
    if x.cmd=='build':print(build(x.out,x.ss))
    else:print(json.dumps(sheet(x.video,x.out,x.all),indent=2))
if __name__=='__main__':main()
