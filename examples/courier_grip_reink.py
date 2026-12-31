"""Original courier macro pinch: independently drawn fingers and editable cel light."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw, ImageChops, ImageFilter
from anime_engine.core import Scene
from anime_engine.rig import point
from anime_engine.native_ink import NativeInk
from anime_engine.cel_light import shade
from anime_engine.ora import import_ora
from anime_engine.project_bundle import _target, _rename_noreplace
from anime_engine.project_history import _canonical
from anime_engine.registered_ora import _snapshot, _read
from examples.registration_portrait_demo import curve as C
from examples import courier_signal_insert as prior

SIZE=(1080,1920)
GRIP=prior.GRIP
WRIST=prior.WRIST
CENTER=prior.CENTER
CHANGED={'hand-art','sleeve-art','insert-light'}
INK='#694c49'
CREASE='#986759'


def sha(b):return hashlib.sha256(b).hexdigest()
def fsha(p):return sha(Path(p).read_bytes())


def create_hand(out,ss=2):
    """Independent native dorsal pinch form, not resized or traced pixels."""
    out=Path(out);out.mkdir()
    d=NativeInk(*SIZE,supersample=ss)
    base=d.canvas();ink=d.canvas();shadow=d.canvas();key=d.canvas();rim=d.canvas();reflection=d.canvas()
    def poly(im,p,c):d.shape(im,p,c)
    def mask(im,p,a=255):poly(im,p,(255,255,255,a))
    def line(im,p,c,w=2.5):d.stroke(im,p,c,w)
    def tapered(p,c,w0=3,w1=.8):
        for i,(a,b) in enumerate(zip(p,p[1:])):
            line(ink,[a,b],c,w0+(w1-w0)*i/max(1,len(p)-2))
    def form(path,color):
        poly(base,path,color)
        # Each near finger physically occludes old details in its own shape.
        for im in (ink,shadow,key,rim,reflection):poly(im,path,(0,0,0,0))
    def nail(path,cuticle,shine):
        poly(base,path,'#d7a596')
        line(ink,path+[path[0]],'#9a6c67',1.6)
        tapered(cuticle,'#996659',2.6,.8)
        tapered(shine,'#f0ceba',2.1,.65)
    # Dorsal palm and wrist, tapered to exact original cuff anchor.
    palm=C((774,742),(823,724,869,743,909,783),(950,825,970,875,962,923),
           (957,965,932,1000,896,1008),(862,1019,830,998,811,975),
           (775,944,739,897,715,862),(699,834,718,772,774,742))
    form(palm,'#c89478')
    mask(shadow,C((715,836),(750,867,777,909,819,943),(847,969,867,985,899,991),
                  (883,1008,860,1008,836,987),(802,957,763,901,726,864),(715,854,713,846,715,836)),205)
    mask(key,C((786,764),(826,749,871,769,903,798),(921,819,931,849,933,887),
               (913,876,891,854,864,834),(832,814,807,790,786,764)),146)
    mask(rim,C((922,844),(946,872,951,907,943,934),(936,958,919,979,897,990),
               (910,966,926,943,930,918),(940,892,932,866,922,844)),160)
    # Softly separated dorsal tendons converging into the wrist, not four
    # disconnected decorative stripes. The darker fold plane is under thumb.
    for path in (
        C((799,804),(821,824,837,864,853,901),(858,918,869,935,886,950)),
        C((852,817),(868,842,882,878,892,909),(898,929,906,940,920,950))):
        tapered(path,'#b78470',3.4,.9)
    tapered(C((821,947),(842,962,863,975,891,978)),'#8c6055',3.8,1.0)
    tapered(C((843,968),(866,982,885,986,901,981)),'#a97060',2.4,.7)
    # Pinky folded toward palm; curved proximal knuckle above the
    # foreshortened small nail. This is a bent finger rather than a
    # parallel upright fingertip.
    pinky=C((880,852),(888,829,890,802,906,789),(923,777,941,793,947,814),
            (953,836,944,855,931,878),(921,896,905,901,892,889),
            (880,876,877,862,880,852))
    form(pinky,'#c89276')
    mask(shadow,C((888,825),(901,836,918,839,936,831),(934,855,923,878,907,887),
                  (892,885,884,871,884,856),(884,842,885,831,888,825)),164)
    mask(key,C((906,791),(920,784,933,797,939,810),(944,823,937,833,932,838),
               (927,824,917,811,906,806),(901,800,903,795,906,791)),140)
    tapered(C((890,807),(886,827,887,849,898,866)),'#84574e',3.7,.9)
    tapered(C((905,817),(916,811,929,811,936,819)),CREASE,3.3,.8)
    pad=C((900,823),(908,811,925,813,935,825),(944,839,937,853,924,859),
          (910,861,898,853,896,841),(895,834,896,828,900,823))
    poly(base,pad,'#d2a085')
    mask(shadow,C((897,839),(903,848,915,850,927,848),(934,848,936,846,938,843),
                  (936,853,927,859,915,858),(902,856,897,847,897,839)),148)
    tapered(C((900,823),(895,830,897,843,905,849)),'#916356',2.8,.8)
    nail(C((908,824),(916,820,925,822,929,829),(934,837,929,844,921,845),
           (912,846,905,840,905,832),(905,828,907,825,908,824)),
         C((906,835),(908,843,917,847,926,841)),
         C((910,827),(916,824,922,826,925,831)))
    # Ring finger flexed. Its distinct knuckle and distal pad emerge at
    # two different heights, showing depth and a shorter curl.
    ring=C((820,789),(813,763,815,737,828,717),(841,700,861,700,875,715),
           (888,731,891,753,887,775),(884,804,869,830,851,835),
           (832,834,822,815,820,789))
    form(ring,'#d2a080')
    mask(shadow,C((821,752),(832,768,853,778,874,768),(872,790,863,817,849,825),
                  (833,822,827,802,824,781),(821,769,820,760,821,752)),187)
    mask(key,C((839,710),(853,705,868,715,876,730),(880,742,882,750,879,760),
               (867,748,851,736,836,732),(832,725,835,715,839,710)),154)
    tapered(C((821,739),(815,758,825,792,840,807)), '#80574d',4.2,.9)
    tapered(C((834,745),(847,737,863,739,875,749)),CREASE,3.5,.85)
    tapered(C((839,785),(850,790,863,786,874,777)),'#b17f6a',2.4,.7)
    pad=C((829,752),(838,738,858,739,871,750),(885,763,877,781,863,790),
          (848,797,831,786,827,773),(824,765,825,757,829,752))
    poly(base,pad,'#d7a485')
    mask(shadow,C((828,773),(839,784,851,785,865,781),(872,779,875,775,878,771),
                  (876,782,868,790,854,791),(842,790,831,783,828,773)),147)
    tapered(C((829,752),(823,762,826,775,837,781)),'#916356',3.1,.8)
    nail(C((837,752),(846,746,856,748,863,756),(872,764,867,774,859,777),
           (848,780,836,774,833,765),(831,760,833,755,837,752)),
         C((834,765),(838,774,849,779,859,775)),
         C((840,754),(847,750,856,751,861,756)))
    # Middle is curled farther than the previous parallel digit: strong
    # foreshortened distal nail below the higher proximal knuckle.
    middle=C((750,753),(738,730,733,699,743,676),(752,657,774,655,788,673),
             (802,692,806,714,807,735),(809,757,802,782,784,793),
             (765,800,755,779,750,753))
    form(middle,'#d3a080')
    mask(shadow,C((741,708),(753,730,771,738,793,731),(794,752,790,777,781,783),
                  (768,785,757,765,752,745),(746,730,743,720,741,708)),168)
    mask(key,C((754,666),(769,660,785,674,792,691),(797,703,799,714,797,725),
               (784,706,769,694,753,689),(746,681,750,670,754,666)),178)
    tapered(C((739,693),(733,714,746,743,757,757)),'#83594f',4.3,1.1)
    tapered(C((750,705),(763,695,779,695,793,706)),CREASE,3.7,.9)
    tapered(C((759,759),(771,765,783,761,792,752)),'#ad7967',2.2,.7)
    pad=C((746,712),(755,697,773,697,787,710),(800,724,797,745,782,754),
          (768,764,750,754,744,740),(740,729,741,718,746,712))
    poly(base,pad,'#d9a687')
    mask(shadow,C((745,739),(756,750,769,752,783,747),(791,742,795,738,797,734),
                  (796,746,787,754,774,758),(761,758,749,750,745,739)),144)
    tapered(C((746,712),(740,722,742,737,752,746)),'#906256',3.2,.85)
    nail(C((753,713),(762,707,773,710,780,717),(788,725,785,736,777,740),
           (767,744,755,737,751,729),(749,722,750,716,753,713)),
         C((752,728),(756,737,766,743,777,739)),
         C((756,715),(762,711,772,712,777,718)))
    # Index curls toward the brass loop. Short proximal separation ends
    # naturally in the palm and the opposed thumb crosses in front.
    index=C((708,759),(685,742,662,722,646,702),(629,684,615,667,619,652),
            (622,635,640,625,657,631),(675,636,689,654,698,672),
            (712,699,725,720,736,740),(746,762,742,785,725,791),
            (714,788,707,775,708,759))
    form(index,'#d5a485')
    mask(shadow,C((632,672),(645,687,660,701,677,708),(698,719,716,744,722,765),
                  (705,762,685,746,668,729),(647,710,632,693,632,672)),180)
    mask(key,C((632,639),(646,632,664,642,677,660),(691,679,695,698,704,712),
               (686,701,673,686,661,669),(648,654,638,646,632,639)),192)
    tapered(C((693,681),(704,703,714,723,725,737)),'#845b50',4.9,1.0)
    tapered(C((667,695),(675,700,685,699,692,695)),CREASE,3.3,.8)
    nail(C((633,640),(646,634,659,641,670,653),(678,665,677,675,667,679),
           (653,680,642,670,635,659),(630,650,630,644,633,640)),
         C((635,659),(644,672,656,680,668,675)),
         C((637,644),(646,639,655,644,662,651)))
    # Distinct opposed thumb pad overlaps index at exact [660,692] handle
    # pin. The thumb's broad base leads to wrist, not a fifth parallel digit.
    thumb=C((806,916),(773,902,744,879,718,846),(694,815,679,785,653,764),
            (638,751,623,737,621,720),(620,701,631,686,647,679),
            (665,675,680,685,687,703),(695,726,704,738,730,758),
            (764,782,790,818,809,853),(832,889,831,909,806,916))
    form(thumb,'#d1a082')
    mask(shadow,C((625,718),(638,740,650,751,670,770),(698,795,715,831,744,860),
                  (769,883,790,899,810,906),(802,918,786,906,768,894),
                  (732,870,704,831,676,795),(650,766,627,746,625,718)),200)
    mask(key,C((642,684),(659,679,675,689,683,705),(693,725,708,740,729,755),
               (751,772,770,798,784,825),(759,808,738,786,714,766),
               (691,747,671,725,650,714),(639,707,634,693,642,684)),188)
    mask(rim,C((627,699),(632,687,645,679,656,681),(668,684,678,690,684,705),
               (672,698,658,695,647,698),(637,701,633,710,629,715),(626,710,625,703,627,699)),142)
    tapered(C((687,707),(694,724,709,744,732,761),(758,781,777,807,790,836)),
            '#9b705e',4.5,1)
    tapered(C((650,746),(666,749,679,759,685,772)),'#8a5c50',3.6,.8)
    tapered(C((688,789),(698,797,705,809,714,821)),CREASE,3.3,.8)
    tapered(C((751,875),(772,893,794,904,810,906)),'#8b5d51',4.2,1.0)
    nail(C((640,688),(649,682,662,687,671,698),(679,711,675,724,663,729),
           (651,733,640,727,635,716),(628,704,632,694,640,688)),
         C((635,715),(641,727,652,733,663,726)),
         C((642,691),(650,687,658,691,664,698)))
    # Original authored light mask for a warm signal reflection. Kept
    # interior so runtime overlay cannot increase hand silhouette alpha.
    mask(reflection,C((623,694),(639,681,660,690,677,712),(690,734,705,752,727,769),
        (714,774,698,769,686,760),(668,742,654,725,638,716),(629,710,624,702,623,694)),195)
    mask(reflection,C((640,650),(650,643,664,650,677,665),(684,675,691,687,695,699),
         (682,691,666,679,656,670),(647,663,643,655,640,650)),145)
    mask(reflection,C((748,713),(760,701,776,708,786,720),(793,731,789,742,779,746),
         (768,742,758,732,750,722),(747,718,747,715,748,713)),84)
    # Native contour generated from *authored union* and manually varying
    # local lines. Thin interior dark edge leaves the true silhouette intact.
    high_alpha=base.getchannel('A')
    edge=ImageChops.subtract(high_alpha,high_alpha.filter(ImageFilter.MinFilter(2*max(1,round(3.2*ss))+1)))
    contour=Image.new('RGBA',base.size,(79,58,58,0));contour.putalpha(edge)
    ink.alpha_composite(contour)
    nbase=d.finish(base);nink=d.finish(ink)
    nink.putalpha(ImageChops.multiply(nink.getchannel('A'),nbase.getchannel('A')))
    nbase.save(out/'hand-base.png');nink.save(out/'hand-ink.png')
    for name,im in (('shadow',shadow),('key',key),('rim',rim),('reflection',reflection)):
        d.finish(im).getchannel('A').save(out/f'hand-{name}.png')
    recipe={'version':1,'base':'hand-base.png','ink':'hand-ink.png','lights':[
      {'id':'shadow','mask':'hand-shadow.png','channel':'gray','mode':'multiply','color':[149,116,120],'strength':135},
      {'id':'key','mask':'hand-key.png','channel':'gray','mode':'tint','color':[246,200,157],'strength':143},
      {'id':'rim','mask':'hand-rim.png','channel':'gray','mode':'screen','color':[226,158,108],'strength':103},
    ]}
    recipe['expect_base_sha256']=fsha(out/'hand-base.png');recipe['expect_ink_sha256']=fsha(out/'hand-ink.png')
    for l in recipe['lights']:l['expect_mask_sha256']=fsha(out/l['mask'])
    (out/'hand-grade.json').write_bytes(_canonical(recipe))
    return out


def refine_sleeve(old,out,ss):
    """Repaint original oversized cuff pigment detail, exact source alpha."""
    old=old.convert('RGBA')
    if old.size!=(1800,2200):raise ValueError('original oversize sleeve registration differs')
    d=NativeInk(*old.size,supersample=ss);paint=d.canvas()
    def line(p,c,w):d.stroke(paint,p,c,w)
    # Soft fabric grain and seam on cuff; angled stitching follows prior
    # original sleeve geometry and leaves exact registered wrist intact.
    line(C((785,905),(824,876,885,867,940,892)),'#294650',5.2)
    line(C((786,913),(828,884,883,881,939,902)),'#a0b7ac',2.6)
    for i in range(12):
        t=i/11;x=794+137*t;y=907-31*math.sin(math.pi*t)
        line([(x,y),(x+8,y-4)],'#c1c6a6',1.8)
    line(C((804,974),(841,1005,884,1008,929,985)),'#82a09b',2.8)
    for i in range(11):
        t=i/10;x=813+107*t;y=987+15*math.sin(math.pi*t)
        line([(x,y),(x+5,y+2)],'#a2b3a9',1.6)
    # Fine twill and branching folds near the visible cuff, variable length
    # and direction rather than a repeating grid on the skin.
    for path,c,width in (
       (C((844,832),(862,796,891,752,914,724)),'#91aaa0',3),
       (C((858,837),(881,791,912,746,943,713)),'#315763',2.1),
       (C((933,817),(972,787,1007,739,1038,691)),'#79a099',3.0),
       (C((944,827),(986,792,1020,741,1054,691)),'#294d5c',3.8),
       (C((1017,694),(1051,665,1089,609,1123,575)),'#7f9f97',2.3)):
        line(path,c,width)
    for x,y in [(956,779),(973,757),(989,735),(1005,713),(1024,691),(1041,668)]:
        line([(x,y),(x+13,y-8)],'#557a7d',1.2)
    # Replace button pigment with restrained brass bevel and slot.
    d.oval(paint,(904,948,926,970),'#9b886a','#3e5555',2.5)
    d.oval(paint,(908,951,922,966),'#bfac82','#796d58',1.4)
    line([(911,958),(920,959)],'#564f47',2.2)
    done=d.finish(paint);alpha=old.getchannel('A')
    done.putalpha(ImageChops.multiply(done.getchannel('A'),alpha))
    outim=old.copy();outim.alpha_composite(done);outim.putalpha(alpha)
    done.save(out/'sleeve-detail.png')
    outim.save(out/'sleeve-refined.png')
    return outim


def review(old,new,out,frames,unchanged_drawables):
    sheet=Image.new('RGB',(len(frames)*270,2*504),'#e5e1da');dr=ImageDraw.Draw(sheet)
    detail=Image.new('RGB',(len(frames)*330,2*342),'#e5e1da');dd=ImageDraw.Draw(detail)
    results=[]
    for i,f in enumerate(frames):
        a=old.frame(f);b=new.frame(f)
        for j,im in enumerate((a,b)):
            thumb=im.copy();thumb.thumbnail((270,480),Image.Resampling.LANCZOS)
            sheet.paste(thumb.convert('RGB'),(i*270,j*504));dr.text((i*270+8,j*504+484),('Old' if j==0 else 'New')+f' frame {f}',fill='#26333b')
            crop=im.crop((480,545,1050,1125));crop.thumbnail((330,330),Image.Resampling.LANCZOS)
            detail.paste(crop.convert('RGB'),(i*330,j*342));dd.text((i*330+7,j*342+328),('Prior' if j==0 else 'Refined')+f' {f}',fill='#26333b')
        oa=old.frame(f,layer_ids=unchanged_drawables,transparent=True)
        na=new.frame(f,layer_ids=unchanged_drawables,transparent=True)
        if oa.tobytes()!=na.tobytes():raise ValueError('unrelated actual layer pixels changed')
        delta=ImageChops.difference(a.convert('RGB'),b.convert('RGB'))
        delta=ImageChops.lighter(ImageChops.lighter(delta.getchannel('R'),delta.getchannel('G')),delta.getchannel('B'))
        results.append({'frame':f,'changed_pixels':sum(delta.histogram()[1:]),'changed_bbox':list(delta.getbbox()),'unchanged_pass_sha256':sha(oa.tobytes())})
    sheet.save(out/'hand-before-after.png');detail.save(out/'hand-detail-review.png')
    return results


def build(source,out,ss=2):
    p,doc,size,blobs=_snapshot(source)
    if size!=SIZE or doc['canvas']['fps']!=24 or not 1<=doc['canvas']['duration']<=2:
        raise ValueError('requires original registered 1080x1920 courier macro shot')
    oldrows={r['id']:r for r in doc['layers']}
    for ident,asset in (('hand-art','insert-hand-art.png'),('sleeve-art','insert-sleeve-art.png'),('insert-light','insert-light.png'),('capsule-art','insert-capsule-art.png')):
        if oldrows.get(ident,{}).get('asset')!=asset:raise ValueError('original macro layer registration differs')
    if oldrows['right-hand'].get('pivot')!=list(WRIST) or oldrows['capsule-control'].get('pivot')!=list(CENTER) or oldrows['capsule-control'].get('parent')!='right-hand':
        raise ValueError('original wrist/capsule control registration differs')
    if any(oldrows[i].get('parent')!='right-hand' for i in CHANGED):
        raise ValueError('original hand-relative layers differ')
    target=_target(out,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.grip-reink-') as td:
        stage=Path(td)/'scene';stage.mkdir()
        for name,data in blobs.items():
            dst=stage/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
        art=stage/'hand-art-source';art.mkdir()
        hand=create_hand(art/'native',ss)
        hand_report=shade(hand/'hand-grade.json',art/'grade')
        finished=Image.open(art/'grade'/'merged.png').convert('RGBA')
        # Actual artist ORA handoff: hidden original base and each named
        # shadow/key/rim mask remain independently editable. The resolved
        # visible pigment and ink round-trip with exact composite bytes.
        import_ora(art/'grade'/'artwork.ora',art/'grade-import')
        imported=json.loads((art/'grade-import'/'layers.json').read_text())['layers']
        if Image.open(art/'grade-import'/'merged.png').convert('RGBA').tobytes()!=finished.tobytes():
            raise ValueError('actual hand ORA visible composite changed')
        mask_checks={}
        for row in hand_report['lights']:
            ident=row['id']
            found=next(l for l in imported if l['name']==f'Edit mask: {ident} (hidden)')
            m=Image.open(art/'grade-import'/found['asset']).getchannel('A')
            mask_checks[ident]=not found['visible'] and sha(m.tobytes())==row['coverage_sha256']
        if not all(mask_checks.values()):raise ValueError('actual hand ORA mask coverage changed')
        oldhand=Image.open(stage/'insert-hand-art.png').convert('RGBA')
        old_sleeve=Image.open(stage/'insert-sleeve-art.png').convert('RGBA')
        capsule=Image.open(stage/'insert-capsule-art.png').convert('RGBA')
        refined=refine_sleeve(old_sleeve,art,ss)
        finished.save(stage/'insert-hand-refined.png')
        (stage/'insert-sleeve-refined.png').write_bytes((art/'sleeve-refined.png').read_bytes())
        alpha=finished.getchannel('A');olda=oldhand.getchannel('A')
        # Only fully covered interior hand pixels receive the animated
        # reflection (eroded by six pixels and excluding authored ink).
        opaque=alpha.point([0]*255+[255]).filter(ImageFilter.MinFilter(13))
        mask=Image.open(hand/'hand-reflection.png').convert('L')
        ink=Image.open(hand/'hand-ink.png').getchannel('A')
        lighta=ImageChops.multiply(ImageChops.multiply(mask,opaque),ImageChops.invert(ink)).point(lambda v:round(v*.66))
        light=Image.new('RGBA',SIZE,(255,211,143,0));light.putalpha(lighta)
        light.save(stage/'insert-light-refined.png')
        # Intentional redesigned silhouette but original exact solid pins.
        pins={'old-hand-grip':olda.getpixel(GRIP),'new-hand-grip':alpha.getpixel(GRIP),
              'old-hand-wrist':olda.getpixel(WRIST),'new-hand-wrist':alpha.getpixel(WRIST),
              'capsule-grip':capsule.getchannel('A').getpixel(GRIP),
              'old-sleeve-wrist':old_sleeve.getchannel('A').getpixel(WRIST),
              'new-sleeve-wrist':refined.getchannel('A').getpixel(WRIST)}
        if min(pins.values())<250 or refined.getchannel('A').tobytes()!=old_sleeve.getchannel('A').tobytes():
            raise ValueError('original grip/cuff support pin or silhouette differs')
        b0=olda.point(lambda a:255 if a>=128 else 0);b1=alpha.point(lambda a:255 if a>=128 else 0)
        inter=sum(ImageChops.darker(b0,b1).histogram()[255:])
        union=sum(ImageChops.lighter(b0,b1).histogram()[255:])
        if not inter or inter/union<.55:raise ValueError('new hand silhouette excessively diverges from registered pose')
        if ImageChops.multiply(lighta,ImageChops.invert(opaque)).getbbox():
            raise ValueError('reflected light extends beyond full hand interior')
        doc2=copy.deepcopy(doc);rows={r['id']:r for r in doc2['layers']}
        for ident,name in (('hand-art','insert-hand-refined.png'),('sleeve-art','insert-sleeve-refined.png'),('insert-light','insert-light-refined.png')):
            rows[ident]['asset']=name
        (stage/'refined-grip-scene.json').write_bytes(_canonical(doc2))
        old=Scene(stage/p.name);new=Scene(stage/'refined-grip-scene.json')
        frames=int(round(new.duration*24))
        (stage/'project.json').write_bytes(_canonical({'version':1,'canvas':{'width':1080,'height':1920,'fps':24},
            'shots':[{'id':'grip-detail','scene':'refined-grip-scene.json','start':0,'end':frames}]}))
        from anime_engine.timeline import Project
        Project(stage/'project.json')
        sample=sorted(set((0,frames//3,2*frames//3,frames-1)))
        exact=0;gap=0.
        for f in range(frames+1):
            t=f/24;ow,oa=old.world_matrices(t);nw,na=new.world_matrices(t)
            for ident in oldrows:
                if ow[ident]!=nw[ident] or oa[ident]!=na[ident]:raise ValueError('original shot control changed')
                exact+=1
            gap=max(gap,math.dist(point(nw['right-hand'],*GRIP),point(nw['capsule-control'],*GRIP)))
        if gap>1e-8:raise ValueError('original rigid grip mapping changed')
        pin_samples=[];alpha_same=[];sleeve_edge=[]
        # Native evaluated visible pin samples at actual shot transform.
        for f in sample:
            w=new.world_matrices(f/24)[0]
            grip=tuple(round(v) for v in point(w['right-hand'],*GRIP));wrist=tuple(round(v) for v in point(w['right-hand'],*WRIST))
            ha=new.frame(f,layer_ids=['hand-art'],transparent=True).getchannel('A')
            sa=new.frame(f,layer_ids=['sleeve-art'],transparent=True).getchannel('A')
            ca=new.frame(f,layer_ids=['capsule-art'],transparent=True).getchannel('A')
            lightpass=new.frame(f,layer_ids=['hand-art','insert-light'],transparent=True).getchannel('A')
            pin_samples.append({'frame':f,'grip':list(grip),'wrist':list(wrist),'hand_grip':ha.getpixel(grip),'capsule_grip':ca.getpixel(grip),'hand_wrist':ha.getpixel(wrist),'sleeve_wrist':sa.getpixel(wrist)})
            if min(pin_samples[-1][k] for k in ('hand_grip','capsule_grip','hand_wrist','sleeve_wrist'))<128:
                raise ValueError('actual evaluated grip/wrist alpha lost')
            alpha_same.append(ha.tobytes()==lightpass.tobytes())
            sleeve_edge.append(sa.crop((1079,0,1080,1920)).getextrema()[1])
        if not all(alpha_same):raise ValueError('animated reflected light changed hand silhouette')
        if min(sleeve_edge)<128:raise ValueError('visible sleeve no longer bleeds offscreen')
        unchanged=[i for i,v in oldrows.items() if i not in CHANGED and 'asset' in v]
        reviews=review(old,new,stage,sample,unchanged)
        if any(_read(p.parent,n)!=b or (stage/n).read_bytes()!=b for n,b in blobs.items()):raise ValueError('original source changed')
        r={'canvas':list(SIZE),'frames':frames,'source_files':len(blobs),'source_sha256':{n:sha(b) for n,b in sorted(blobs.items())},
           'same_control_checks':exact,'max_grip_mapping_gap_px':gap,'pins':pins,'actual_pin_samples':pin_samples,
           'mapping':{'scale':prior.SCALE,'offset':list(prior.OFFSET),'grip':list(GRIP),'wrist':list(WRIST),'center':list(CENTER)},
           'old_hand_alpha_sha256':sha(olda.tobytes()),'new_hand_alpha_sha256':sha(alpha.tobytes()),
           'hand_silhouette_iou':inter/union,'intentional_contour_revision':True,
           'old_hand_bbox':list(olda.getbbox()),'new_hand_bbox':list(alpha.getbbox()),
           'sleeve_alpha_exact':True,'cel_light_alpha_exact':hand_report['baseline_alpha_sha256']==hand_report['merged_alpha_sha256'],
           'actual_reflection_alpha_exact':alpha_same,'actual_sleeve_right_edge_alpha':sleeve_edge,
           'ora_roundtrip_exact':True,'ora_hidden_mask_coverage_exact':mask_checks,'review_frames':reviews,
           'hand_grade_report_sha256':fsha(art/'grade'/'lighting-report.json'),
           'review_sha256':fsha(stage/'hand-before-after.png'),'detail_sha256':fsha(stage/'hand-detail-review.png'),
           'scene_sha256':fsha(stage/'refined-grip-scene.json')}
        (stage/'grip-report.json').write_bytes(_canonical(r))
        _rename_noreplace(stage,target)
    return r


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('source',type=Path);parser.add_argument('out',type=Path);parser.add_argument('--supersampling',type=int,default=2)
    a=parser.parse_args();print(json.dumps(build(a.source,a.out,a.supersampling),indent=2))


if __name__=='__main__':main()
