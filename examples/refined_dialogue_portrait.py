"""Original explorer art refinement: mature anatomy, tapered ink and directed gaze."""
from __future__ import annotations
import argparse,copy,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from anime_engine.core import Scene
from anime_engine.mesh_strip import _verify
from examples import dialogue_portrait_assets as base

I=base.I;C=base.C;shape=base.shape;stroke=base.stroke;oval=base.oval;gradient=base.gradient
INK='#263047';GOLD='#e5be82';RIM='#f6d8aa'
CROPS=base.CROPS

def tapered(im,points,color,w0=1.2,w1=.3):
    # Variable line width along artist curves; broad roots and finer ends.
    if len(points)<2:return
    count=len(points)-1
    for i in range(count):
        t=i/max(1,count-1);w=w0+(w1-w0)*t
        stroke(im,[points[i],points[i+1]],color,max(.24,w))

def wash(im,box,color,blur=12):
    # A clipped translucent pigment wash, no opaque cutout or transparency hole.
    a=im.getchannel('A');layer=I.canvas();oval(layer,box,color)
    layer=layer.filter(ImageFilter.GaussianBlur(blur*I.scale*I.ss))
    layer.putalpha(ImageChops.multiply(layer.getchannel('A'),a));im.alpha_composite(layer);im.putalpha(a)
    return im

def hair_mass(im,outline,front):
    gradient(im,outline,('#1e2b45','#344760'));stroke(im,outline,'#1c2335',1.7)
    # Fine layered navy locks with a controlled cool left key/amber right rim.
    locks=[
      (C((111,246),(99,309,114,393,144,438),(165,474,187,491,215,498),
          (185,463,167,415,160,369),(149,318,128,264,111,246)),'#344c66','#263d55'),
      (C((121,251),(119,330,131,406,161,447),(173,468,189,483,206,490),
          (178,458,166,409,160,367),(152,315,138,272,121,251)),'#425d77','#2c425a'),
      (C((390 if front else 381,242),(412,304,410,375,402,423),(402,457,415,484,427,495),
          (390,508,369,491,355,474),(377,438,386,383,387,337),(386,295,387,266,390,242)),'#2c3e56','#465c70'),
      (C((146,453),(170,478,195,494,213,503),(177,516,149,503,135,488),
          (143,478,145,464,146,453)),'#26384f','#3c5269')]
    for p,a,b in locks:gradient(im,p,(a,b))
    for pts,col,w0,w1 in [
       (C((102,270),(101,341,125,420,163,461),(183,482,195,493,211,498)),'#738fa4',1.1,.25),
       (C((113,295),(113,353,135,418,159,445)),'#627f96',.75,.25),
       (C((126,315),(132,371,149,420,177,454)),'#9cb2bc',.65,.22),
       (C((408,267),(424,335,401,399,411,457),(415,478,419,486,426,494)),'#9f987e',.85,.25),
       (C((393,335),(398,382,391,424,399,455)),'#73818a',.65,.2),
       (C((143,446),(157,475,183,497,203,500)),'#6a8296',.7,.25)]:
        tapered(im,pts,col,w0,w1)

def mature_head(pose):
    front=pose=='front';im=I.canvas()
    # Adult proportion: narrower cranium/cheek, angular lower jaw, smaller
    # almond eye sockets, same bob silhouette and neck attachment.
    if front:
        outer=C((121,459),(84,420,82,345,91,270),(88,209,118,159,180,148),
          (250,128,324,137,376,174),(425,212,434,271,423,329),
          (418,385,426,441,438,488),(407,514,370,518,331,495),(295,511,246,520,207,502),
          (171,517,139,509,114,491),(122,479,120,467,121,459))
        face=C((166,244),(181,218,222,204,263,208),(306,202,346,216,366,240),
          (387,260,392,291,387,326),(383,362,368,397,350,425),(329,451,299,469,271,477),
          (242,473,212,454,190,429),(169,403,155,369,151,334),(145,298,151,266,166,244))
        fringe=C((95,267),(99,201,134,163,187,149),(251,135,318,142,370,176),
          (411,204,421,247,398,284),(386,263,369,252,343,242),(317,249,289,245,266,229),
          (239,244,214,253,192,247),(174,266,166,285,159,306),(145,308,125,287,111,273),(104,270,99,268,95,267))
        ears=[(141,321,163,365),(377,321,397,365)]
    else:
        outer=C((125,458),(89,416,86,347,92,272),(90,210,121,161,180,148),
          (249,128,321,143,371,180),(416,216,429,268,419,327),
          (416,381,420,441,436,488),(404,515,367,515,332,494),(294,511,246,519,207,503),
          (173,516,141,509,117,493),(124,479,124,467,125,458))
        face=C((171,242),(190,217,228,207,263,211),(299,210,334,224,355,250),
          (374,271,377,295,376,318),(379,331,388,340,397,350),(400,359,390,363,384,367),
          (380,373,382,380,377,389),(372,401,367,413,355,426),(334,452,302,470,275,476),
          (249,476,222,459,200,437),(177,414,163,380,157,344),(151,305,157,266,171,242))
        fringe=C((96,268),(99,202,134,163,187,150),(250,136,317,145,368,180),
          (408,210,416,250,397,287),(386,265,367,253,343,243),(314,252,287,249,263,232),
          (239,250,215,257,193,250),(176,270,166,289,159,309),(145,310,126,288,111,274),(105,270,100,269,96,268))
        ears=[(149,322,169,366),(371,321,389,351)]
    hair_mass(im,outer,front)
    for x0,y0,x1,y1 in ears:
        ear=C((x0+3,y0+3),(x0-5,y0-1,x0-6,y0+18,x0+2,y0+31),(x0+7,y1-3,x1-2,y1,x1,y1-10),
          (x1+4,y0+18,x1-3,y0+2,x0+3,y0+3))
        gradient(im,ear,('#a86c63','#e3ad8c'));stroke(im,ear,'#4d3d49',.8)
        tapered(im,C((x0+6,y0+10),(x0+2,y0+21,x0+7,y0+30,x0+13,y0+34)),'#8d5e59',.9,.3)
        stroke(im,C((x0+7,y0+14),(x0+17,y0+14,x0+18,y0+22,x0+12,y0+25)),'#c48b76',.6)
    skin=I.canvas();gradient(skin,face,('#b98270','#e3b28e'))
    # Soft directional portrait key and shadow plane; avoid flat color blocks.
    wash(skin,(133,238,227,468),(106,78,101,70),32)
    wash(skin,(218,196,335,281),(246,203,160,75),22)
    wash(skin,(290,283,410,460),(255,207,150,90),28)
    wash(skin,(160,310,238,390),(193,98,100,58),19)
    wash(skin,(298,328,375,399),(225,139,109,65),18)
    shade=C((158,273),(148,310,153,350,168,384),(183,419,210,450,239,464),(250,470,262,473,271,475),
      (241,472,209,455,187,427),(163,397,149,363,146,330),(143,304,147,284,158,273)) if front else C((166,267),(155,304,159,349,173,385),(189,422,216,451,243,464),(254,470,266,474,275,475),(247,474,222,460,200,437),(178,415,161,382,156,343),(151,310,154,282,166,267))
    layer=I.canvas();gradient(layer,shade,('#ae786f','#c08b7c'));skin.alpha_composite(layer);skin.putalpha(ImageChops.lighter(skin.getchannel('A'),Image.new('L',skin.size,0)))
    # Reclip any tiny shadow/path coverage to the authored face silhouette.
    silhouette=I.canvas();shape(silhouette,face,'white');skin.putalpha(silhouette.getchannel('A'))
    im.alpha_composite(skin)
    tapered(im,face,'#664c51',1.18,.65)
    if front:
        # Nose bridge rendered as tonal planes and nostril suggestion, not a
        # single cartoon hook.
        washbox=I.canvas()
        gradient(washbox,C((266,311),(261,330,254,349,255,360),(261,368,279,368,287,361),(278,352,275,330,272,312)) ,('#b68070','#ebbc97'))
        washbox=washbox.filter(ImageFilter.GaussianBlur(2.8*I.scale*I.ss))
        washbox.putalpha(washbox.getchannel('A').point(lambda a:round(a*.68)))
        im.alpha_composite(washbox)
        tapered(im,C((263,323),(260,339,254,352,258,358),(262,363,266,364,270,362)),'#9a675e',.85,.35)
        tapered(im,C((272,361),(277,365,282,361,286,359)),'#976256',.65,.25)
        tapered(im,C((271,318),(270,331,271,343,273,349)),'#f2c7a0',.9,.3)
        for x,y in [(180,364),(193,367),(205,363),(334,363),(345,367),(355,364)]:oval(im,(x-.65,y-.65,x+.65,y+.65),'#a37167')
        tapered(im,C((365,392),(354,422,324,450,291,466)),(250,213,170,220),.8,.25)
    else:
        gradient(im,C((355,298),(370,312,367,335,390,349),(396,354,391,359,385,360),(374,359,367,350,363,344),(358,333,360,313,355,298)),('#cb957d','#f0c49c'))
        tapered(im,C((368,320),(371,333,383,345,393,352),(391,358,386,360,381,358)),'#995f55',.95,.35)
        tapered(im,C((378,354),(383,357,388,356,391,354)),'#996459',.65,.25)
        tapered(im,C((371,386),(366,411,340,443,305,464)),(248,210,166,230),1.0,.25)
        for x,y in [(190,364),(201,361),(211,364),(335,359),(345,362)]:oval(im,(x-.65,y-.65,x+.65,y+.65),'#a37167')
    # Hair fringe with sculpted distinct locks and variable strand linework.
    gradient(im,fringe,('#26364f','#42546d'));stroke(im,fringe,'#253147',1.6)
    locks=[(C((101,256),(111,201,151,164,193,152),(176,170,151,197,141,219),(124,231,110,246,101,256)),'#506c84','#314963'),
      (C((194,146),(231,139,271,144,306,159),(279,158,248,164,225,177),(211,165,201,156,194,146)),'#526b80','#3c526a'),
      (C((304,155),(353,170,383,200,399,245),(376,220,348,202,320,196),(314,183,309,169,304,155)),'#51667b','#344a62'),
      (C((156,231),(180,217,202,208,225,208),(204,227,185,247,171,267),(165,253,159,241,156,231)),'#344b64','#253b53')]
    for p,a,b in locks:gradient(im,p,(a,b))
    for pts,col,w0,w1 in [
      (C((108,246),(130,195,161,170,195,154)),'#a7bdc7',1.25,.25),
      (C((118,239),(145,195,176,177,198,166)),'#789bad',.8,.2),
      (C((130,236),(151,206,166,196,190,186)),'#55778f',.7,.22),
      (C((205,149),(236,143,267,146,294,158)),'#a9b7bd',1.0,.2),
      (C((224,156),(249,152,272,155,293,165)),'#728fa4',.7,.23),
      (C((314,164),(352,182,382,210,396,245)),'#c2b69b',1.05,.25),
      (C((325,178),(356,195,381,223,390,248)),'#8296a8',.75,.2),
      (C((181,217),(205,210,216,205,238,200)),'#7896aa',.75,.25)]:
        tapered(im,pts,col,w0,w1)
    # Gold pins remain an identity marker, now beveled highlights.
    hp=(362,215) if front else (356,214)
    stroke(im,[hp,(hp[0]+19,hp[1]+23)],'#96714d',2.9);stroke(im,[hp,(hp[0]+18,hp[1]+22)],GOLD,1.7)
    stroke(im,[(hp[0]-5,hp[1]+7),(hp[0]+14,hp[1]+30)],'#eacb96',1.4)
    ex,ey=(151,347) if front else (160,347)
    oval(im,(ex-6,ey,ex+8,ey+24),None,'#a27f53',2.4)
    tapered(im,C((ex,ey),(ex+10,ey+3,ex+9,ey+21,ex+1,ey+24)),RIM,1.3,.45)
    return im

def mature_eyes(pose,kind):
    im=I.canvas();sockets=[(185,297,251,318),(320,300,368,319)] if pose=='attentive' else [(181,297,242,318),(300,297,361,318)]
    for i,(x0,y0,x1,y1) in enumerate(sockets):
        w=x1-x0;h=y1-y0;mid=(y0+y1)/2
        if kind=='closed':
            tapered(im,C((x0,mid),(x0+w*.29,mid+5,x0+w*.7,mid+5,x1,mid)),'#39313d',1.4,.4);continue
        down=kind=='look-down';half=kind=='half'
        top=y0+5 if down else y0+7 if half else y0-2 if kind=='wonder' else y0
        bottom=y1+1
        # Mature narrower almond lid, near/far perspective and lower waterline.
        eye=C((x0,mid),(x0+w*.24,top-3,x0+w*.67,top-2,x1,mid-1),(x0+w*.79,bottom,x0+w*.28,bottom,x0,mid))
        shape(im,eye,'#f2e6d7','#6a585c',.65)
        cx=x0+w*({'look-right':.64,'look-left':.39,'neutral':.52,'half':.54,'wonder':.57,'look-down':.57}[kind]);cy=mid+(5.4 if down else 1.3)
        rx=w*.145;ry=h*.46
        # Native iris clipped to eyelid so downward pupils never float outside sclera.
        ir=I.canvas();oval(ir,(cx-rx,cy-ry,cx+rx,cy+ry),'#3c707b','#284555',.7)
        oval(ir,(cx-rx*.68,cy-ry*.68,cx+rx*.68,cy+ry*.68),'#528b90')
        oval(ir,(cx-rx*.47,cy-ry*.68,cx+rx*.5,cy+ry*.68),'#203646')
        for n in range(13):
            a=.12+math.pi*.84*n/12;stroke(ir,[(cx+rx*.65*math.cos(a),cy+ry*.65*math.sin(a)),(cx+rx*.93*math.cos(a),cy+ry*.90*math.sin(a))],'#9dbeb1',.28)
        oval(ir,(cx-rx*.49,cy-ry*.63,cx-rx*.04,cy-ry*.19),'#fff2d6')
        oval(ir,(cx+rx*.22,cy+ry*.25,cx+rx*.4,cy+ry*.5),'#c8e1d1')
        mask=I.canvas();shape(mask,eye,'white');ir.putalpha(ImageChops.multiply(ir.getchannel('A'),mask.getchannel('A')));im.alpha_composite(ir)
        upper=C((x0,mid),(x0+w*.24,top-3,x0+w*.67,top-2,x1,mid-1))
        # Tapered upper lash, lower lid finer; true downward eyelid and crease.
        tapered(im,upper,'#342b3a',1.6,.7)
        tail=C((x0,mid),(x0-2,mid-1,x0-4,mid-3,x0-5,mid-5))
        tapered(im,tail,'#3c3040',1.2,.25)
        tapered(im,C((x0+3,mid+1),(x0+w*.28,bottom,x0+w*.79,bottom,x1-2,mid)), '#a2736c',.55,.25)
        tapered(im,C((x0+5,top-4),(x0+w*.27,top-9,x0+w*.67,top-8,x1-4,top-2)),'#996d64',.62,.25)
        if down:
            tapered(im,C((x0+4,mid-2),(x0+w*.25,mid-7,x0+w*.65,mid-6,x1-4,mid-1)),'#9d7269',.65,.25)
    return im

def mature_brows(pose,kind):
    im=I.canvas()
    sockets=[(184,279,251),(318,282,368)] if pose=='attentive' else [(180,279,243),(299,279,362)]
    for i,(x0,y,x1) in enumerate(sockets):
        w=x1-x0
        if kind=='concerned':
            # Inner brow subtly raised and pinched, not symmetric angled sticks.
            a=y+1 if i==0 else y-4;b=y-9;c=y-3 if i==0 else y+1
        elif kind=='raised':a=y-7;b=y-13;c=y-6
        else:a=y;b=y-7;c=y-1
        p=C((x0,a),(x0+w*.25,b,x0+w*.70,b,x1,c))
        tapered(im,p,'#4b3945',2.65,.55)
        tapered(im,C((x0+3,a+1),(x0+w*.25,b+2,x0+w*.68,b+1,x1-5,c+1)),'#76544f',.75,.28)
        for n in range(5):
            xx=x0+4+n*2.5;yy=a+(b-a)*n/10;stroke(im,[(xx,yy+1),(xx+1.5,yy-2)],'#61464a',.45)
    return im

def mature_mouth(pose,kind):
    im=I.canvas();cx,cy=(321,416) if pose=='attentive' else (270,417)
    def p(points):return [(cx+x,cy+y) for x,y in points]
    def cp(start,*rows):return C((cx+start[0],cy+start[1]),*(tuple(v+(cx if i%2==0 else cy) for i,v in enumerate(r)) for r in rows))
    lip='#87555a';dark='#583543';teeth='#f0dcc6';tongue='#bc807d'
    if kind in ('A','pressed','thoughtful','resolved','X'):
        if kind in ('A','pressed'):curve=cp((-19,0),(-9,-1,10,-1,19,0))
        elif kind=='thoughtful':curve=cp((-19,1),(-9,-2,9,1,18,2))
        else:curve=cp((-19,-1),(-9,3,10,3,19,-1))
        tapered(im,curve,lip,1.45,.65)
        # Natural subtle lower lip body and warm highlight, not giant smile.
        shape(im,cp((-11,4),(-5,7,6,7,12,4),(6,9,-5,9,-11,4)),'#d39a88')
        tapered(im,cp((-7,6),(-2,7,4,7,8,6)),'#f0bd9e',.75,.28)
        return im
    params={'B':(-18,-1,19,6),'C':(-19,-3,19,12),'D':(-20,-5,20,19),'G':(-18,-2,18,6),'H':(-18,-3,18,12)}
    if kind in params:
        l,top,r,depth=params[kind]
        outline=cp((l,0),(l*.5,top,r*.55,top,r,0),(r*.72,depth,l*.72,depth,l,0))
        shape(im,outline,dark,lip,.85)
        shape(im,p([(l+3,1),(r-3,1),(r-6,3),(l+6,3)]),teeth)
        if kind in ('C','D','H'):oval(im,(cx-9,cy+depth*.48,cx+10,cy+depth*.78),tongue)
    elif kind=='E':oval(im,(cx-13,cy-7,cx+13,cy+13),dark,lip,1.05);oval(im,(cx-7,cy-5,cx+7,cy-1),teeth)
    elif kind=='F':oval(im,(cx-8,cy-4,cx+8,cy+9),dark,lip,1.1)
    else:raise ValueError(kind)
    tapered(im,cp((-7,12),(-2,13,3,13,7,11)),'#edb898',.65,.26)
    return im

def anatomical_hand(kind):
    im=I.canvas()
    # Mature hand: separate tapering fingers and thumb, fine nail geometry,
    # knuckle planes; exact original wrist and index contact pin retained.
    if kind=='point':
        outline=C((401,735),(397,743,398,751,403,756),(410,760,412,770,415,778),
          (416,784,420,788,424,785),(428,783,427,777,424,770),(422,764,419,760,419,756),
          (425,762,429,763,432,760),(436,763,441,759,439,754),(445,754,446,749,441,745),
          (438,739,431,734,423,732),(415,730,406,731,401,735))
    elif kind=='open':
        outline=C((401,735),(398,742,397,749,391,754),(386,759,387,765,393,764),
          (399,761,401,756,404,756),(400,770,401,784,406,786),(411,785,413,778,414,770),
          (415,784,422,789,426,781),(429,776,428,770,429,766),(433,778,439,778,441,772),
          (442,766,439,761,439,758),(444,766,451,763,450,758),(446,749,438,739,425,732),
          (415,730,406,731,401,735))
    elif kind=='half':
        outline=C((401,735),(397,742,398,751,403,760),(405,770,412,778,417,775),(421,772,420,767,418,765),
          (422,773,430,776,434,771),(437,775,443,773,444,768),(447,769,451,765,450,760),
          (445,750,438,738,425,732),(415,730,406,731,401,735))
    else:
        outline=C((401,735),(397,743,398,754,404,766),(409,775,416,779,422,775),(426,779,433,778,436,773),
          (442,774,446,768,444,762),(449,758,446,751,441,745),(437,738,430,733,422,732),(414,730,406,731,401,735))
    gradient(im,outline,('#b47b69','#e6b08d'));stroke(im,outline,'#65454f',1.1)
    wash(im,(392,745,426,780),(135,85,88,75),8);wash(im,(408,733,445,769),(255,203,153,67),8)
    # Distinct thumb fold and knuckle planes, finer contact lines.
    tapered(im,C((404,745),(412,741,422,744,428,748)),'#f0c59f',.95,.3)
    tapered(im,C((405,756),(409,759,413,764,415,769)),'#976258',.85,.3)
    if kind=='point':
        tapered(im,C((418,774),(420,778,420,781,421,783)),'#ad7a69',.65,.25)
        tapered(im,C((418,756),(424,760,427,762,431,760)),'#956158',.95,.35)
        tapered(im,C((428,750),(432,754,436,756,439,754)),'#956158',.75,.3)
        oval(im,(418.5,779,423,783),'#e6b298','#a87b70',.35)
    elif kind=='open':
        for p in (C((405,758),(409,762,411,765,414,770)),C((417,755),(422,761,426,765,429,766)),C((429,750),(435,755,440,757,442,758))):tapered(im,p,'#97635b',.65,.25)
        for x,y in [(405,779),(421,781),(436,770),(447,758)]:oval(im,(x-1.8,y-2.3,x+1.8,y+1.6),'#e6b298','#ab7e72',.32)
    else:
        for p in (C((409,757),(414,763,418,767,418,772)),C((423,752),(429,758,433,763,434,769)),C((435,748),(440,754,443,758,444,762))):tapered(im,p,'#98655d',.75,.25)
        for x,y in [(416,771),(432,769),(442,766)]:oval(im,(x-1.4,y-1.8,x+1.45,y+1.2),'#e9b99d','#a67b70',.3)
    return im

def left_grip_hand():
    im=I.canvas()
    p=C((173,710),(170,718,172,728,178,736),(184,742,190,746,196,742),(201,743,205,738,204,733),
       (209,732,209,726,205,722),(206,718,202,712,195,707),(185,702,177,705,173,710))
    gradient(im,p,('#ae7667','#e8b28d'));stroke(im,p,'#654950',1.15)
    wash(im,(169,720,192,747),(140,87,81,63),6)
    tapered(im,C((177,716),(184,712,193,715,198,720)),'#f0c59e',.9,.3)
    for p in (C((181,726),(187,731,190,733,194,733)),C((187,717),(193,720,198,725,200,729)),C((193,737),(198,737,202,734,204,733))):tapered(im,p,'#956158',.8,.3)
    for x,y in [(196,721),(202,727),(200,737)]:oval(im,(x-1.5,y-1.8,x+1.5,y+1.3),'#e3b09a','#ad7d70',.35)
    return im

def refined_torso():
    im=base.torso();wash(im,(67,531,222,963),(18,41,65,70),40);wash(im,(290,520,422,863),(255,190,127,68),32)
    for p,col,w0,w1 in [
      (C((172,538),(163,563,159,592,153,615)),'#d1c1a3',.9,.3),
      (C((124,634),(125,674,130,699,140,711)),'#254d66',1.2,.3),
      (C((145,775),(153,804,156,836,157,865)),'#2b5568',.9,.25),
      (C((330,539),(351,573,358,602,359,633)),'#e3c79c',.9,.3),
      (C((360,712),(348,740,353,772,365,802)),'#234f65',1.1,.3),
      (C((303,816),(328,852,350,890,374,927)),'#d6b38e',.7,.2)]:
        tapered(im,p,col,w0,w1)
    return im

def refined_right_sleeve():
    im=base.right_sleeve();alpha=im.getchannel('A')
    wash(im,(331,540,390,738),(21,54,76,63),18);wash(im,(398,588,444,755),(255,201,136,55),18)
    for p,col,w0,w1 in [
      (C((355,548),(366,575,382,604,390,628)),'#a5c2bb',.8,.25),
      (C((389,650),(399,646,410,649,416,654)),'#2d596e',1.1,.25),
      (C((397,664),(406,663,416,665,420,670)),'#81adad',.65,.2),
      (C((415,686),(422,702,424,716,425,728)),'#d0c6a5',.85,.25)]:
        tapered(im,p,col,w0,w1)
    im.putalpha(alpha);return im

def refined_map():
    im=base.map_art();wash(im,(155,642,290,735),(255,224,163,63),16)
    # Faint paper fibres and crosshatch along the fold, deterministic.
    for i in range(17):
        x=164+(i*17)%117;y=657+(i*23)%74
        stroke(im,[(x,y),(x+2.5,y+.5)],'#c2a77e',.35)
    return im

def refined_stage():
    im=base.stage();wash(im,(322,130,538,690),(126,178,201,52),55)
    wash(im,(0,750,540,960),(172,116,76,50),45)
    return im

def write_replace(path,fn,crop=None):
    # All edits are within the generator's new output directory only.
    t=path.with_name(path.stem+'-refined-temp.png')
    if crop is None:I.save(fn(),t)
    else:base.save_crop(fn,t,crop)
    t.replace(path)

def refine(folder):
    out=Path(folder)
    source=out/'dialogue-portrait-scene.json'
    if not source.is_file():raise ValueError('generate fresh dialogue source first')
    for name,fn in [('stage-far',refined_stage),('torso-art',refined_torso),('sleeve-art',refined_right_sleeve),
      ('map-art',refined_map),('left-hand-art',left_grip_hand)]:
        write_replace(out/(name+'.png'),fn)
    for n in ('rest','half','point','open'):write_replace(out/f'hand-{n}.png',lambda n=n:anatomical_hand(n))
    for pose in ('attentive','front'):
        write_replace(out/f'head-{pose}.png',lambda pose=pose:mature_head(pose))
        for n in ('neutral','look-right','look-left','half','closed','wonder','look-down'):
            write_replace(out/f'eyes-{pose}-{n}.png',lambda n=n,pose=pose:mature_eyes(pose,n),CROPS['eyes'])
        for n in ('neutral','raised','concerned'):
            write_replace(out/f'brows-{pose}-{n}.png',lambda n=n,pose=pose:mature_brows(pose,n),CROPS['brows'])
        for n in list('ABCDEFGHX')+['pressed','thoughtful','resolved']:
            write_replace(out/f'mouth-{pose}-{n}.png',lambda n=n,pose=pose:mature_mouth(pose,n),CROPS['mouth'])
    doc=json.loads(source.read_text())
    # Set actual opening portrait to thoughtful downward gaze, not generic
    # forward-looking existing art; actor retains all exact position transforms.
    for r in doc['layers']:
        if r['id']=='eyes-art':r['asset']='eyes-attentive-look-down.png'
        if r['id']=='brows-art':r['asset']='brows-attentive-concerned.png'
        if r['id']=='mouth-art':r['asset']='mouth-attentive-pressed.png'
    source.write_text(json.dumps(doc,indent=2)+'\n')
    s=Scene(source);spec=base.right_mesh_spec();anchors=[{**a,'vertex':a['section']*spec['columns']+a['column']} for a in spec['anchors']]
    report=_verify(s,'sleeve-art',anchors,spec['test_poses']);(out/'mesh-report.json').write_text(json.dumps(report,indent=2)+'\n')
    s.frame(0).save(out/'attentive-preview.png')
    front=copy.deepcopy(doc)
    swap={'head-art':'head-front.png','eyes-art':'eyes-front-neutral.png','brows-art':'brows-front-neutral.png','mouth-art':'mouth-front-resolved.png','hand-art':'hand-open.png'}
    for r in front['layers']:
        if r['id'] in swap:r['asset']=swap[r['id']]
    f=out/'dialogue-front-scene.json';f.write_text(json.dumps(front,indent=2)+'\n');Scene(f).frame(0).save(out/'front-preview.png')
    contract=json.loads((out/'dialogue-model-sheet.json').read_text())
    contract['pose_states']['attentive']={'head-art':'head-attentive.png','eyes-art':'eyes-attentive-look-down.png','brows-art':'brows-attentive-concerned.png','mouth-art':'mouth-attentive-pressed.png'}
    contract['pose_states']['front']={'head-art':'head-front.png','eyes-art':'eyes-front-neutral.png','brows-art':'brows-front-neutral.png','mouth-art':'mouth-front-resolved.png'}
    contract['expressions']={pose:{'down':f'eyes-{pose}-look-down.png','pressed':f'mouth-{pose}-pressed.png','thoughtful':f'mouth-{pose}-thoughtful.png','resolved':f'mouth-{pose}-resolved.png'} for pose in ('attentive','front')}
    for n,pt in [('map-art',contract['map_target']),('map-art',contract['left_grip']),('left-hand-art',contract['left_grip']),('hand-point',contract['point_tip']),
                  ('hand-point',contract['pivots']['right-hand']),('head-attentive',contract['pivots']['head']),('head-front',contract['pivots']['head'])]:
        with Image.open(out/(n+'.png')) as im:
            value=im.getpixel(tuple(round(v) for v in pt))[3]
            if value<128:raise ValueError('refined art loses anchor '+n+str(pt)+str(value))
    (out/'dialogue-model-sheet.json').write_text(json.dumps(contract,indent=2)+'\n')
    return source

def make(folder):
    base.make(folder);return refine(folder)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--existing-base',action='store_true');a=p.parse_args()
    print(refine(a.folder) if a.existing_base else make(a.folder))
