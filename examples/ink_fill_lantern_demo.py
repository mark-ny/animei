"""Original native stained-glass lantern artwork and two explicit colorways."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageChops
from anime_engine.native_ink import NativeInk
from anime_engine.ink_fill import fill
from anime_engine.ora import import_ora
from anime_engine.project_history import _canonical
from examples.registration_portrait_demo import curve

def C(start, segments):
    return curve(start, *segments)

SIZE=(1080,1360)
INK='#25313c'
DETAIL='#4a4140'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create_source(out, ss=2):
    """Native explicit line recipe, no external artwork and no raster scaling."""
    d=NativeInk(*SIZE,supersample=ss)
    ink=d.canvas()
    m=d.canvas()
    white=(255,255,255,255)
    def outline(points, width=7, body=False):
        if body:
            d.shape(m, points, white)
        d.stroke(ink, points+[points[0]],INK,width)
    def line(points,width=5,color=DETAIL):
        d.stroke(ink,points,color,width)
    def oval(box,width=6,body=False):
        if body:
            d.oval(m,box,white)
        d.oval(ink,box,None,INK,width)
    # Ring with real aperture. Body silhouette and border are individual
    # vector paths, not opaque pixels behind a flattened illustration.
    oval((432,102,648,310),9,True)
    oval((469,139,611,273),7)
    d.oval(m,(469,139,611,273),(0,0,0,0))
    # Low crown and flared canopy; variable line width and embossed divisions.
    crown=[(470,306),(610,306),(635,342),(699,374),(745,411),(335,411),(381,374),(445,342)]
    outline(crown,8,True)
    line([(381,374),(445,342),(635,342),(699,374)],5)
    line([(453,342),(427,374),(393,411)],5)
    line([(627,342),(653,374),(687,411)],5)
    # Broad cap with inset rim.
    cap=[(335,411),(745,411),(774,442),(758,481),(322,481),(306,442)]
    outline(cap,9,True)
    line([(309,442),(771,442)],5)
    # Convex glass chamber. Closed arched silhouette and inset bezel.
    outer=C((322,481),[(282,514,267,558,268,624),(258,785,279,945,334,1042),
                       (379,1060,701,1060,746,1042),(801,945,822,785,812,624),
                       (813,558,798,514,758,481)])+[(322,481)]
    outline(outer,10,True)
    glass=C((372,508),[(327,551,310,601,314,672),(311,810,327,935,369,1014),
                        (408,1044,672,1044,711,1014),(753,935,769,810,766,672),
                        (770,601,753,551,708,508)])+[(372,508)]
    outline(glass,8)
    # Enclosed vertical rails and curved panes: straight divider meets the
    # center medallion precisely, so adjacent pane seed labels stay distinct.
    line([(540,508),(540,609)],7,INK)
    line([(540,871),(540,1037)],7,INK)
    oval((437,609,643,871),8)
    oval((460,638,620,842),5)
    # Engraved crescent shaped medallion interior. A single closed path
    # defines the moon and another separate region is the sky around it.
    moon=C((551,670),[(501,682,483,726,497,767),(511,809,558,819,587,789),
                      (545,798,515,764,525,728),(532,706,543,689,551,670)])
    outline(moon,5)
    # Jewelry-like upper diamonds in the two panes.
    for x in (414,666):
        outline([(x,555),(x+25,591),(x,627),(x-25,591)],5)
    # Four independently closed botanical petals, not repeated generic blocks.
    leaf1=C((396,699),[(353,670,338,734,369,761),(397,798,417,769,417,742),(417,722,403,707,396,699)])
    leaf2=C((413,850),[(354,828,345,898,373,929),(402,964,431,933,430,904),(429,881,420,861,413,850)])
    leaf3=C((684,699),[(727,670,742,734,711,761),(683,798,663,769,663,742),(663,722,677,707,684,699)])
    leaf4=C((667,850),[(726,828,735,898,707,929),(678,964,649,933,650,904),(651,881,660,861,667,850)])
    for p in (leaf1,leaf2,leaf3,leaf4):
        outline(p,5)
    # Interior line motifs deliberately stop short of enclosing boundaries.
    # For example the decorative veins do not accidentally split leaf islands.
    for points in ([(377,716),(391,744),(404,756)],
                   [(378,865),(392,898),(414,920)],
                   [(703,716),(689,744),(676,756)],
                   [(702,865),(688,898),(666,920)]):
        line(points,3)
    # Edge ornament adds depth without carving the outer frame into extra bins.
    for x,sgn in ((294,1),(786,-1)):
        for y0,y1 in ((670,745),(785,860),(900,940)):
            line([(x+9*sgn,y0),(x+9*sgn,y1)],3)
        for y in (650,765,880):
            oval((x-6,y-6,x+6,y+6),3)
    # Lower chassis and feet: top band connects the chamber silhouette.
    base=C((334,1042),[(379,1060,701,1060,746,1042)])+[(768,1082),(751,1137),(329,1137),(312,1082)]
    outline(base,8,True)
    line([(314,1082),(766,1082)],5)
    plinth=[(329,1137),(751,1137),(705,1203),(727,1244),(353,1244),(375,1203)]
    outline(plinth,8,True)
    line([(375,1203),(705,1203)],5)
    # Separate scroll line ornament and engraved rivets.
    line(C((413,1159),[(446,1182,485,1185,520,1159)]),3)
    line(C((560,1159),[(595,1185,634,1182,667,1159)]),3)
    for x in (393,687):
        oval((x-9,1099,x+9,1117),3)
    out=Path(out)
    out.mkdir()
    d.save(ink,out/'lantern-ink.png')
    d.save(m,out/'lantern-matte.png')
    return out


REGIONS=[
    ('ring',(540,120),'brass-light'),
    ('crown',(540,322),'brass-light'),
    ('crown-center',(540,370),'brass'),
    ('crown-left',(408,385),'brass-dark'),
    ('crown-right',(672,385),'brass-dark'),
    ('cap-top',(540,426),'brass-light'),
    ('cap-lip',(540,465),'brass-dark'),
    ('frame',(296,810),'brass'),
    ('glass-left',(448,550),'glass-dark'),
    ('glass-right',(632,550),'glass-light'),
    ('bezel',(540,622),'brass-light'),
    ('moon-sky',(574,742),'glass-dark'),
    ('moon',(510,739),'moon'),
    ('diamond-left',(414,590),'gem'),
    ('diamond-right',(666,590),'gem'),
    ('leaf-upper-left',(382,742),'leaf-light'),
    ('leaf-lower-left',(386,902),'leaf-dark'),
    ('leaf-upper-right',(698,742),'leaf-light'),
    ('leaf-lower-right',(694,902),'leaf-dark'),
    ('base-upper',(540,1068),'brass-dark'),
    ('base-lip',(540,1115),'brass'),
    ('plinth',(540,1172),'brass-dark'),
    ('foot',(540,1224),'brass-light'),
    ('rivet-left-top',(294,650),'gem'),
    ('rivet-left-mid',(294,765),'gem'),
    ('rivet-left-low',(294,880),'gem'),
    ('rivet-right-top',(786,650),'gem'),
    ('rivet-right-mid',(786,765),'gem'),
    ('rivet-right-low',(786,880),'gem'),
    ('base-rivet-left',(393,1108),'brass-light'),
    ('base-rivet-right',(687,1108),'brass-light'),
]

PALETTE={'brass-light':[219,184,113],'brass':[164,119,54],'brass-dark':[105,73,42],
         'glass-dark':[24,71,84],'glass-light':[53,119,123],
         'moon':[255,232,164],'gem':[237,168,91],
         'leaf-light':[130,192,146],'leaf-dark':[58,131,108]}
VARIANT={'brass-light':[226,154,110],'brass':[163,86,56],'brass-dark':[100,51,44],
         'glass-dark':[71,38,68],'glass-light':[127,51,72],
         'moon':[255,221,158],'gem':[250,173,137],
         'leaf-light':[232,137,120],'leaf-dark':[169,81,106]}


def generate(output, ss=2):
    out=Path(output)
    out.mkdir()
    src=create_source(out/'source',ss)
    recipe={'version':1,'ink':'lantern-ink.png','matte':'lantern-matte.png',
            'threshold':128,'underpaint':2,'gap_close':0,
            'expect_ink_sha256':sha(src/'lantern-ink.png'),
            'expect_matte_sha256':sha(src/'lantern-matte.png'),
            'palette':PALETTE,
            'regions':[{'id':name,'seed':list(seed),'color':color,'min_area':20} for name,seed,color in REGIONS]}
    (src/'day.json').write_bytes(_canonical(recipe))
    first=fill(src/'day.json',out/'day')
    revised=json.loads(json.dumps(recipe))
    revised['palette']=VARIANT
    for row,f in zip(revised['regions'],first['regions']):
        row['expect_mask_sha256']=f['mask_sha256']
        row['min_area']=f['area']
        row['max_area']=f['area']
    (src/'dusk.json').write_bytes(_canonical(revised))
    second=fill(src/'dusk.json',out/'dusk')
    assert [r['mask_sha256'] for r in first['regions']]==[r['mask_sha256'] for r in second['regions']]
    assert sha(src/'lantern-ink.png')==sha(out/'day'/'source-ink.png')==sha(out/'dusk'/'source-ink.png')
    day=Image.open(out/'day'/'merged.png').convert('RGBA')
    dusk=Image.open(out/'dusk'/'merged.png').convert('RGBA')
    assert day.getchannel('A').tobytes()==dusk.getchannel('A').tobytes()
    # Validate the actual standard OpenRaster files in existing Animei import.
    import_ora(out/'dusk'/'artwork.ora',out/'dusk-import')
    imported=Image.open(out/'dusk-import'/'merged.png').convert('RGBA')
    assert imported.tobytes()==dusk.tobytes()
    diff=ImageChops.difference(day.convert('RGB'),dusk.convert('RGB'))
    changed=ImageChops.lighter(ImageChops.lighter(diff.getchannel('R'),diff.getchannel('G')),diff.getchannel('B'))
    sheet=Image.new('RGB',(1080,730),'#e9e6e0')
    draw=ImageDraw.Draw(sheet)
    images=[Image.open(src/'lantern-ink.png').convert('RGBA'),day,dusk]
    for i,(label,im) in enumerate(zip(('Original native ink','Day: brass / teal','Dusk: copper / rose'),images)):
        im=im.crop((235,75,845,1270))
        im.thumbnail((342,640),Image.Resampling.LANCZOS)
        bg=Image.new('RGBA',im.size,'#e9e6e0')
        bg.alpha_composite(im)
        sheet.paste(bg.convert('RGB'),(i*360+(360-im.width)//2,44))
        draw.text((i*360+20,20),label,fill='#25313c')
    draw.text((20,700),'Same original ink and locked region masks; revised colorway only.',fill='#25313c')
    sheet.save(out/'artist-review.png')
    report={'canvas':list(SIZE),'regions':len(REGIONS),'same_masks':True,'same_alpha':True,
            'changed_pixels':sum(changed.histogram()[1:]),'input_ink_sha256':sha(src/'lantern-ink.png'),
            'ora_roundtrip_exact':True,'review_sha256':sha(out/'artist-review.png'),
            'day_report_sha256':sha(out/'day'/'fill-report.json'),'dusk_report_sha256':sha(out/'dusk'/'fill-report.json')}
    (out/'demo-report.json').write_bytes(_canonical(report))
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--supersampling',type=int,default=2)
    a=parser.parse_args()
    print(json.dumps(generate(a.output,a.supersampling),indent=2))


if __name__=='__main__':
    main()
