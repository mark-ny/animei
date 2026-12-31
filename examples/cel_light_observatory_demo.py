"""Original native observatory ruin, separately registered cel-light artwork."""
from __future__ import annotations

import argparse
import json
import math
import random
import hashlib
import io
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
from anime_engine.native_ink import NativeInk
from anime_engine.cel_light import shade
from anime_engine.ora import import_ora
from anime_engine.project_history import _canonical
from examples.registration_portrait_demo import curve

SIZE=(1080,1440)
MID=(500,690)
OUTER=(322,359)
INNER=(214,245)
DEPTH=(102,-69)
INK='#403c40'
FINE='#736961'
STONE=['#b6a08c','#bea994','#c1ad99','#ad9886','#bba28d','#c3af9c','#b5a08d']


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def point(angle, radius):
    a=math.radians(angle)
    return (MID[0]+math.cos(a)*radius[0],MID[1]-math.sin(a)*radius[1])


def arc(start,end,radius,n=12):
    return [point(start+(end-start)*i/n,radius) for i in range(n+1)]


def move(points,offset=DEPTH):
    return [(x+offset[0],y+offset[1]) for x,y in points]


def make_art(out,ss=2):
    """Direct native path/stone surface construction; no imported images."""
    out=Path(out);out.mkdir()
    d=NativeInk(*SIZE,supersample=ss)
    base=d.canvas();ink=d.canvas()
    shadow=d.canvas();key=d.canvas();rim=d.canvas();key_revised=d.canvas()
    white=(255,255,255,255)
    rng=random.Random(71)
    def mask(im,points,a=255):
        d.shape(im,points,(255,255,255,a))
    def shape(points,col,line=True,width=3):
        d.shape(base,points,col)
        # Actual front surfaces occlude prior ink and light from back faces.
        # Clear old registered artwork inside a newly painted opaque surface.
        for im in (ink,shadow,key,rim,key_revised):
            d.shape(im,points,(0,0,0,0))
        if line:d.stroke(ink,points+[points[0]],INK,width)
    def line(points,col=FINE,width=1.8):
        d.stroke(ink,points,col,width)
    def specks(points,n=12):
        # Place short mineral marks in the interior only with explicit
        # polygon clip. They are original tiny inked chips and striations.
        left=min(x for x,y in points);right=max(x for x,y in points)
        top=min(y for x,y in points);bottom=max(y for x,y in points)
        def inside(x,y):
            hit=False
            for (a,b),(c,e) in zip(points,points[1:]+points[:1]):
                if (b>y)!=(e>y) and x<(c-a)*(y-b)/(e-b)+a:hit=not hit
            return hit
        for _ in range(n):
            x=rng.uniform(left,right);y=rng.uniform(top,bottom)
            dx=rng.uniform(2,11);dy=rng.uniform(-3,3)
            if all(inside(X,Y) for X,Y in ((x,y),(x+dx,y+dy),(x-3,y-2),(x+dx+2,y+dy+3))):
                line([(x,y),(x+dx*.45,y+dy*.5),(x+dx,y+dy)],'#938174',rng.uniform(.75,1.45))
    # Three-dimensional depth side: back ring and inner passage have visible
    # thickness; central aperture remains actually transparent.
    rear_ring=move(arc(0,180,OUTER,50)+arc(180,0,INNER,50))
    shape(rear_ring,'#8d8079',True,4)
    # Front-to-back upright side planes and inner arch soffit.
    outer_right=[point(0,OUTER),move([point(0,OUTER)])[0],(924,1093),(822,1162)]
    shape(outer_right,'#89776d',True,4)
    mask(shadow,outer_right,238);mask(key_revised,outer_right,164)
    for y in (790,899,1007,1116):
        line([(822,y),(924,y-69)],'#614e4d',3)
    inner_left=[point(180,INNER),move([point(180,INNER)])[0],(388,1093),(286,1162)]
    shape(inner_left,'#81756f',True,4);mask(shadow,inner_left,225)
    for y in (790,899,1007,1116):
        line([(286,y),(388,y-69)],'#635755',3)
    for t in range(0,180,18):
        a=t;b=t+18
        inner=arc(a,b,INNER,9)+move(arc(b,a,INNER,9))
        shape(inner,'#91857d' if t%36 else '#9c8d83',True,2)
        mask(shadow,inner,220)
        if a<70:mask(key_revised,inner,145)
    # Outer arch depth lip upper/right extends behind the front arch.
    for t in range(0,180,18):
        outer=arc(t,t+18,OUTER,9)+move(arc(t+18,t,OUTER,9))
        shape(outer,'#a29388' if t<90 else '#ad9b8b',True,2.5)
        mask(shadow,outer,116 if t<90 else 66)
        if t<100:mask(key_revised,outer,195)
        else:mask(key,outer,165)
    # Staggered masonry, vertical pillars and structural trim.
    for left,right,is_left in ((178,286,True),(714,822,False)):
        pillar=[(left,690),(right,690),(right,1162),(left,1162)]
        shape(pillar,'#b5a18e',True,4)
        for i,(y0,y1) in enumerate(zip([690,792,894,1005,1101],[792,894,1005,1101,1162])):
            chip=4 if i%2 else 2
            poly=[(left+2,y0+2),(right-2,y0+2),(right-2,y1-chip),(left+chip,y1-chip)]
            shape(poly,STONE[(i+(0 if is_left else 3))%len(STONE)],True,2.5)
            # stone top chamfer and a jagged shadow plane, separately authored.
            top=[(left+5,y0+5),(right-5,y0+5),(right-11,y0+15),(left+9,y0+14)]
            mask(key if is_left else key_revised,top,238)
            band=[(left+7,y0+16),(left+26,y0+23),(left+21,y1-12),(left+7,y1-6)]
            mask(key,band,148 if is_left else 55)
            rightshade=[(right-22,y0+13),(right-4,y0+6),(right-4,y1-5),(right-28,y1-11)]
            mask(shadow,rightshade,200)
            mask(key_revised,rightshade,200 if not is_left else 95)
            specks(poly,20)
            if i%2==0:
                x=(left+right)/2
                line([(x-15,y0+31),(x-10,y0+38),(x-13,y0+48),(x+5,y0+59)],'#756056',1.4)
        # narrow raised incised vertical band.
        colx=left+22
        band=[(colx,700),(colx+30,700),(colx+30,1140),(colx,1140)]
        shape(band,'#c6b39d',True,3)
        mask(key,[(colx+4,704),(colx+13,704),(colx+13,1135),(colx+4,1135)],220 if is_left else 100)
        mask(shadow,[(colx+22,704),(colx+26,704),(colx+26,1135),(colx+22,1135)],225)
        for y in (745,815,885,955,1025,1095):
            x=colx+15
            line([(x,y-9),(x+8,y),(x,y+9),(x-8,y),(x,y-9)],'#776d64',2)
    # Independently authored front arch wedge masonry with a thicker raised
    # keystone. Subtle stone pigment variations remain when lighting changes.
    edges=list(range(0,180,15))+[180]
    for i,(a,b) in enumerate(zip(edges,edges[1:])):
        poly=arc(a,b,OUTER,14)+arc(b,a,INNER,12)
        shape(poly,STONE[i%len(STONE)],True,3.5)
        mid=(a+b)/2
        outer_in=(OUTER[0]-8,OUTER[1]-8)
        inner_out=(INNER[0]+9,INNER[1]+9)
        # explicit outer bevel, cut-face shadow and thin reflected inner lip
        outer_band=arc(a+1,b-1,outer_in,12)+arc(b-1,a+1,(OUTER[0]-20,OUTER[1]-20),12)
        mask(key,outer_band,235 if mid>=75 else 115)
        mask(key_revised,outer_band,235 if mid<=105 else 80)
        inner_band=arc(a+1,b-1,inner_out,12)+arc(b-1,a+1,(INNER[0]+26,INNER[1]+26),12)
        mask(shadow,inner_band,205)
        mask(rim,arc(a+1,b-1,(INNER[0]+4,INNER[1]+4),12)+arc(b-1,a+1,(INNER[0]+8,INNER[1]+8),12),160)
        # shadow on one side of the cut block follows actual wedge geometry
        side=arc(a+1,a+4,outer_in,5)+arc(a+4,a+1,inner_out,5)
        mask(shadow,side,167)
        face=arc(a+5,b-2,(OUTER[0]-25,OUTER[1]-25),12)+arc(b-2,a+5,(INNER[0]+32,INNER[1]+32),12)
        mask(key,face,128 if mid>=60 else 35)
        mask(key_revised,face,148 if mid<=95 else 50)
        specks(poly,26)
        if i in (1,3,8,10):
            q=point(mid,(266,298))
            line([(q[0]-8,q[1]-14),(q[0]-5,q[1]-3),(q[0]+5,q[1]+4),(q[0]+3,q[1]+11)],'#6b5e58',1.4)
    # Raised brass astronomical keystone plaque, mounted over the highest
    # stones. Asymmetric accent and engraved cardinal star, no borrowed design.
    plaque=[(452,338),(500,314),(548,338),(539,419),(500,444),(461,419)]
    shape(plaque,'#a79375',True,4)
    inset=[(465,346),(500,329),(535,346),(530,411),(500,429),(470,411)]
    shape(inset,'#657b77',True,3)
    mask(shadow,[(505,333),(535,346),(530,411),(500,429),(506,393)],165)
    mask(key,[(465,346),(500,329),(500,412),(470,411)],170)
    mask(key_revised,[(500,329),(535,346),(530,411),(500,429)],210)
    star=[(500,345),(507,369),(525,378),(507,383),(500,413),(493,383),(475,378),(493,369)]
    shape(star,'#d2b57c',True,2.5)
    mask(rim,star,220)
    # Stone bases and stepped threshold with explicit perspective depth.
    for x0,x1 in ((154,310),(690,846)):
        top=[(x0,1129),(x1,1129),(x1+25,1151),(x0-25,1151)]
        shape(top,'#cbb9a5',True,3);mask(key,top,195);mask(key_revised,top,120)
        front=[(x0-25,1151),(x1+25,1151),(x1+25,1190),(x0-25,1190)]
        shape(front,'#a89281',True,3);mask(shadow,front,145)
        specks(front,17)
    for i,(l,r,y0,y1) in enumerate(((121,879,1190,1220),(95,905,1220,1262),(66,934,1262,1315))):
        top=[(l,y0),(r,y0),(r-20,y0-13),(l+20,y0-13)]
        shape(top,'#c7b5a0',True,3);mask(key,top,196);mask(key_revised,top,80)
        front=[(l,y0),(r,y0),(r,y1),(l,y1)]
        shape(front,['#ad9886','#a59080','#95867c'][i],True,3.5)
        mask(shadow,front,175+i*18)
        # Right side of threshold is thicker; chipped masonry and seam.
        for frac in (.29,.63):
            x=l+(r-l)*frac
            line([(x,y0+2),(x-3,y1-4)],'#71645e',2)
        specks(front,35)
    # Organic original mountain grass/ivy silhouettes and leaf volumes. This
    # gives a less sterile architectural cel without procedural copied texture.
    vines=[[(165,1162),(189,1114),(164,1057),(186,1008),(177,958)],
           [(865,1171),(848,1110),(878,1059),(862,1010)],
           [(129,1260),(113,1220),(137,1184)]]
    for j,pts in enumerate(vines):
        d.stroke(base,pts,'#52675d',7);line(pts,'#344d46',2.7)
        for k,(x,y) in enumerate(pts[1:]):
            for sign in (-1,1):
                leaf=curve((x,y), (x+sign*13,y-34,x+sign*38,y-36,x+sign*42,y-18),
                           (x+sign*35,y+2,x+sign*10,y+6,x,y))
                shape(leaf,'#87967a' if (k+j)%2 else '#6a806d',True,1.8)
                mask(key,leaf,78);mask(key_revised,leaf,118);mask(shadow,[(x,y),(x+sign*29,y-12),(x+sign*33,y-6),(x,y)],120)
                line([(x,y),(x+sign*29,y-16)],'#52665a',1.3)
    # Deliberate narrow reflected edge on left outer silhouette and brass
    # plaque; later palette can make this warm daylight/cool moon rim.
    mask(rim,arc(95,176,(OUTER[0]-3,OUTER[1]-3),30)+arc(176,95,(OUTER[0]-7,OUTER[1]-7),30),150)
    mask(rim,[(180,700),(185,700),(185,1118),(180,1118)],130)
    d.save(base,out/'base.png');d.save(ink,out/'ink.png')
    for name,im in (('shadow',shadow),('key',key),('rim',rim),('key-revised',key_revised)):
        d.finish(im).getchannel('A').save(out/f'{name}.png')
    return out


def generate(output,ss=2):
    out=Path(output);out.mkdir()
    src=make_art(out/'source',ss)
    first={'version':1,'base':'base.png','ink':'ink.png',
           'expect_base_sha256':_sha(src/'base.png'),'expect_ink_sha256':_sha(src/'ink.png'),
           'lights':[
               {'id':'shadow','mask':'shadow.png','channel':'gray','mode':'multiply','color':[132,117,137],'strength':186},
               {'id':'key','mask':'key.png','channel':'gray','mode':'tint','color':[255,214,149],'strength':132},
               {'id':'rim','mask':'rim.png','channel':'gray','mode':'screen','color':[249,192,115],'strength':143}
           ]}
    for l in first['lights']:l['expect_mask_sha256']=_sha(src/l['mask'])
    (src/'day.json').write_bytes(_canonical(first))
    day=shade(src/'day.json',out/'day')
    # Actual editable mask handoff by importing the visible/hidden layered
    # OpenRaster. Round-trip the intended mask alpha, while the ink stays
    # exactly intact and visible resolved artwork is identical.
    import_ora(out/'day'/'artwork.ora',out/'day-import')
    import_layers=json.loads((out/'day-import'/'layers.json').read_text())['layers']
    for row, rec in zip(first['lights'],day['lights']):
        layer=next(x for x in import_layers if x['name']==f"Edit mask: {row['id']} (hidden)")
        assert not layer['visible']
        alpha=Image.open(out/'day-import'/layer['asset']).getchannel('A')
        assert hashlib.sha256(alpha.tobytes()).hexdigest()==rec['coverage_sha256']
        alpha.save(src/f"ora-{row['id']}.png")
    assert Image.open(out/'day-import'/'merged.png').convert('RGBA').tobytes()==Image.open(out/'day'/'merged.png').convert('RGBA').tobytes()
    # In a fresh copy of the generated ORA replace only the hidden key mask
    # with the independently drawn right-directed coverage. A desktop artist
    # can do the same layer edit. The visible old bake remains unchanged
    # until the explicit re-bake, and all other ORA members are byte exact.
    with zipfile.ZipFile(out/'day'/'artwork.ora') as original:
        stack=ET.fromstring(original.read('stack.xml'))
        member=next(n.attrib['src'] for n in stack.find('stack') if n.attrib['name']=='Edit mask: key (hidden)')
        edited=Image.new('RGBA',SIZE,(255,255,255,255))
        edited.putalpha(Image.open(src/'key-revised.png').convert('L'))
        buffer=io.BytesIO();edited.save(buffer,format='PNG')
        with zipfile.ZipFile(out/'artist-edited.ora','x',allowZip64=False) as z:
            for info in original.infolist():
                z.writestr(info,buffer.getvalue() if info.filename==member else original.read(info.filename))
    with zipfile.ZipFile(out/'day'/'artwork.ora') as source, zipfile.ZipFile(out/'artist-edited.ora') as edited:
        assert source.namelist()==edited.namelist()
        assert [n for n in source.namelist() if source.read(n)!=edited.read(n)]==[member]
    import_ora(out/'artist-edited.ora',out/'edited-import')
    edit_layers=json.loads((out/'edited-import'/'layers.json').read_text())['layers']
    assert Image.open(out/'edited-import'/'merged.png').convert('RGBA').tobytes()==Image.open(out/'day'/'merged.png').convert('RGBA').tobytes()
    for row, rec in zip(first['lights'],day['lights']):
        layer=next(x for x in edit_layers if x['name']==f"Edit mask: {row['id']} (hidden)")
        assert not layer['visible']
        alpha=Image.open(out/'edited-import'/layer['asset']).getchannel('A')
        if row['id']=='key':
            assert alpha.tobytes()==Image.open(src/'key-revised.png').convert('L').tobytes()
        else:
            assert hashlib.sha256(alpha.tobytes()).hexdigest()==rec['coverage_sha256']
        alpha.save(src/f"edited-{row['id']}.png")
    revised=json.loads(json.dumps(first))
    changes=[('edited-shadow.png',[74,89,137],218),('edited-key.png',[104,171,225],166),('edited-rim.png',[130,215,250],171)]
    for l, rec, (name,color,strength) in zip(revised['lights'],day['lights'],changes):
        l.update(mask=name,color=color,strength=strength,expect_mask_sha256=_sha(src/name))
        if l['id']!='key':l['expect_coverage_sha256']=rec['coverage_sha256']
    (src/'moon.json').write_bytes(_canonical(revised))
    moon=shade(src/'moon.json',out/'moon')
    import_ora(out/'moon'/'artwork.ora',out/'moon-import')
    im0=Image.open(out/'day'/'baseline.png').convert('RGBA')
    im1=Image.open(out/'day'/'merged.png').convert('RGBA')
    im2=Image.open(out/'moon'/'merged.png').convert('RGBA')
    assert im0.getchannel('A').tobytes()==im1.getchannel('A').tobytes()==im2.getchannel('A').tobytes()
    assert Image.open(out/'moon-import'/'merged.png').convert('RGBA').tobytes()==im2.tobytes()
    assert all(_sha(src/name)==_sha(out/'day'/('source-'+name))==_sha(out/'moon'/('source-'+name)) for name in ('base.png','ink.png'))
    canvas=Image.new('RGB',(1260,550),'#e8e4da');draw=ImageDraw.Draw(canvas)
    for i,(im,label) in enumerate(zip([im0,im1,im2],['Original base + ink','Day: warm left key','Moon: revised cool right key'])):
        im=im.crop((45,230,1025,1335));im.thumbnail((400,665),Image.Resampling.LANCZOS)
        preview=Image.new('RGBA',im.size,'#d9d4ca');preview.alpha_composite(im)
        canvas.paste(preview.convert('RGB'),(i*420+(420-im.width)//2,45))
        draw.text((i*420+20,20),label,fill='#26313d')
    draw.text((20,525),'Same original ink and silhouette; separately authored lighting masks. Actual native rasters.',fill='#26313d')
    canvas.save(out/'artist-review.png')
    detail=Image.new('RGB',(1260,470),'#e8e4da');dd=ImageDraw.Draw(detail)
    for i,(im,label) in enumerate(zip([im0,im1,im2],['Base stone and incisions','Warm key and cast shade','Revised moon key'])):
        crop=im.crop((250,260,790,810));crop.thumbnail((402,410),Image.Resampling.LANCZOS)
        bg=Image.new('RGBA',crop.size,'#d9d4ca');bg.alpha_composite(crop)
        detail.paste(bg.convert('RGB'),(i*420+(420-crop.width)//2,40))
        dd.text((i*420+20,18),label,fill='#26313d')
    detail.save(out/'detail-review.png')
    r={'canvas':list(SIZE),'day_changed_pixels':day['changed_pixels'],'moon_changed_pixels':moon['changed_pixels'],
       'same_exact_alpha':True,'ora_roundtrip_exact':True,'day_mask_roundtrip_exact':True,
       'same_shadow_and_rim_mask_coverage':day['lights'][0]['coverage_sha256']==moon['lights'][0]['coverage_sha256'] and day['lights'][2]['coverage_sha256']==moon['lights'][2]['coverage_sha256'],
       'changed_key_coverage':day['lights'][1]['coverage_sha256']!=moon['lights'][1]['coverage_sha256'],
       'edited_ora_members_changed':1,'detail_review_sha256':_sha(out/'detail-review.png'),
       'base_sha256':_sha(src/'base.png'),'ink_sha256':_sha(src/'ink.png'),
       'review_sha256':_sha(out/'artist-review.png'),
       'day_report_sha256':_sha(out/'day'/'lighting-report.json'),'moon_report_sha256':_sha(out/'moon'/'lighting-report.json')}
    (out/'demo-report.json').write_bytes(_canonical(r))
    return r


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--supersampling',type=int,default=2)
    a=parser.parse_args()
    print(json.dumps(generate(a.output,a.supersampling),indent=2))


if __name__=='__main__':main()
