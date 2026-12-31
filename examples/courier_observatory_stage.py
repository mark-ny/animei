"""Re-stage the original registered courier action in a native observatory ruin."""
from __future__ import annotations

import argparse
import copy
import bisect
import hashlib
import json
import random
from pathlib import Path
import tempfile
from unittest.mock import patch
from PIL import Image, ImageDraw, ImageChops, ImageFilter
from anime_engine.core import Scene, IDENTITY
from anime_engine.native_ink import NativeInk
from anime_engine.cel_light import shade
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.project_history import _canonical
from anime_engine.registered_ora import _snapshot, _read
from examples import cel_light_observatory_demo as arch_recipe
from examples.registration_portrait_demo import curve

W,H=1080,1920
SIZE=(W,H)
FLOOR=1666
LEDGE=(800,1350)
ARCH_SCALE=1.27
ARCH_OFFSET=(-90,-190)
OLD_STAGE_IDS={'stage-far','step-front'}
REVIEW_FRAMES=(0,37,48,64,104,119)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(p):
    return sha(p.read_bytes())


def far_art(out,ss):
    """Atmospheric sky and mountain silhouettes; arch aperture occludes them."""
    d=NativeInk(W,H,supersample=ss)
    # Atmospheric stop-based sky, with brighter distant haze behind
    # hair and shoulders so silhouette readability stays clear.
    im=Image.new('RGBA',(W*ss,H*ss));dr=ImageDraw.Draw(im)
    from PIL import ImageColor
    stops=[(0,'#253c4f'),(290,'#607c89'),(560,'#8caaa8'),(910,'#8f9b91'),(1450,'#8b897c'),(1920,'#53636a')]
    vals=[(y*ss,ImageColor.getrgb(c)) for y,c in stops]
    for y in range(H*ss):
        idx=min(len(vals)-2,max(0,bisect.bisect_right([t for t,c in vals],y)-1))
        a,c0=vals[idx];b,c1=vals[idx+1];t=(y-a)/max(1,b-a)
        c=tuple(round(x+(z-x)*t) for x,z in zip(c0,c1))+(255,)
        dr.line((0,y,W*ss,y),fill=c)
    # A small soft moon disk, behind the carved arch and character, rather
    # than a foreground sticker. Its placement creates a motivated cool key.
    glow=d.canvas();d.oval(glow,(621,448,721,548),(176,199,191,43))
    halo=Image.new('RGBA',glow.size,(159,201,204,0));halo.putalpha(glow.getchannel('A').filter(ImageFilter.GaussianBlur(22*ss)))
    im.alpha_composite(halo);d.oval(im,(651,478,691,518),'#c8cfbc')
    # Soft, original long cloud strips in the distant aperture, not a
    # bright flat disk behind the actor. Subtle opacity keeps focus on face.
    clouds=d.canvas()
    for path in (
       curve((125,478),(302,455,407,479,523,467),(643,456,792,462,960,490),(797,487,650,494,518,493),(390,507,250,490,125,478)),
       curve((70,724),(250,697,382,721,508,711),(704,691,823,707,1010,725),(850,724,716,739,519,737),(371,751,209,736,70,724))):
        d.shape(clouds,path,(190,199,185,33))
    im.alpha_composite(clouds)
    # Layered geological silhouettes with hand-designed jagged ridges.
    ridges=[
      ([(0,964),(61,877),(91,818),(119,832),(152,842),(184,880),(221,812),(261,753),(286,778),(320,783),(361,825),(394,766),(431,727),(445,705),(479,747),(504,759),(541,833),(574,803),(601,788),(625,751),(648,762),(674,807),(712,832),(747,808),(814,765),(850,799),(875,812),(905,874),(958,822),(1000,790),(1030,813),(1080,855)],'#657c7b'),
      ([(0,1104),(45,1046),(72,1028),(103,968),(139,988),(176,1010),(194,1032),(231,1007),(263,953),(285,910),(318,936),(368,988),(397,962),(431,917),(455,867),(488,910),(512,931),(536,968),(578,949),(640,919),(671,954),(700,1003),(728,1031),(792,977),(829,935),(864,909),(905,949),(930,986),(957,1025),(1024,976),(1080,955)],'#51666a'),
      ([(0,1230),(112,1114),(247,1152),(338,1033),(447,1140),(542,1036),(619,1142),(718,1080),(798,1165),(914,1050),(1080,1197)],'#3c535c')
    ]
    for i,(points,col) in enumerate(ridges):
        d.shape(im,points+[(1080,1480),(0,1480)],col)
        # Ridgeline reflected atmospheric edges kept restrained.
        d.stroke(im,points,'#80928b' if i==0 else '#627879',2 if i==0 else 1.5)
    # Distant observatory silhouette and tiny warm signal windows on a ledge.
    for x,y,w,h in ((404,1089,50,128),(463,1147,38,68),(607,1076,65,145),(682,1140,38,81)):
        d.shape(im,[(x,y),(x+w,y),(x+w,y+h),(x,y+h)],'#304650')
        d.shape(im,[(x-5,y),(x+w/2,y-30),(x+w+5,y)],'#304650')
        for j in range(2):
            d.shape(im,[(x+12+j*16,y+27),(x+20+j*16,y+27),(x+20+j*16,y+45),(x+12+j*16,y+45)],'#d7ae6b')
    # Framing ruined walls behind the freestanding carved portal.
    for points,col in [([(-10,0),(162,0),(162,375),(116,416),(116,1470),(-10,1470)],'#263e49'),
                       ([(920,0),(1090,0),(1090,1470),(971,1470),(971,459),(920,407)],'#344953')]:
        d.shape(im,points,col)
    for x0,x1 in ((0,115),(973,1080)):
        for j,y in enumerate(range(160,1450,161)):
            d.stroke(im,[(x0,y),(x1,y+8)],'#415661',2.5)
            x=x0+(x1-x0)*(0.4 if j%2 else .7)
            d.stroke(im,[(x,y+6),(x,y+151)],'#415661',2)
    d.save(im,out/'stage-atmosphere.png')


def floor_art(out,ss):
    d=NativeInk(W,H,supersample=ss)
    im=d.canvas()
    # Direct perspective geometry on the stage plane; soles remain y1666.
    horizon=1450;vanish=(540,1370)
    rows=[1450,1477,1516,1568,1634,1716,1818,1940]
    edges=list(range(-3200,4400,550))
    rng=random.Random(77)
    def px(x,y):
        return vanish[0]+(x-vanish[0])*(y-vanish[1])/(1940-vanish[1])
    colors=['#596568','#5b6567','#606969','#566164','#646968','#5e6767']
    for j,(yt,yb) in enumerate(zip(rows,rows[1:])):
        edges_shift=[v+(275 if j%2 else 0) for v in edges]
        for i,(a,b) in enumerate(zip(edges_shift,edges_shift[1:])):
            poly=[(px(a,yt),yt),(px(b,yt),yt),(px(b,yb),yb),(px(a,yb),yb)]
            if max(x for x,y in poly)<0 or min(x for x,y in poly)>W:continue
            d.shape(im,poly,colors[(j*3+i)%len(colors)],'#344953',1.5)
            # Chipped top edges, slightly uneven value and restrained detail.
            xt0,xt1=px(a,yt),px(b,yt)
            d.stroke(im,[(xt0+3,yt+3),(xt0+(xt1-xt0)*.65,yt+4)],'#86918b',1.6)
            for k in range(2 if j<4 else 4):
                t=rng.uniform(.2,.8);y=rng.uniform(yt+5,yb-5) if yb-yt>10 else (yt+yb)/2
                x=px(a+(b-a)*t,y);dx=rng.uniform(4,19)*(y-horizon+175)/650
                d.stroke(im,[(x,y),(x+dx*.7,y-2),(x+dx,y+1)],'#77817d',rng.uniform(.8,1.4))
            if j>=4 and i%4==0:
                x=px(a+(b-a)*.45,(yt+yb)/2);y=(yt+yb)/2
                d.stroke(im,[(x-10,y-7),(x-4,y-2),(x-2,y+8),(x+11,y+14)],'#414e53',1.3)
    # A small perspective cast shadow seats the static plinth on flagstone.
    sh=d.canvas();d.oval(sh,(676,1645,930,1693),(24,36,43,112))
    soft=Image.new('RGBA',sh.size,(21,34,43,0));soft.putalpha(sh.getchannel('A').filter(ImageFilter.GaussianBlur(9*ss)))
    im.alpha_composite(soft)
    d.save(im,out/'stage-floor-full.png')


def arch_art(out,ss):
    # Use the exact released original path recipe directly at target native
    # coordinates, not a resized earlier PNG. Local temporary factory only;
    # no edits to original published module or assets.
    def factory(*args,**kwargs):
        return NativeInk(W,H,scale=ARCH_SCALE,offset=ARCH_OFFSET,supersample=ss)
    with patch.object(arch_recipe,'NativeInk',factory):
        src=arch_recipe.make_art(out/'arch-source',ss)
    Image.new('L',SIZE,255).save(src/'ambient.png')
    spec={'version':1,'base':'base.png','ink':'ink.png','lights':[
        {'id':'ambient','mask':'ambient.png','channel':'gray','mode':'multiply','color':[112,150,160],'strength':190},
        {'id':'shadow','mask':'shadow.png','channel':'gray','mode':'multiply','color':[75,93,122],'strength':192},
        {'id':'moon-key','mask':'key-revised.png','channel':'gray','mode':'tint','color':[139,179,185],'strength':108},
        {'id':'rim','mask':'rim.png','channel':'gray','mode':'screen','color':[180,210,181],'strength':76},
    ]}
    spec['expect_base_sha256']=file_sha(src/'base.png');spec['expect_ink_sha256']=file_sha(src/'ink.png')
    for l in spec['lights']:l['expect_mask_sha256']=file_sha(src/l['mask'])
    (src/'stage.json').write_bytes(_canonical(spec))
    report=shade(src/'stage.json',out/'arch-lit')
    return report


def pedestal_art(out,old,ss):
    """Repaint a registered original plinth; never change its seat alpha."""
    d=NativeInk(W,H,supersample=ss)
    im=d.canvas()
    # Same exact original silhouette and ledge y1350. Artwork covers all
    # old solid geometry before restoring its original alpha support.
    d.shape(im,[(691,1346),(888,1346),(888,1664),(691,1664)],'#667777')
    d.shape(im,[(703,1350),(852,1350),(883,1369),(696,1369)],'#b6b09a','#3c4c51',2.5)
    d.shape(im,[(696,1369),(883,1369),(882,1659),(696,1659)],'#6d7774','#3d4b50',3)
    d.shape(im,[(869,1372),(882,1369),(882,1659),(866,1655)],'#455861')
    d.shape(im,[(704,1380),(869,1380),(866,1401),(704,1401)],'#84918a','#4c5c5d',1.8)
    d.shape(im,[(708,1402),(865,1402),(865,1638),(708,1644)],'#647475','#42555e',2)
    d.shape(im,[(709,1412),(723,1411),(720,1634),(710,1644)],'#82928a')
    d.shape(im,[(719,1420),(855,1416),(852,1625),(724,1632)],'#57686d','#a3a395',1.8)
    # Artist-authored inlaid astronomical glyph on plinth's front, similar
    # motif family to arch's keystone but independent original paths.
    cx,cy=788,1505
    diamond=[(cx,cy-63),(cx+48,cy),(cx,cy+63),(cx-48,cy)]
    d.shape(im,diamond,'#526269','#a4a18b',2.5)
    inner=[(cx,cy-45),(cx+33,cy),(cx,cy+45),(cx-33,cy)]
    d.shape(im,inner,'#455a62','#82948b',1.5)
    star=[(cx,cy-31),(cx+8,cy-8),(cx+25,cy),(cx+8,cy+7),(cx,cy+31),(cx-8,cy+7),(cx-25,cy),(cx-8,cy-8)]
    d.shape(im,star,'#a79b78','#4a5a5c',1.8)
    for x,y in ((735,1443),(840,1438),(735,1611),(840,1607)):
        d.oval(im,(x-4,y-4,x+4,y+4),'#b8a98b','#485c60',1.5)
    for y in (1420,1576,1636):
        d.stroke(im,[(708,y),(865,y-4)],'#465963',1.7)
    d.stroke(im,[(704,1374),(878,1374)],'#d9c6a1',2.9)
    d.stroke(im,[(711,1648),(863,1644)],'#a2a28f',2.1)
    for xy in ([(741,1451),(748,1460),(743,1471)],[(828,1587),(824,1594),(831,1602)],[(745,1561),(758,1559),(766,1564)]):
        d.stroke(im,xy,'#485e62',1.2)
    finished=d.finish(im).convert('RGBA')
    finished.putalpha(old.getchannel('A'))
    finished.save(out/'stage-plinth-full.png')
    # Subtle response only once the actual capsule is seated. Local light
    # and glyph are separate editable layers; no changing foreground rig.
    lit=d.canvas();d.oval(lit,(752,1338,848,1376),(255,191,106,112))
    core=d.finish(lit).getchannel('A').filter(ImageFilter.GaussianBlur(5))
    light=Image.new('RGBA',SIZE,(249,181,100,0));light.putalpha(ImageChops.multiply(core,old.getchannel('A')))
    glyph=d.canvas();d.shape(glyph,star,(248,204,124,205))
    ga=d.finish(glyph).convert('RGBA');ga.putalpha(ImageChops.multiply(ga.getchannel('A'),old.getchannel('A')))
    light.alpha_composite(ga)
    light.save(out/'stage-reaction-full.png')
    return finished


def foreground_art(out,ss):
    """Narrow depth framing kept outside the original courier's action."""
    d=NativeInk(W,H,supersample=ss)
    # Near chipped vertical walls are deliberately separate left/right
    # layers, not one full registered foreground raster.
    left=[(0,0),(66,0),(77,245),(52,608),(83,985),(48,1420),(68,1710),(0,1860)]
    right=[(1080,0),(1037,0),(1017,374),(1042,735),(1003,1122),(1034,1518),(1001,1890),(1080,1920)]
    for poly,side in ((left,-1),(right,1)):
        layer=d.canvas();d.shape(layer,poly,'#273b45','#1b2c38',3)
        x=48 if side<0 else 1030
        for y in (230,460,720,995,1260,1530,1780):
            d.stroke(layer,[(0 if side<0 else x,y),(x if side<0 else W,y+11)],'#42555d',2.4)
        d.save(layer,out/('stage-front-left-full.png' if side<0 else 'stage-front-right-full.png'))


def _crop_layer(stage,source,id,z,bbox=None,extra=None):
    im=Image.open(source).convert('RGBA')
    b=im.getchannel('A').getbbox() if bbox is None else bbox
    if b is None:raise ValueError('empty stage artwork '+id)
    b=(max(0,b[0]-7),max(0,b[1]-7),min(im.width,b[2]+7),min(im.height,b[3]+7))
    name=id+'.png';im.crop(b).save(stage/name)
    row={'id':id,'asset':name,'z':z}
    if b[:2]!=(0,0):row['transform']={'x':b[0],'y':b[1]}
    if extra is not None:
        row.update(extra(row))
    return row,b


def _review(old,new,out,ids,frames):
    sheet=Image.new('RGB',(len(frames)*270,2*(480+24)),'#1a252e')
    draw=ImageDraw.Draw(sheet);records=[]
    for i,f in enumerate(frames):
        before=old.frame(f);after=new.frame(f)
        x=i*270
        for j,im in enumerate((before,after)):
            shown=im.copy();shown.thumbnail((270,480),Image.Resampling.LANCZOS)
            sheet.paste(shown.convert('RGB'),(x,j*504));draw.text((x+9,j*504+484),('Old ' if j==0 else 'New ')+str(f),fill='white')
        a=old.frame(f,layer_ids=ids,transparent=True)
        b=new.frame(f,layer_ids=ids,transparent=True)
        if a.tobytes()!=b.tobytes():raise ValueError('actual character/prop pass changed at frame '+str(f))
        diff=ImageChops.difference(before.convert('RGB'),after.convert('RGB'))
        diff=ImageChops.lighter(ImageChops.lighter(diff.getchannel('R'),diff.getchannel('G')),diff.getchannel('B'))
        records.append({'frame':f,'changed_pixels':sum(diff.histogram()[1:]),'isolated_character_sha256':sha(a.tobytes())})
    sheet.save(out/'stage-before-after.png')
    return records


def build(source,out,ss=2,frames=REVIEW_FRAMES):
    if not isinstance(frames,(tuple,list)) or not 1<=len(frames)<=8 or any(type(f) is not int or not 0<=f<120 for f in frames) or len(set(frames))!=len(frames):
        raise ValueError('select 1–8 distinct valid review frames')
    p,doc,size,blobs=_snapshot(source)
    if size!=SIZE or doc['canvas']['fps']!=24 or doc['canvas']['duration']!=5:
        raise ValueError('requires exact 1080x1920 120-frame registered place action')
    oldids={l['id']:l for l in doc['layers']}
    if not OLD_STAGE_IDS<=oldids.keys() or oldids['step-front'].get('asset')!='step-front.png' or oldids['stage-far'].get('asset')!='stage-far.png':
        raise ValueError('requires original stage and seat layers')
    if oldids['step-front'].get('parent') or oldids['step-front'].get('transform') or oldids['step-front'].get('keyframes'):
        raise ValueError('seat source must retain original static registration')
    if oldids['capsule-control']['pivot']!=[800,1316] or oldids['ground-shadow']['pivot']!=[420,1664]:
        raise ValueError('original placement registration differs')
    target=_target(out,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.observatory-stage-') as td:
        stage=Path(td)/'scene';stage.mkdir()
        for n,b in blobs.items():
            dest=stage/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
        art=stage/'stage-art-source';art.mkdir()
        far_art(art,ss);floor_art(art,ss);arch_report=arch_art(art,ss)
        old_ped=Image.open(stage/'step-front.png').convert('RGBA')
        bbox=old_ped.getchannel('A').getbbox()
        if bbox is None or any(abs(a-b)>6 for a,b in zip(bbox,(691,1346,888,1664))) or old_ped.getpixel(LEDGE)[3]<128:
            raise ValueError('original visible seat support differs')
        new_ped=pedestal_art(art,old_ped,ss)
        if old_ped.getchannel('A').tobytes()!=new_ped.getchannel('A').tobytes():
            raise ValueError('pedestal recolor changed original silhouette')
        foreground_art(art,ss)
        revised=copy.deepcopy(doc)
        newrows={l['id']:l for l in revised['layers']}
        # Original static stage IDs retained (their declared artwork only
        # is replaced). Character, contacts, shadow, cels and camera unchanged.
        (stage/'stage-atmosphere.png').write_bytes((art/'stage-atmosphere.png').read_bytes())
        newrows['stage-far']['asset']='stage-atmosphere.png'
        ped,bp=_crop_layer(stage,art/'stage-plinth-full.png','stage-plinth',-10)
        newrows['step-front'].update(asset=ped['asset'],transform=ped.get('transform',{}))
        floor,bf=_crop_layer(stage,art/'stage-floor-full.png','stage-floor',-18)
        arch,ba=_crop_layer(stage,art/'arch-lit'/'merged.png','stage-arch',-15)
        left,bl=_crop_layer(stage,art/'stage-front-left-full.png','stage-front-left',20)
        right,br=_crop_layer(stage,art/'stage-front-right-full.png','stage-front-right',20)
        def pulse(row):
            return {'transform':{**row.get('transform',{}),'opacity':0},
                    'keyframes':[{'t':0,'opacity':0,'ease':'hold'},
                                 {'t':48/24,'opacity':0,'ease':'smooth'},
                                 {'t':65/24,'opacity':.84,'ease':'smooth'},
                                 {'t':85/24,'opacity':.63,'ease':'smooth'},
                                 {'t':5,'opacity':.72,'ease':'smooth'}]}
        reaction,bg=_crop_layer(stage,art/'stage-reaction-full.png','stage-seated-light',-9.5,extra=pulse)
        revised['layers'].extend([floor,arch,left,right,reaction])
        (stage/'observatory-place-scene.json').write_bytes(_canonical(revised))
        (stage/'project.json').write_bytes(_canonical({'version':1,'canvas':{'width':W,'height':H,'fps':24},
            'shots':[{'id':'place-observatory','scene':'observatory-place-scene.json','start':0,'end':120}]}))
        from anime_engine.timeline import Project
        Project(stage/'project.json')
        old=Scene(stage/p.name);new=Scene(stage/'observatory-place-scene.json')
        immutable_ids=set(oldids)-OLD_STAGE_IDS
        assert all(oldids[i]==newrows[i] for i in immutable_ids)
        assert {k:v for k,v in doc.items() if k!='layers'}=={k:v for k,v in revised.items() if k!='layers'}
        transforms=0
        for f in range(121):
            ow,oa=old.world_matrices(f/24);nw,na=new.world_matrices(f/24)
            for i in immutable_ids:
                if ow[i]!=nw[i] or oa[i]!=na[i]:raise ValueError('immutable layer transform changed')
                transforms+=1
        chars=[i for i in immutable_ids if oldids[i].get('z',0)>0 and any(k in oldids[i] for k in ('asset','cels','mouths'))]
        records=_review(old,new,stage,chars,frames)
        char_min=W;char_max=0.
        for f in range(121):
            t=f/24;world,_=new.world_matrices(t)
            for ident in chars:
                row=new.ids[ident]
                if 'mesh' in row:
                    pts=row['mesh'].deform(t,ident,world,new.bind,IDENTITY)
                else:
                    im=row.get('asset')
                    if 'cels' in row:
                        im=row['cels'][bisect.bisect_right(row['times'],t)-1][1]
                    if im is None:continue
                    box=new.bboxes[id(im)]
                    if not box:continue
                    x0,y0,x1,y1=box;a,b,c,d,e,g=world[ident]
                    pts=[(a*x+c*y+e,b*x+d*y+g) for x,y in ((x0,y0),(x1,y0),(x0,y1),(x1,y1))]
                char_min=min(char_min,min(q[0] for q in pts));char_max=max(char_max,max(q[0] for q in pts))
        # Full registered world-space safety bound, including all mesh
        # vertices and actual held cel bounds. Padding covers affine filter.
        if char_min<=bl[2]+5 or char_max>=br[0]-5:
            raise ValueError('foreground is too close to conservative full-action body bounds')
        floor_alpha=Image.open(art/'stage-floor-full.png').getchannel('A')
        if min(floor_alpha.crop((100,FLOOR,980,FLOOR+1)).tobytes())<250:
            raise ValueError('floor artwork does not fully cover actual sole line')
        for f in range(49):
            if new.world_matrices(f/24)[1]['stage-seated-light']!=0:
                raise ValueError('reaction occurred before seating')
        if new.world_matrices(65/24)[1]['stage-seated-light']<.8:
            raise ValueError('seated light did not activate')
        pedestal_alpha_equal=[]
        for f in frames:
            a=old.frame(f,layer_ids=['step-front'],transparent=True).getchannel('A')
            b=new.frame(f,layer_ids=['step-front'],transparent=True).getchannel('A')
            pedestal_alpha_equal.append(a.tobytes()==b.tobytes())
        if not all(pedestal_alpha_equal):
            raise ValueError('cropped pedestal frame alpha registration differs')
        # New foreground never covers any isolated character/prop pixels at
        # the selected native review times. Full layer matrices and original
        # source dep bytes are separately verified over the entire action.
        overlaps=[]
        for f in frames:
            foreground=new.frame(f,layer_ids=['stage-front-left','stage-front-right'],transparent=True).getchannel('A')
            char=new.frame(f,layer_ids=chars,transparent=True).getchannel('A')
            overlaps.append(sum(ImageChops.multiply(foreground,char).histogram()[1:]))
        if max(overlaps,default=0)!=0:
            raise ValueError('foreground frame obscures original courier')
        if any(_read(p.parent,n)!=b or (stage/n).read_bytes()!=b for n,b in blobs.items()):
            raise ValueError('source dependency changed')
        report={'canvas':list(SIZE),'frames':120,'immutable_source_files':len(blobs),
                'original_dependencies_sha256':{n:sha(b) for n,b in sorted(blobs.items())},
                'immutable_layer_rows':len(immutable_ids),'immutable_transform_checks':transforms,
                'old_asset_pixels':old.total_pixels,'new_asset_pixels':new.total_pixels,
                'pedestal_alpha_sha256':sha(old_ped.getchannel('A').tobytes()),'seat':list(LEDGE),
                'seat_original_alpha':old_ped.getpixel(LEDGE)[3],'floor_sole_y':FLOOR,
                'arch_scale':ARCH_SCALE,'arch_offset':list(ARCH_OFFSET),'arch_alpha_equal':arch_report['baseline_alpha_sha256']==arch_report['merged_alpha_sha256'],
                'new_crop_boxes':{'plinth':bp,'floor':bf,'arch':ba,'left':bl,'right':br,'reaction':bg},
                'foreground_overlap_pixels':overlaps,'conservative_full_action_x_bounds':[float(char_min),float(char_max)],
                'pedestal_rendered_alpha_exact':pedestal_alpha_equal,'reaction_first_visible_frame':next(f for f in range(121) if new.world_matrices(f/24)[1]['stage-seated-light']>0),
                'review_frames':records,
                'review_sha256':file_sha(stage/'stage-before-after.png'),
                'new_scene_sha256':file_sha(stage/'observatory-place-scene.json')}
        (stage/'stage-report.json').write_bytes(_canonical(report))
        _rename_noreplace(stage,target)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--supersampling',type=int,default=2)
    a=parser.parse_args()
    print(json.dumps(build(a.source,a.out,a.supersampling),indent=2))


if __name__=='__main__':main()
