"""A registered, hand-authored close insert for the original observatory explorer.

The contact sleeve and half-hand use the exact original explorer artwork and
explicit contact pose, enlarged with a 3.5x canonical coordinate match. Rich
new close-up compass artwork preserves the prop design and separates the
rotating needle, glow and directional highlight. No external assets.
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops
from examples.registration_portrait_demo import W,H,S,canvas,shape,stroke,curve,oval,save,INK
from examples.pose_atlas_demo import SKIN,SHADE
from examples.cinematic_explorer_demo import make as make_medium,detailed_sleeve,detailed_hand,lit
from anime_engine.core import Scene,IDENTITY
from anime_engine.mesh_strip import _json_pose
from anime_engine.rig import Mesh,point,inv_affine

CX,CY=400,350
SCALE=3.5
TX,TY=-1420,-927.5
CONTACT=(509,397)
HAND_TIP=(438,493)
CONTACT_POSE={'right-upper':25.200441062185785,'right-lower':-86.78682802318968,'right-hand':-40.413613038996104}


def map_point(p):return [SCALE*p[0]+TX,SCALE*p[1]+TY]


def rectangle(im,box,fill,outline=None,width=1):ImageDraw.Draw(im).rectangle(tuple(round(v*S) for v in box),fill=fill,outline=outline,width=max(1,round(width*S)))


def backdrop():
    im=canvas();d=ImageDraw.Draw(im)
    # Enlarged workshop wall and shallow-focus shelf silhouettes, same cool
    # palette and vertical lines as the medium scene. Depth impression is
    # deliberate original painted art, not a photograph or optical simulation.
    for y in range(H*S):
        t=y/(H*S-1);a=(18,35,53);b=(26,39,48)
        d.line((0,y,W*S,y),fill=tuple(round(x+(z-x)*t) for x,z in zip(a,b))+(255,))
    blur=canvas();rectangle(blur,(8,35,630,523),'#182b3f','#0e1c2e',8)
    rectangle(blur,(32,55,605,520),'#263b4f','#40566b',5)
    for y in (136,335,510):
        rectangle(blur,(7,y,632,y+16),'#112337','#607286',3)
    for x,w,h,c in [(48,38,100,'#43536a'),(94,50,87,'#66536a'),(154,30,66,'#3e6065'),(194,45,103,'#635854'),(246,33,77,'#44546a')]:rectangle(blur,(x,136-h,x+w,135),c,'#162739',3)
    for x,h in [(423,90),(471,70),(529,108)]:
        rectangle(blur,(x,335-h,x+21,334),'#647f85','#14273c',3);rectangle(blur,(x+5,335-h-14,x+16,335-h),'#9b8d70')
    im.alpha_composite(blur.filter(ImageFilter.GaussianBlur(7*S)))
    # The matte is seated on the same leather work mat and table below the
    # prior scene's y435 plane. Strong foreground texture very little contrast.
    shape(im,[(0,555),(640,555),(640,800),(0,800)],'#47392f','#211f29',2)
    for y in (570,588,613,643,684,728,774):stroke(im,curve((0,y),(188,y-5,432,y+3,640,y-2)),'#615042',1.3)
    shape(im,[(145,588),(604,585),(640,627),(640,652),(121,647),(82,615)],'#27383c','#242628',2.4)
    stroke(im,[(145,592),(601,589),(630,625),(630,645),(125,641),(93,615),(145,592)],'#ad8a61',1.4)
    # Perspective edge highlights and reflected warm practical on desk.
    light=canvas();oval(light,(184,522,621,690),(237,159,78,85));im.alpha_composite(light.filter(ImageFilter.GaussianBlur(35*S)))
    return im


def compass_bezel():
    im=canvas()
    # Stand matches canonical prop's tapered brass support, enlarged 3.5x.
    oval(im,(231,532,569,602),(11,17,26,190))
    shape(im,[(316,458),(466,458),(508,575),(281,575)],'#3a3033','#111d2c',3.5)
    shape(im,[(323,481),(461,481),(485,562),(298,562)],'#7f644e','#2b2c34',3)
    shape(im,[(331,488),(454,488),(468,553),(315,553)],'#594c43','#9a7850',1.4)
    stroke(im,[(293,561),(491,561)],'#f0ca89',2.4)
    for x in (316,470):oval(im,(x-4,544,x+4,552),'#d4ab70','#493a34',1)
    # Hand-authored brass annuli: multiple concentric metals, engraved screws,
    # fine edge highlights, inner glass, etched orientation labels.
    for r,fill,edge,width in [(126,'#443436','#111e2d',4),(120,'#91704a','#2c2c35',2.2),
        (115,'#c28f52','#71513c',2),(109,'#e2b579','#6c503d',1.8),
        (103,'#6b523f','#382e35',2),(98,'#24394b','#dcb477',2.1),
        (92,'#436675','#283f4d',1.6),(83,'#507e83','#284d5a',1.4)]:
        oval(im,(CX-r,CY-r,CX+r,CY+r),fill,edge,width)
    for k in range(48):
        angle=2*math.pi*k/48;outer=101;inner=91 if k%12==0 else 94 if k%4==0 else 97
        color='#f1d29a' if k%4==0 else '#bba47f'
        stroke(im,[(CX+inner*math.cos(angle),CY+inner*math.sin(angle)),(CX+outer*math.cos(angle),CY+outer*math.sin(angle))],color,1.4 if k%4==0 else .8)
    for k in range(8):
        angle=2*math.pi*k/8+math.pi/8;x=CX+116*math.cos(angle);y=CY+116*math.sin(angle)
        oval(im,(x-3.3,y-3.3,x+3.3,y+3.3),'#6d4e3b','#e8be7f',.8)
        stroke(im,[(x-1.8,y-1.5),(x+1.8,y+1.5)],'#d7af72',.7)
    # Fine etched cardinal marks remain stationary while needle turns.
    d=ImageDraw.Draw(im);font=ImageFont.load_default(size=17*S)
    for label,(x,y) in [('N',(400,280)),('E',(470,350)),('S',(400,420)),('W',(330,350))]:
        d.text((round(x*S),round(y*S)),label,font=font,fill='#f3dfaa',anchor='mm',stroke_width=max(1,S//2),stroke_fill='#34535b')
    for r,c in [(60,'#699195'),(49,'#3e6874'),(28,'#75a0a0')]:oval(im,(CX-r,CY-r,CX+r,CY+r),None,c,.7)
    for angle in (math.pi/4,3*math.pi/4,5*math.pi/4,7*math.pi/4):
        stroke(im,[(CX+18*math.cos(angle),CY+18*math.sin(angle)),(CX+53*math.cos(angle),CY+53*math.sin(angle))],'#92a8a0',.7)
    # Glass specular reflection and crescent brass rim highlight. Hand-drawn
    # curved bands create shine without relying on external raster textures.
    stroke(im,curve((317,321),(332,276,366,250,407,249)),'#f6e8bd',2.2)
    stroke(im,curve((315,334),(330,291,353,265,380,257)),'#c6d9cd',1)
    stroke(im,curve((471,428),(504,402,516,363,508,334)),'#75533f',3)
    stroke(im,curve((503,369),(510,395,492,423,475,434)),'#d7a970',1.2)
    # Teal reflection on the inner glass, subtle leaf shape.
    shape(im,curve((331,312),(342,282,367,273,389,269),(362,287,348,309,343,330),(337,325,334,320,331,312)),(170,210,192,42))
    return im


def needle():
    im=canvas()
    # North-facing positive pale-gold pointer and blue tail; the control's
    # exact center is the pivot. India-ink edges are crisp at close scale.
    star=[(400,284),(409,339),(421,350),(409,360),(400,410),(391,360),(379,350),(391,339)]
    shape(im,star,'#ddb16a','#213641',2.3)
    shape(im,[(400,284),(400,350),(391,339)],'#fff0be','#a67a4c',.8)
    shape(im,[(400,350),(409,360),(400,410),(391,360)],'#244957','#213641',1.2)
    oval(im,(392,342,408,358),'#f2c77e','#453e37',1.7);oval(im,(396,346,404,354),'#fff3ba')
    return im


def compass_glow():
    im=canvas()
    # Amber halo extends outside actual rim; animated separately. The center
    # has only a gentle highlight, leaving cardinal marks and needle legible.
    for radius,alpha,blur in [(145,110,24),(120,75,15),(95,42,12)]:
        layer=canvas();oval(layer,(CX-radius,CY-radius,CX+radius,CY+radius),None,(255,185,91,alpha),11)
        im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur*S)))
    return im


def direction_ray():
    im=canvas()
    # Static eastern indicator revealed by opacity after the needle turns;
    # a bright line within the glass and a lit rim segment, not a laser beam.
    stroke(im,[(411,350),(475,350)],(255,223,118,185),2.4)
    oval(im,(475,344,487,356),(255,235,158,205),'#ffdb75',1)
    stroke(im,curve((496,327),(502,337,505,352,501,368)),'#ffe1a3',3)
    soft=im.filter(ImageFilter.GaussianBlur(6*S));soft.alpha_composite(im);return soft


def contact_art(medium_scene,out):
    scene=Scene(medium_scene);pose=_json_pose(scene,CONTACT_POSE)
    tip=point(pose['right-hand'],*HAND_TIP);wrist=point(pose['right-hand'],435,450)
    if math.dist(tip,CONTACT)>1e-6:raise ValueError('contact pose changed from approved medium geometry')
    cw=map_point(wrist);ct=map_point(tip)
    # Reproject the actual high-resolution source hand from its registered
    # pose into the newly composed close frame. Preserve the exact silhouette.
    hand=detailed_hand('half');marker=canvas()
    # Richer close-up ink: warm finger crease and subtle nail/knuckle detail
    # inscribed inside the exact original half-hand art, alpha unchanged.
    stroke(marker,curve((426,469),(433,466,441,469,444,477)),'#b57562',.7)
    stroke(marker,curve((431,483),(437,481,443,484,446,489)),'#a96957',.7)
    oval(marker,(436,489,440,493),'#efb68e');oval(marker,(448,480,451,483),'#f0bb91')
    alpha=hand.getchannel('A');hand.alpha_composite(marker);hand.putalpha(alpha)
    # inv_affine returns [a,b,c,d,e,f] in engine affine convention.
    a,b,c,d,e,f=inv_affine(pose['right-hand'])
    inverse=(a/SCALE,c/SCALE,S*(e-(a*TX+c*TY)/SCALE),b/SCALE,d/SCALE,S*(f-(b*TX+d*TY)/SCALE))
    hand_close=hand.transform((W*S,H*S),Image.Transform.AFFINE,inverse,Image.Resampling.BICUBIC,fillcolor=(0,0,0,0))
    save(hand_close,out/'hand-close.png')
    # Actual posed weighted sleeve vertices, rasterized again with the
    # original high-resolution continuously inked sleeve texture.
    mesh=scene.ids['sleeve-art']['mesh'];actual=mesh.deform(0,'sleeve-art',pose,scene.bind,IDENTITY)
    high=detailed_sleeve();geometry={'vertices':[[x*S,y*S] for x,y in mesh.vertices], 'triangles':[list(t) for t in mesh.triangles]}
    close_mesh=Mesh(geometry,high,set(),1)
    vertices=[tuple(v*S for v in map_point(x)) for x in actual]
    rendered=close_mesh.rasterize(vertices,(W*S,H*S));sleeve_close=canvas()
    if rendered is None:raise ValueError('expected visible close sleeve')
    sleeve_close.alpha_composite(rendered[0],dest=rendered[1]);save(sleeve_close,out/'sleeve-close.png')
    # Verify actual solid alpha at the mapped contact marker in the new PNG.
    with Image.open(out/'hand-close.png') as image:
        a=image.getpixel(tuple(round(x) for x in ct))[3]
    if a<16:raise ValueError('registered close hand lost visual fingertip contact')
    return {'canonical_contact':list(tip),'close_contact':ct,'canonical_wrist':list(wrist),'close_wrist':cw,
            'half_hand_solid_contact_alpha':a,'scale':SCALE,'translation':[TX,TY]}


def refined_contact_art(medium_scene,out):
    """Re-ink the same authored half-hand geometry at insert scale and
    rasterize the same sleeve with a higher-resolution original texture.
    The exact solid contact and wrist are retained."""
    import examples.registration_portrait_demo as drawing_helpers
    import examples.cinematic_explorer_demo as lighting_helpers
    scene=Scene(medium_scene);pose=_json_pose(scene,CONTACT_POSE);matrix=pose['right-hand']
    def transformed(points):return [tuple(map_point(point(matrix,*p))) for p in points]
    im=canvas()
    silhouette=curve((423,449),(423,459,418,470,418,479),(418,486,423,488,427,479),
                     (430,493,438,498,442,488),(446,495,453,491,453,483),(459,487,463,478,459,469),
                     (456,459,451,450,448,449),(440,445,430,445,423,449))
    shape(im,transformed(silhouette),SKIN,INK,5)
    alpha=im.getchannel('A');detail=canvas()
    # Same silhouette with delicately modeled knuckles and continuous lines,
    # authored at the actual close-up resolution rather than raster enlarged.
    shadow=curve((423,465),(430,469,431,481,436,488),(443,490,449,484,453,477),
                 (459,475,464,471,459,463),(449,465,435,460,423,465))
    shape(detail,transformed(shadow),(157,87,73,65))
    for pts,width in [(((427,479),(430,473),(434,472),(438,467)),1.6),
                      (((442,488),(439,481),(441,476),(446,473)),2),
                      (((453,483),(449,478),(452,472),(455,469)),1.7),
                      (((427,462),(433,457),(443,456),(448,461)),2.4)]:
        stroke(detail,transformed(curve(pts[0],tuple(v for p in pts[1:] for v in p))), '#9d624f' if width<2.4 else '#efb78b',width)
    # Small nail/knuckle glints, warm bronze key light.
    for x,y in [(437,488),(451,482),(458,476)]:
        poly=[(x-1.5,y-1),(x+.5,y-1.8),(x+1.3,y+.3),(x-.4,y+1.1)]
        shape(detail,transformed(poly),'#e9bba2')
    detail.putalpha(ImageChops.multiply(detail.getchannel('A'),alpha));im.alpha_composite(detail);im.putalpha(alpha)
    save(im,out/'hand-close-refined.png')
    mesh=scene.ids['sleeve-art']['mesh'];actual=mesh.deform(0,'sleeve-art',pose,scene.bind,IDENTITY)
    # Repaint at 6x source resolution, then crop only the texture working
    # region to keep optional NumPy sampling bounded. The close canvas still
    # uses the exact same transformed original mesh vertices.
    old_s,old_l=drawing_helpers.S,lighting_helpers.S
    try:
        drawing_helpers.S=6;lighting_helpers.S=6
        high=lighting_helpers.detailed_sleeve()
    finally:
        drawing_helpers.S=old_s;lighting_helpers.S=old_l
    res=6;minx=math.floor(min(x for x,y in mesh.vertices)*res)-2;miny=math.floor(min(y for x,y in mesh.vertices)*res)-2
    maxx=math.ceil(max(x for x,y in mesh.vertices)*res)+2;maxy=math.ceil(max(y for x,y in mesh.vertices)*res)+2
    texture=high.crop((minx,miny,maxx,maxy));del high
    geometry={'vertices':[[x*res-minx,y*res-miny] for x,y in mesh.vertices], 'triangles':[list(t) for t in mesh.triangles]}
    close_mesh=Mesh(geometry,texture,set(),1);vertices=[tuple(v*S for v in map_point(x)) for x in actual]
    patch=close_mesh.rasterize(vertices,(W*S,H*S));sleeve=canvas()
    if patch is None:raise ValueError('expected visible close foreground sleeve')
    sleeve.alpha_composite(patch[0],dest=patch[1])
    # Artist crop choice: remove a disconnected upper-arm fragment at the
    # upper-left boundary. The clear y=300 row proves this doesn't cut the
    # connected foreground forearm or its visible wrist/hand.
    a=sleeve.getchannel('A')
    if a.crop((0,299*S,W*S,301*S)).getbbox() is not None:raise ValueError('crop cleanup would cut connected sleeve')
    ImageDraw.Draw(sleeve).rectangle((0,0,W*S,299*S),fill=(0,0,0,0));save(sleeve,out/'sleeve-close-refined.png')
    with Image.open(out/'hand-close-refined.png') as result:
        anchor=tuple(round(x) for x in map_point(point(matrix,*HAND_TIP)));alpha=result.getpixel(anchor)[3]
        if alpha<16:raise ValueError('refined hand does not cover contact marker')
    return alpha


def medium_active(medium_folder):
    # Draw an explicit east-facing needle on the registered quiet compass.
    # Preserve the entire original alpha channel and all support geometry.
    from examples.cinematic_explorer_demo import relic
    quiet=Image.open(medium_folder/'prop.png').convert('RGBA')
    im=relic()
    shape(im,[(502,364),(517,359),(540,364),(517,369)],'#e7b96c','#284752',1.0)
    shape(im,[(502,364),(517,359),(520,364),(517,369)],'#294b59','#284752',.8)
    oval(im,(517,361,523,367),'#fff0bf','#8a6a49',.8)
    result=im.resize((W,H),Image.Resampling.LANCZOS)
    result.putalpha(quiet.getchannel('A'))
    result.save(medium_folder/'prop-active.png')

def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    medium=make_medium(out/'medium')
    medium_active(out/'medium')
    for name,draw in [('insert-backdrop',backdrop),('compass-bezel',compass_bezel),('compass-needle',needle),
                      ('compass-glow',compass_glow),('direction-ray',direction_ray)]:save(draw(),out/f'{name}.png')
    report=contact_art(medium,out);report['refined_contact_alpha']=refined_contact_art(medium,out);w=report['close_wrist']
    rows=[{'id':'insert-backdrop','asset':'insert-backdrop.png','z':-10},
          {'id':'compass-glow','asset':'compass-glow.png','z':-1,'transform':{'opacity':.12}},
          {'id':'compass-bezel','asset':'compass-bezel.png','z':0},
          {'id':'direction-ray','asset':'direction-ray.png','z':1,'transform':{'opacity':0}},
          {'id':'needle-control','pivot':[CX,CY],'transform':{'x':CX,'y':CY}},
          {'id':'compass-needle','asset':'compass-needle.png','parent':'needle-control','z':3},
          {'id':'sleeve-close-art','asset':'sleeve-close-refined.png','z':7},
          {'id':'hand-close-control','pivot':w,'transform':{'x':w[0],'y':w[1]}},
          {'id':'hand-close-art','asset':'hand-close-refined.png','parent':'hand-close-control','z':8}]
    scene={'version':1,'canvas':{'width':W,'height':H,'fps':24,'duration':4,'background':'#142334'},'layers':rows}
    target=out/'insert-scene.json';target.write_text(json.dumps(scene,indent=2)+'\n')
    Scene(target);(out/'contact-registration.json').write_text(json.dumps(report,indent=2)+'\n')
    return target


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder')
    print(make(parser.parse_args().folder))
