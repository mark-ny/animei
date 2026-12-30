"""Native full-figure explorer, weighted sleeves/trousers and a grounded prop."""
from __future__ import annotations
import argparse,copy,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter
from anime_engine.native_ink import NativeInk
from anime_engine.core import Scene,IDENTITY
from anime_engine.mesh_strip import strip_mesh,_verify
from examples.registration_portrait_demo import curve
import examples.articulated_explorer_demo as portrait
import examples.pose_atlas_demo as body
import examples.deformable_explorer_demo as deformable
import examples.native_explorer_demo as native

W,H,FPS=1080,1920,24
INK=NativeInk(W,H,2,(-220,190),supersample=2)
STAGE=NativeInk(W,H,1,(0,0),supersample=2)
PIVOTS={'pelvis':(320,465),'torso':(320,465),'head':(320,245),
 'right-upper':(390,282),'right-lower':(429,365),'right-hand':(435,450),
 'left-upper':(250,282),'left-lower':(211,365),'left-hand':(205,450),
 'left-thigh':(278,478),'left-shin':(274,590),'left-foot':(271,707),
 'right-thigh':(362,478),'right-shin':(365,590),'right-foot':(375,707)}
PROP=(800,1298)
GRIP=(800,1234)
GROUND=1666

def trouser(side):
    im=INK.canvas();x0,y0=PIVOTS[side+'-thigh'];x1,y1=PIVOTS[side+'-shin'];x2,y2=PIVOTS[side+'-foot']
    outline=curve((x0-26,y0-19),(x0-36,y0+18,x1-30,y1-40,x1-28,y1),
        (x1-26,y1+36,x2-23,y2-25,x2-23,y2+6),
        (x2-13,y2+12,x2+11,y2+12,x2+23,y2+6),
        (x2+25,y2-32,x1+31,y1+20,x1+29,y1),
        (x1+30,y1-41,x0+32,y0+8,x0+26,y0-19),
        (x0+8,y0-24,x0-9,y0-24,x0-26,y0-19))
    base='#304055' if side=='left' else '#25354a'
    INK.shape(im,outline,base,'#172437',2.6)
    INK.shape(im,curve((x0-23,y0-7),(x0-18,y0+42,x1-18,y1-36,x1-15,y1+6),
                      (x1-13,y1+36,x2-18,y2-32,x2-17,y2+4),
                      (x2-7,y2+8,x2-2,y2-10,x2-3,y2-29),
                      (x2-6,y2-68,x1-3,y1+11,x1-4,y1-1),
                      (x1-6,y1-34,x0-6,y0+24,x0-11,y0-11)),'#40536a')
    INK.stroke(im,curve((x0+22,y0-5),(x0+24,y0+42,x1+20,y1-27,x1+22,y1+4),
                         (x1+21,y1+41,x2+18,y2-20,x2+16,y2+2)),'#687b87',.9)
    for dy in (-10,0,11):
        INK.stroke(im,curve((x1-21,y1+dy),(x1-4,y1+dy+7,x1+10,y1+dy+5,x1+23,y1+dy-2)),'#627488',1.2)
    INK.shape(im,[(x0-18,y0+28),(x0+8,y0+31),(x0+8,y0+69),(x0-18,y0+64)],'#344459','#1e293d',1.3)
    INK.stroke(im,[(x0-16,y0+33),(x0+7,y0+36)],'#6e8491',1)
    return im

def boot(side):
    im=INK.canvas();x,y=PIVOTS[side+'-foot'];sgn=-1 if side=='left' else 1
    def p(q):return [(x+sgn*u,y+v) for u,v in q]
    # Both soles share exact ground coordinate y=738; opposite toe direction.
    outline=curve((-23,-14),(-10,-13,11,-14,22,-17),(27,-1,27,9,29,13),
      (41,17,47,19,47,26),(47,31,29,31,15,31),(-6,31,-24,32,-25,25),
      (-27,10,-23,-2,-23,-14))
    INK.shape(im,p(outline),'#172b40','#111e32',2.2)
    INK.shape(im,p([(-22,23),(44,24),(44,30),(-24,30)]),'#4a6570','#172a3a',1.1)
    INK.shape(im,p([(-19,-6),(17,-7),(22,11),(5,14),(-16,11)]),'#2c4459')
    for v in (-3,3,9):INK.stroke(im,p([(-12,v),(10,v+1)]),'#8b9e9d',1.2)
    INK.stroke(im,p([(-22,24),(42,25)]),'#84979c',1.4)
    INK.oval(im,(x-6,y-9,x+6,y+2),'#3b5162','#192e43',1)
    return im

def leg_spec(side):
    names=[side+'-thigh',side+'-shin',side+'-foot'];(x0,y0),(x1,y1),(x2,y2)=(PIVOTS[n] for n in names)
    # Long blend across knee: wide attachment rows remain within the top pelvis
    # and lower ankle; exact anchors follow their respective FK joints.
    stations=[(x0,y0-30,37,{'pelvis':.7,names[0]:.3}),
      (x0,y0,37,{'pelvis':.4,names[0]:.6}),
      (x0,y0+35,36,{names[0]:1}),
      ((x0+x1)/2,y1-48,36,{names[0]:.88,names[1]:.12}),
      (x1,y1-24,36,{names[0]:.68,names[1]:.32}),
      (x1,y1,36,{names[0]:.5,names[1]:.5}),
      (x1,y1+24,35,{names[0]:.32,names[1]:.68}),
      ((x1+x2)/2,y1+48,35,{names[0]:.12,names[1]:.88}),
      (x2,y2-26,32,{names[1]:1}),
      (x2,y2,32,{names[1]:1}),
      (x2,y2+20,32,{names[1]:1})]
    sections=[{'left':[x-w,y],'right':[x+w,y],'weights':v} for x,y,w,v in stations]
    anchors=[{'id':q,'section':i,'column':2,'control':n,'point':list(PIVOTS[n])} for q,i,n in zip(('hip','knee','ankle'),(1,5,9),names)]
    return INK.map_strip({'version':1,'layer':side+'-trouser-art','columns':5,'sections':sections,'anchors':anchors,
       'test_poses':[{names[0]:a,names[1]:b} for a in (-35,0,35) for b in (-65,-35,0,35,65)]})

def mirror_mesh(mesh):
    m=copy.deepcopy(mesh);m['vertices']=[[840-x,y] for x,y in m['vertices']]
    m['triangles']=[[a,c,b] for a,b,c in m['triangles']]
    m['weights']=[{k.replace('right','left'):v for k,v in row.items()} for row in m['weights']]
    return m

def mirror(im):
    # x=420 is exact native character axis; input is native supersampled ink.
    reflected=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    shift=(W-840)*INK.ss
    dest=INK.canvas();dest.paste(reflected,(-shift,0));return dest

def bg():
    im=STAGE.canvas();d=ImageDraw.Draw(im)
    for y in range(H*STAGE.ss):
        t=y/(H*STAGE.ss-1);d.line((0,y,W*STAGE.ss,y),fill=tuple(round(a+(b-a)*t) for a,b in zip((26,48,79),(68,73,85)))+(255,))
    # Original observatory corridor, vertical vaulted stone arch, atmospheric dusk.
    for x,w,h,c in [(104,340,1050,'#314e67'),(582,364,1040,'#2d435a')]:
        arc=curve((x,1460),(x,1070,x,820,x,h),(x,510,x+w/2,350,x+w/2,350),(x+w*1.02,550,x+w,880,x+w,h),(x+w,1260,x+w,1400,x+w,1460))
        STAGE.shape(im,arc,c,'#182e45',10)
    STAGE.oval(im,(160,440,260,540),'#b7c9ce');STAGE.oval(im,(189,420,268,514),'#314e67')
    for y in (1120,1250,1370):
        STAGE.stroke(im,[(0,y),(1080,y)],'#63778a',3)
    STAGE.shape(im,[(0,1460),(1080,1460),(1080,1920),(0,1920)],'#535e68')
    for y in (1485,1550,1666,1800):STAGE.stroke(im,[(0,y),(1080,y)],'#74818a',2)
    for x in (-400,0,400,800,1200,1600):
        STAGE.stroke(im,[(540+(x-540)*.25,1460),(x,1920)],'#344754',3)
    return im

def ground_shadow():
    im=STAGE.canvas()
    STAGE.oval(im,(215,1639,625,1690),(12,25,36,120))
    return im.filter(ImageFilter.GaussianBlur(9*STAGE.ss))

def plinth():
    im=STAGE.canvas()
    STAGE.shape(im,[(705,1350),(857,1350),(883,1368),(883,1658),(698,1658),(698,1368)],'#374857','#1e3245',5)
    STAGE.shape(im,[(698,1368),(878,1368),(857,1350),(705,1350)],'#8d9291','#495f6a',2)
    STAGE.shape(im,[(710,1376),(865,1376),(865,1644),(710,1644)],'#4f616d','#70808a',2)
    for y in (1405,1530,1620):STAGE.stroke(im,[(720,y),(854,y)],'#617781',1.5)
    return im

def lantern():
    im=STAGE.canvas();x,y=PROP
    STAGE.oval(im,(x-30,y-64,x+30,y-20),None,'#af8656',8)
    STAGE.oval(im,(x-27,y-61,x+27,y-23),None,'#e5bb81',2)
    STAGE.shape(im,[(x-48,y-36),(x+48,y-36),(x+40,y+46),(x-40,y+46)],'#4c6974','#1e3345',4)
    STAGE.shape(im,[(x-29,y-24),(x+30,y-24),(x+24,y+33),(x-24,y+33)],'#d7ad6e','#846341',2)
    STAGE.shape(im,[(x-18,y-10),(x+20,y-10),(x+15,y+23),(x-15,y+23)],'#f0c98a')
    STAGE.stroke(im,[(x-43,y-30),(x-36,y+40)],'#c19b66',5)
    STAGE.stroke(im,[(x+43,y-30),(x+36,y+40)],'#c19b66',5)
    STAGE.shape(im,[(x-49,y-38),(x+49,y-38),(x+38,y-49),(x-35,y-49)],'#b19264','#493f40',3)
    STAGE.shape(im,[(x-44,y+39),(x+44,y+39),(x+49,y+52),(x-49,y+52)],'#876c52','#3d3c43',3)
    return im

def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    previous=native.DESIGN;native.DESIGN=INK
    try:
        with INK.bind(portrait,body,deformable):
            drawings={'torso-art':native.fine_torso(),'head-art':native.fine_head(),'sleeve-art':native.fine_sleeve()}
            drawings['left-sleeve-art']=mirror(drawings['sleeve-art'])
            for side in ('left','right'):
                drawings[side+'-trouser-art']=trouser(side);drawings[side+'-boot-art']=boot(side)
            for n,fn in [('relaxed',lambda:portrait.hand('relaxed')),('half',lambda:portrait.hand('half')),('open',lambda:portrait.hand('open')),('grip',lambda:native.grip(False))]:
                drawings['hand-'+n]=fn();drawings['left-hand-'+n]=mirror(drawings['hand-'+n])
            for name in ('neutral','half','closed','look-right','look-left'):drawings['eyes-'+name]=native.fine_eyes(name)
            for name in ('neutral','raised','curious'):drawings['brows-'+name]=portrait.brows(name)
            for name in 'ABCDEFGHX':drawings['mouth-'+name]=portrait.mouth(name)
            for name,im in drawings.items():INK.save(im,out/(name+'.png'))
    finally:native.DESIGN=previous
    for n,fn in [('stage-far',bg),('ground-shadow',ground_shadow),('plinth',plinth),('lantern',lantern)]:STAGE.save(fn(),out/(n+'.png'))
    rows=[]
    for ident,p in PIVOTS.items():
        x,y=INK.point(p);r={'id':ident,'pivot':[x,y],'transform':{'x':x,'y':y}}
        if ident=='torso':r['parent']='pelvis'
        elif ident=='head' or ident.endswith('-upper'):r['parent']='torso'
        elif ident.endswith('-lower'):r['parent']=ident.replace('-lower','-upper')
        elif ident.endswith('-hand'):r['parent']=ident.replace('-hand','-lower')
        elif ident.endswith('-thigh'):r['parent']='pelvis'
        elif ident.endswith('-shin'):r['parent']=ident.replace('-shin','-thigh')
        elif ident.endswith('-foot'):r['parent']=ident.replace('-foot','-shin')
        rows.append(r)
    rows.append({'id':'lantern-control','pivot':list(PROP),'transform':{'x':PROP[0],'y':PROP[1]}})
    arts=[('stage-far','stage-far',None,-20),('ground-shadow','ground-shadow',None,-11),('plinth','plinth',None,-10),
        ('left-trouser-art','left-trouser-art',None,1),('right-trouser-art','right-trouser-art',None,2),
        ('left-boot-art','left-boot-art','left-foot',3),('right-boot-art','right-boot-art','right-foot',4),
        ('torso-art','torso-art','torso',5),('left-sleeve-art','left-sleeve-art',None,6),
        ('head-art','head-art','head',7),('eyes-art','eyes-neutral','head',8),('brows-art','brows-neutral','head',9),('mouth-art','mouth-X','head',10),
        ('sleeve-art','sleeve-art',None,11),('lantern-art','lantern','lantern-control',12),
        ('hand-art','hand-relaxed','right-hand',13),('left-hand-art','left-hand-relaxed','left-hand',14)]
    for ident,asset,parent,z in arts:
        r={'id':ident,'asset':asset+'.png','z':z}
        if parent:r['parent']=parent
        rows.append(r)
    doc={'version':1,'canvas':{'width':W,'height':H,'fps':FPS,'duration':5,'background':'#253e55'},'layers':rows}
    base=out/'full-body-neutral.json';base.write_text(json.dumps(doc,indent=2)+'\n')
    scene=Scene(base);spec=INK.map_strip(deformable.strip_spec());name,mesh,anchors,poses=strip_mesh(scene,spec)
    meshmap={name:(mesh,anchors,poses),'left-sleeve-art':(mirror_mesh(mesh),[],[])}
    for side in ('left','right'):
        n,m,a,p=strip_mesh(scene,leg_spec(side));meshmap[n]=(m,a,p)
    for r in rows:
        if r['id'] in meshmap:r['mesh']=meshmap[r['id']][0]
    result=out/'full-body-scene.json';result.write_text(json.dumps(doc,indent=2)+'\n')
    compiled=Scene(result);checks={}
    for n,(m,a,p) in meshmap.items():checks[n]=_verify(compiled,n,a,p)
    (out/'mesh-report.json').write_text(json.dumps(checks,indent=2)+'\n')
    contract={'canvas':[W,H],'fps':FPS,'ground':GROUND,'pivots':{k:INK.point(v) for k,v in PIVOTS.items()},'prop':PROP,'prop_grip':GRIP,
       'grip_bind':INK.point([450,477]),'left_sole':[310,1666],'right_sole':[550,1666]}
    (out/'landmarks.json').write_text(json.dumps(contract,indent=2)+'\n');compiled.frame(0).save(out/'neutral-preview.png')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');print(make(p.parse_args().folder))
