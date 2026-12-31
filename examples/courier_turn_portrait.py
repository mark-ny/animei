"""Two independently inked silent turn cels for the original courier portrait.

This adds plan-view facial redraws, not an affine spin, generated in-between
interpolation or crossfade. All published endpoint assets are regenerated
from the unchanged original source and checked before publishing the fixture.
"""
from __future__ import annotations
import argparse,copy,hashlib,json,math,tempfile
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw
from anime_engine.core import Scene
from anime_engine.project_bundle import _target,_rename_noreplace
from examples import courier_dialogue_portrait as prior
from examples.registration_portrait_demo import curve as C
from examples.lockbox_insert_demo import Drawing

W,H=prior.W,prior.H
CROPS=prior.CROPS
PIVOT=prior.PIVOTS['head']
INK=prior.INK
POSES=('turn-1','turn-2')
EYES=('half','closed','open')
BROWS=('neutral','resolve')
D=Drawing()

def shape(im,p,c,edge=None,w=1):D.shape(im,p,c,edge,w)
def line(im,p,c,w=1):D.line(im,p,c,w)
def oval(im,b,c,edge=None,w=1):D.oval(im,b,c,edge,w)
def grad(im,p,colors,axis='y',edge=None,w=1):
    D.grad(im,p,colors,axis)
    if edge:line(im,p+[p[0]],edge,w)
def taper(im,p,c,a=4,b=1):
    for i,(v,u) in enumerate(zip(p,p[1:])):
        t=i/max(1,len(p)-2);line(im,[v,u],c,a+(b-a)*t)
def masked(im,paint,outline):
    m=D.canvas();shape(m,outline,'white')
    paint.putalpha(ImageChops.multiply(paint.getchannel('A'),m.getchannel('A')))
    im.alpha_composite(paint)

def geometry(pose):
    if pose=='turn-1':
        # Quarter-turn release from the pronounced 3/4 starting silhouette.
        # The near cheek narrows, far cheek emerges in front of the nose, and
        # the far ear stays occluded until the next drawing.
        skin=C((405,373),(450,319,524,305,590,331),(651,355,684,423,693,491),
         (702,544,700,590,701,622),(703,654,710,689,719,711),
         (725,726,715,738,705,740),(706,763,701,788,693,811),
         (673,858,636,890,600,909),(583,918,567,923,557,922),
         (506,918,450,882,416,839),(380,792,365,735,357,675),
         (348,607,351,512,363,454),(372,412,387,389,405,373))
        hair=C((357,614),(330,560,316,483,327,410),(332,303,389,224,479,201),
          (526,180,581,187,630,207),(691,229,729,282,726,344),
          (736,388,718,444,699,483),(683,463,650,440,618,419),
          (588,408,558,397,540,377),(515,416,476,449,434,470),
          (411,503,399,538,388,557),(379,582,374,603,357,614))
        ears=[(340,617,399,725)]
        # Two observed foreshortened facial landmark banks; coordinates are
        # artist-authored, not interpolated from raster pixels.
        nose=(717,719);jaw=(557,922);stud=(359,697)
        mouth=(615,798);sockets=((399,604,535,641),(607,612,683,645))
    elif pose=='turn-2':
        # Nearly frontal. Both cheek planes now read, nose is internal, far
        # ear appears more strongly, jaw moves to the central axis.
        skin=C((396,379),(443,324,504,308,556,315),(606,315,666,342,694,389),
          (721,442,723,508,720,570),(719,646,708,725,681,791),
          (647,864,597,909,548,924),(495,919,441,873,407,805),
          (374,744,354,662,351,581),(345,509,356,436,396,379))
        hair=C((353,611),(323,558,312,478,324,406),(329,305,389,225,478,201),
          (526,180,584,187,632,207),(693,230,733,281,734,345),
          (746,390,733,456,714,488),(706,465,681,445,644,422),
          (611,414,568,393,541,376),(513,422,467,453,427,469),
          (405,507,387,539,376,575),(370,593,363,604,353,611))
        ears=[(331,610,384,719),(701,611,744,715)]
        nose=(623,732);jaw=(548,924);stud=(350,692)
        mouth=(570,798);sockets=((396,603,522,641),(577,605,685,642))
    else:raise ValueError('choose turn-1 or turn-2')
    return {'skin':skin,'hair':hair,'ears':ears,'nose':nose,'jaw':jaw,'stud':stud,
            'mouth':mouth,'eyes':sockets}

def head(pose):
    g=geometry(pose);near=pose=='turn-1';im=D.canvas()
    # EXACT shared neck/anchor recipe. It is independent from the moving jaw,
    # so the scarf overlap stays registered while the cranium changes shape.
    neck=C((477,845),(492,873,490,920,474,963),(516,994,571,995,617,962),
      (598,920,598,873,617,848),(566,831,522,831,477,845))
    grad(im,neck,('#a97260','#dda881'),'x',INK,5)
    shape(im,C((490,878),(525,907,563,916,601,887),(594,918,600,943,609,959),
       (570,981,521,973,481,952),(489,928,491,904,490,878)),'#a66f5c')
    # Re-ink the near-side undercut and ear. The far ear is only shown
    # when the next pose exposes the actual side of the head.
    if near:
        back=C((350,432),(326,516,338,653,363,745),(386,815,424,862,474,880),
         (453,833,438,792,424,742),(398,629,385,503,350,432))
    else:
        back=C((347,436),(323,520,332,646,360,741),(382,813,420,862,472,880),
         (451,834,435,793,420,739),(395,623,381,500,347,436))
    shape(im,back,'#263c47',INK,5)
    for idx,(x0,y0,x1,y1) in enumerate(g['ears']):
        ear=C((x0+10,y0+7),(x0-11,y0-8,x0-13,y0+33,x0+3,y0+65),
         (x0+15,y1,x1-6,y1+6,x1,y1-21),(x1+13,y0+35,x1-3,y0+7,x0+10,y0+7))
        grad(im,ear,('#b57a67','#dea585'),'x',INK,4)
        taper(im,C((x0+10,y0+24),(x0+1,y0+44,x0+17,y0+64,x0+28,y0+73)),'#9a665c',3,1)
        line(im,C((x0+16,y0+39),(x0+28,y0+30,x0+36,y0+48,x0+29,y0+53)),'#e5b08a',2)
    skin=g['skin'];grad(im,skin,('#c68c6e','#eeb88e'),'x',INK,5.5)
    paint=D.canvas()
    if near:
        # The near side still covers more of the cheek; far shadow has a
        # separate plane now. Internal nose becomes less pronounced.
        shape(paint,C((391,411),(372,471,373,552,390,610),(402,643,416,661,435,682),
          (433,725,449,775,478,818),(501,855,525,890,557,920),
          (507,918,451,882,416,839),(380,792,365,735,357,675),
          (348,607,351,512,363,454),(373,433,381,418,391,411)),'#c08a70')
        shape(paint,C((689,481),(704,545,699,587,701,625),(704,658,710,688,716,712),
          (723,726,715,735,706,737),(706,762,699,790,691,810),(675,848,650,874,620,894),
          (639,858,658,831,665,797),(674,755,671,705,679,663),(687,615,690,557,689,481)),'#d59b77')
        shape(paint,C((679,606),(684,641,697,682,715,712),(723,724,715,735,706,738),
          (696,744,683,743,674,735),(665,723,666,703,671,686),(675,656,679,630,679,606)),'#d5a17a')
        taper(paint,C((682,626),(686,655,700,694,716,714),(720,725,715,734,706,734)),'#985f53',3.4,1.0)
        taper(paint,C((706,733),(697,727,687,732,684,738)),'#825650',2.7,.7)
        taper(paint,C((693,813),(679,853,647,880,615,899),(594,911,575,920,558,919)),'#f2cc9d',3,.8)
        taper(paint,C((430,687),(455,679,485,683,506,697)),'#e6b28b',3,.7)
        taper(paint,C((644,688),(661,685,674,687,685,694)),'#e5b78e',2.4,.7)
        freckles=[(442,704),(459,708),(475,705),(491,708),(649,704),(663,707)]
        chin=560
    else:
        shape(paint,C((390,406),(368,472,368,558,386,620),(398,663,413,686,437,707),
          (425,767,451,828,486,874),(508,899,528,917,548,924),
          (495,919,441,873,407,805),(374,744,354,662,351,581),
          (345,509,356,436,390,406)),'#bf876e')
        shape(paint,C((692,405),(716,487,716,564,702,627),(693,668,675,691,651,710),
          (664,758,642,817,609,861),(587,891,565,913,548,924),
          (597,909,647,864,681,791),(708,725,719,646,720,570),
          (723,508,718,435,692,405)),'#d39a76')
        # Now an internal, clean angular nose; nose character is preserved
        # with the same warm plane and line weight, not flattened as a dot.
        shape(paint,C((597,618),(599,658,607,688,621,718),(631,733,624,745,609,743),
          (597,744,589,737,591,725),(595,695,596,650,597,618)),'#d59b77')
        taper(paint,C((598,646),(596,681,591,710,591,724),(590,734,598,740,607,739)),'#9a6557',3.5,.8)
        taper(paint,C((608,740),(614,744,624,738,627,732)),'#825650',2.7,.7)
        taper(paint,C((609,729),(614,731,619,730,623,727)),'#f3c99b',2.1,.5)
        taper(paint,C((410,692),(434,679,459,684,484,695)),'#dfab83',2.8,.7)
        taper(paint,C((626,695),(648,683,669,685,685,692)),'#e5b78e',2.8,.7)
        freckles=[(430,708),(448,711),(465,706),(635,705),(650,710),(667,707)]
        chin=550
    for x,y in freckles:oval(paint,(x-1.6,y-1.4,x+1.6,y+1.4),'#a86f5d')
    for x,y in [(chin-43,879),(chin-29,884),(chin-14,887),(chin,885),(chin+14,884),(chin+29,878)]:
        taper(paint,[(x,y),(x+1,y+3)],'#a67865',1.7,.6)
    masked(im,paint,skin)
    # Same identity, but independently authored swept hair edge and lock
    # shapes. Preserve broad light direction and sparse tapered strands.
    hair=g['hair'];grad(im,hair,('#1a2c38','#40555d'),'x',INK,6)
    if near:
        shape(im,C((337,406),(349,324,404,260,474,230),(446,259,422,297,404,338),
         (381,366,354,391,337,406)),'#456571')
        shape(im,C((466,226),(527,196,599,210,657,239),(684,253,709,279,721,308),
         (684,280,647,265,612,255),(567,239,521,229,466,226)),'#597779')
        strokes=[(C((345,434),(365,344,411,279,483,231)),'#8da5a2',4.2,.7),
          (C((365,411),(394,340,440,289,503,248)),'#64878a',3,.7),
          (C((405,377),(437,314,481,282,529,258)),'#405f6a',4,1),
          (C((514,219),(581,217,649,245,686,283)),'#9baaa0',4.7,.7),
          (C((554,238),(614,249,673,280,707,323)),'#6c8a8b',3.3,.8),
          (C((609,272),(661,302,693,346,706,385)),'#52747c',3.5,.8)]
        tips=[(C((395,342),(418,285,454,251,504,223),(475,264,454,309,453,358),(435,359,415,351,395,342)),'#2a4552'),
           (C((565,235),(625,252,664,283,687,324),(660,304,629,294,595,286),(581,274,569,250,565,235)),'#344d59')]
        side=C((355,515),(377,512,395,524,398,552),(392,583,393,612,394,638),
            (376,625,368,608,365,584),(355,552,354,534,355,515))
    else:
        shape(im,C((334,404),(349,323,402,260,474,229),(444,259,420,296,402,337),
         (380,364,351,390,334,404)),'#456571')
        shape(im,C((465,226),(527,196,599,210,658,240),(688,254,714,282,729,310),
         (689,282,648,265,613,255),(567,239,521,229,465,226)),'#597779')
        strokes=[(C((342,434),(362,345,410,279,482,231)),'#8da5a2',4.2,.7),
          (C((365,410),(393,338,440,288,503,247)),'#64878a',3,.7),
          (C((404,376),(438,313,480,281,528,257)),'#405f6a',4,1),
          (C((514,219),(582,217,651,246,689,285)),'#9baaa0',4.7,.7),
          (C((555,239),(616,251,676,282,711,325)),'#6c8a8b',3.3,.8),
          (C((611,272),(662,306,699,347,710,388)),'#52747c',3.5,.8)]
        tips=[(C((394,341),(418,286,452,250,503,222),(474,263,452,308,450,357),(434,358,414,350,394,341)),'#2a4552'),
          (C((564,235),(625,252,667,282,690,324),(660,304,631,294,596,286),(580,272,569,251,564,235)),'#344d59')]
        side=C((352,516),(375,512,395,524,397,552),(390,584,391,611,393,638),
          (374,625,366,608,363,584),(352,552,351,534,352,516))
    for p,c,a,b in strokes:taper(im,p,c,a,b)
    for p,c in tips:shape(im,p,c)
    taper(im,C((393,370),(413,324,450,280,490,252)),'#5e7d83',2.4,.7)
    shape(im,side,'#263d49')
    ex,ey=g['stud'];oval(im,(ex-5,ey-5,ex+5,ey+5),'#d2ad70','#725c4a',2)
    return im

def eyes(pose,kind):
    if kind not in EYES:raise ValueError('unknown silent-turn eye state')
    im=D.canvas()
    for idx,(x0,y0,x1,y1) in enumerate(geometry(pose)['eyes']):
        w=x1-x0;cy=(y0+y1)/2
        if kind=='closed':
            # Explicit line path follows each foreshortened eye socket and
            # doesn't carry either endpoint's screenshot through the turn.
            taper(im,C((x0,cy),(x0+w*.25,cy+10,x0+w*.69,cy+13,x1,cy-2)),INK,5.0,1.5)
            taper(im,C((x0+9,cy+13),(x0+w*.29,cy+20,x0+w*.64,cy+19,x1-4,cy+8)),'#ad7565',2.6,.8)
            continue
        top=y0+14 if kind=='half' else y0
        eye=C((x0,cy),(x0+w*.26,top,x0+w*.73,top-2,x1,cy-2),
          (x0+w*.74,y1,x0+w*.25,y1+1,x0,cy))
        shape(im,eye,'#f0dfc9');iris=D.canvas()
        # Gaze gradually settles from capsule-down to forward.
        gx=(.60 if pose=='turn-1' else .56);cx=x0+w*gx;pc=cy+(4 if pose=='turn-1' else 1)
        rx=min(w*.15,19);ry=17 if idx==0 else 15.5
        oval(iris,(cx-rx,pc-ry,cx+rx,pc+ry),'#426e70','#293e45',2)
        oval(iris,(cx-rx*.54,pc-ry*.72,cx+rx*.54,pc+ry*.72),'#1d3039')
        for n in range(8):
            a=.2+math.pi*.75*n/7
            line(iris,[(cx+rx*.67*math.cos(a),pc+ry*.67*math.sin(a)),(cx+rx*.91*math.cos(a),pc+ry*.91*math.sin(a))],'#83a998',.9)
        oval(iris,(cx-rx*.69,pc-ry*.72,cx-rx*.18,pc-ry*.23),'#fff2d7')
        oval(iris,(cx+rx*.22,pc+ry*.29,cx+rx*.46,pc+ry*.48),'#b5c7af')
        masked(im,iris,eye)
        taper(im,C((x0,cy),(x0+w*.26,top,x0+w*.73,top-2,x1,cy-2)),INK,5.8,2.1)
        taper(im,C((x0+2,cy+2),(x0+w*.26,y1,x0+w*.74,y1,x1-2,cy)),'#8f635b',2.4,.8)
        taper(im,C((x0+7,cy+16),(x0+w*.29,cy+21,x0+w*.68,cy+21,x1-7,cy+12)),'#aa7767',2.3,.5)
        taper(im,C((x0+9,top+3),(x0+w*.32,top-11,x0+w*.67,top-12,x1-9,top+2)),'#925f54',2.4,.6)
    return im

def brows(pose,kind):
    if kind not in BROWS:raise ValueError('unknown silent-turn brow state')
    im=D.canvas()
    for i,(x0,y0,x1,y1) in enumerate(geometry(pose)['eyes']):
        w=x1-x0;by=y0-40;inner=7 if kind=='resolve' else 0
        left=by+(inner if i==1 else 0);right=by+(inner if i==0 else 0)
        top=C((x0,left),(x0+w*.26,by-13,x0+w*.63,by-12,x1,right))
        bottom=C((x1,right),(x0+w*.66,by-1,x0+w*.26,by+1,x0,left+5))
        shape(im,top+bottom,'#3d393b')
        taper(im,C((x0+8,left),(x0+w*.24,by-8,x0+w*.62,by-7,x1-3,right)),'#675049',2.2,.55)
        for q in (.18,.34,.52):
            x=x0+w*q;y=by-5;line(im,[(x,y+2),(x+4,y-2)],'#55413e',1.05)
    return im

def mouth(pose):
    im=D.canvas();cx,cy=geometry(pose)['mouth']
    # Only the X/rest drawing is deliberately authored for the silence.
    # Its independently located corner and lower lip match the new jaw.
    if pose=='turn-1':
        t=C((cx-36,cy-3),(cx-22,cy+4,cx-10,cy+7,cx,cy+6),
          (cx+11,cy+5,cx+22,cy+1,cx+34,cy-5))
    else:
        t=C((cx-38,cy-3),(cx-23,cy+5,cx-10,cy+7,cx,cy+6),
          (cx+12,cy+5,cx+24,cy+2,cx+37,cy-5))
    taper(im,t,'#774b4b',3.6,1.15)
    taper(im,C((cx-17,cy+12),(cx-5,cy+15,cx+7,cy+15,cx+19,cy+11)),'#e7ae87',2.2,.6)
    return im

def _write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
def _hash(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def _inventory(out):return {p.name:_hash(p) for p in sorted(out.iterdir()) if p.is_file()}
def _save(im,path,crop=None):
    out=D.ink.finish(im)
    if crop:out=out.crop(crop)
    out.save(path,format='PNG')

def _artwork(out,ss):
    global D
    old=D;D=Drawing(ss=ss)
    try:
        for p in POSES:
            _save(head(p),out/f'head-{p}.png')
            for k in EYES:_save(eyes(p,k),out/f'eyes-{p}-{k}.png',CROPS['eyes'])
            for k in BROWS:_save(brows(p,k),out/f'brows-{p}-{k}.png',CROPS['brows'])
            _save(mouth(p),out/f'mouth-{p}-X.png',CROPS['mouth'])
    finally:D=old

def _difference(a,b):
    # Thresholded contour difference, not a qualitative rating.
    a=a.point(lambda v:255 if v>=128 else 0);b=b.point(lambda v:255 if v>=128 else 0)
    return ImageChops.difference(a,b).histogram()[255]

def _make(out,ss):
    # Prior source recipe is unmodified, so the 58 endpoint/art dependencies
    # regenerate exactly; no user-folder scan, external artwork or overwrite.
    prior._make(out,ss);before=_inventory(out)
    old_model=json.loads((out/'courier-dialogue-model-sheet.json').read_text())
    contract=copy.deepcopy(old_model);_artwork(out,ss)
    for p in POSES:
        contract['pose_states'][p]={'head-art':f'head-{p}.png','eyes-art':f'eyes-{p}-closed.png',
          'brows-art':f'brows-{p}-neutral.png','mouth-art':f'mouth-{p}-X.png'}
        contract['eyes'][p]={k:f'eyes-{p}-{k}.png' for k in EYES}
        contract['brows'][p]={k:f'brows-{p}-{k}.png' for k in BROWS}
        contract['mouths'][p]={'X':f'mouth-{p}-X.png'}
        with Image.open(out/f'head-{p}.png') as headim:
            a=headim.getchannel('A')
            if a.getpixel(PIVOT)<128:raise ValueError('turn head misses neck registration')
            contract['anchor_checks'].append({'asset':f'head-{p}.png','point':list(PIVOT),'alpha':a.getpixel(PIVOT)})
            for cat,values in [('eyes',EYES),('brows',BROWS),('mouth',('X',))]:
                hashes=set();slot=CROPS[cat];ma=a.crop(slot)
                for k in values:
                    path=out/f'{cat}-{p}-{k}.png'
                    with Image.open(path) as cell:
                        ca=cell.getchannel('A');bounds=ca.getbbox()
                        if not bounds or min(bounds[0],bounds[1],ca.width-bounds[2],ca.height-bounds[3])<1:
                            raise ValueError(f'cropped drawing touches slot edge: {path.name}')
                        if ImageChops.multiply(ca,ImageChops.invert(ma)).getextrema()[1]>8:
                            raise ValueError(f'cropped drawing outside head silhouette: {path.name}')
                        digest=hashlib.sha256(cell.tobytes()).hexdigest()
                        if digest in hashes:raise ValueError(f'duplicate turn drawing: {path.name}')
                        hashes.add(digest)
                        contract['cel_checks'][path.name]={'size':list(cell.size),'alpha_bounds':list(bounds),'rgba_sha256':digest}
    order=('attentive','turn-1','turn-2','front')
    contract['turn_order']=list(order);contract['silent_turn_only']=list(POSES)
    contract['artist_landmarks']={p:{name:list(geometry(p)[name]) for name in ('nose','jaw','stud','mouth')} for p in POSES}
    # Actual contour metrics verify that every intermediate adds a distinct
    # silhouette; report exact thresholded pixel changes as diagnostics.
    heads=[]
    for p in order:
        with Image.open(out/f'head-{p}.png') as im:heads.append(im.getchannel('A').crop((285,180,775,997)))
    direct=_difference(heads[0],heads[-1]);adj=[_difference(a,b) for a,b in zip(heads,heads[1:])]
    if any(v<=0 for v in adj):raise ValueError('turn requires genuinely distinct contours')
    contract['contour_review']={'crop':[285,180,775,997],'alpha_threshold':128,'target_order':list(order),
      'direct_endpoint_changed_pixels':direct,'adjacent_changed_pixels':adj}
    doc=json.loads((out/'courier-dialogue-scene.json').read_text())
    final_renders={}
    for p in POSES:
        d=copy.deepcopy(doc);bank=contract['pose_states'][p]
        for row in d['layers']:
            if row['id'] in bank:row['asset']=bank[row['id']]
        scene=out/f'courier-{p}-scene.json';_write(scene,d)
        preview=Scene(scene).frame(0);asset=out/f'courier-{p}-preview.png';preview.save(asset)
        final_renders[p]=asset
    # Actual endpoint poses re-evaluated with their closed eyes and X rests
    # for a like-for-like turn sheet, rather than comparing speech poses.
    sheet=Image.new('RGB',(4*405,750),'#1a2c3a');draw=ImageDraw.Draw(sheet)
    for i,p in enumerate(order):
        if p in final_renders:
            with Image.open(final_renders[p]) as im:frame=im.convert('RGB')
        else:
            d=copy.deepcopy(doc);bank=copy.deepcopy(contract['pose_states'][p])
            bank['eyes-art']=contract['eyes'][p]['closed'];bank['mouth-art']=contract['mouths'][p]['X']
            bank['brows-art']=contract['brows'][p]['neutral']
            for row in d['layers']:
                if row['id'] in bank:row['asset']=bank[row['id']]
            path=out/f'courier-{p}-turn-review-scene.json';_write(path,d)
            frame=Scene(path).frame(0).convert('RGB')
        # Face, neck and scarf crop at unscaled native relation.
        crop=frame.crop((250,150,810,1115)).resize((405,698),Image.Resampling.LANCZOS)
        sheet.paste(crop,(405*i,44));draw.text((405*i+14,14),p,fill='white')
    sheet.save(out/'courier-turn-review.png')
    after=_inventory(out)
    if any(after.get(n)!=sha for n,sha in before.items()):
        raise ValueError('published endpoint fixture changed during turn authoring')
    contract['preserved_prior_files']=before
    _write(out/'courier-turn-model-sheet.json',contract)
    return out/'courier-dialogue-scene.json'

def make(folder,ss=2):
    target=_target(folder,folder=True)
    with tempfile.TemporaryDirectory(prefix='.courier-turn-',dir=target.parent) as work:
        stage=Path(work)/'fixture';stage.mkdir()
        _make(stage,ss)
        _rename_noreplace(stage,target)
    return target/'courier-dialogue-scene.json'

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder')
    parser.add_argument('--supersample',type=int,choices=(1,2),default=2)
    args=parser.parse_args();print(make(args.folder,args.supersample))
