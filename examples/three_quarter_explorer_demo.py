"""Independently inked three-quarter native explorer model-sheet and lantern shot."""
from __future__ import annotations
import argparse,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageColor
from anime_engine.native_ink import NativeInk
from anime_engine.core import Scene
from examples.registration_portrait_demo import curve

W,H,FPS=1080,1920,24
I=NativeInk(W,H,2,(0,0),supersample=2)
INK='#202334';DARK='#17253e';SKIN='#d99d78';RIM='#ffd6a0';GOLD='#f3c782'
HEAD=(235,515);TORSO=(222.5,645)
UPPER=(330,565);ELBOW=(360,690);WRIST=(385,557.5)
LAMP=(431,570);PIN=(407.5,517.5)

def C(start,*segments):return curve(start,*segments)
def shape(im,p,c,outline=None,w=1):I.shape(im,p,c,outline,w)
def stroke(im,p,c,w=1):I.stroke(im,p,c,w)
def oval(im,b,c,outline=None,w=1):I.oval(im,b,c,outline,w)
def gradient(im,pts,colors,axis='x'):
    # Paint a clipped native-scale gradient inside explicit authored path.
    xy=I.points(pts);xs=[q[0] for q in xy];ys=[q[1] for q in xy]
    x0,y0=max(0,min(xs)),max(0,min(ys));x1,y1=min(im.width,max(xs)+1),min(im.height,max(ys)+1)
    if x1<=x0 or y1<=y0:return
    mask=Image.new('L',(x1-x0,y1-y0));ImageDraw.Draw(mask).polygon([(x-x0,y-y0) for x,y in xy],fill=255)
    patch=Image.new('RGBA',mask.size);d=ImageDraw.Draw(patch)
    a,b=[ImageColor.getrgb(c) if isinstance(c,str) else c for c in colors]
    n=(patch.width if axis=='x' else patch.height)
    for k in range(n):
        t=k/max(1,n-1);rgb=tuple(round(v+(u-v)*t) for v,u in zip(a,b))+(255,)
        if axis=='x':d.line((k,0,k,patch.height),fill=rgb)
        else:d.line((0,k,patch.width,k),fill=rgb)
    patch.putalpha(mask);im.alpha_composite(patch,(x0,y0))

def background():
    im=I.canvas();gradient(im,[(0,0),(540,0),(540,960),(0,960)],('#14253c','#3a3a4a'),'y')
    # Distinct observatory doorway and stonework, deliberately abstracted.
    doorway=C((297,760),(297,560,297,348,297,250),(297,164,350,111,418,111),(486,111,525,169,525,250),(525,430,525,600,525,760))
    gradient(im,doorway,('#294259','#17273a'),'x');stroke(im,doorway,'#667b87',5);stroke(im,doorway,'#26374a',10)
    inner=C((314,740),(314,550,314,350,314,250),(314,172,358,133,418,133),(471,133,508,180,508,250),(508,420,508,610,508,740))
    stroke(im,inner,'#77868c',1.1)
    for x,y in [(344,183),(386,163),(447,161),(488,184)]:oval(im,(x-2,y-2,x+2,y+2),'#94adbb')
    for y in (272,405,540,680,820):stroke(im,[(0,y),(540,y)],'#465463',1.1)
    # Window moon blue rim and mist.
    oval(im,(370,178,451,259),'#8aa7b5');oval(im,(391,161,463,244),'#263e53')
    shape(im,[(314,476),(355,408),(382,447),(430,382),(467,419),(508,395),(508,560),(314,560)],'#30485f')
    shape(im,[(314,525),(366,463),(402,496),(452,442),(508,498),(508,580),(314,580)],'#283a50')
    return im

def atmosphere():
    im=I.canvas()
    for x,y,r,a in [(347,398,1.6,100),(472,455,2.4,85),(392,328,1.7,100),(485,678,2.2,120),(367,712,1.4,100),(312,110,1.2,100),(467,284,1.6,90),(329,575,1.3,95)]:
        oval(im,(x-r,y-r,x+r,y+r),(236,192,134,a))
    return im

def body():
    im=I.canvas()
    # Torso angled right. Shoulder line and asymmetric coat panels describe a
    # physical turn rather than reusing the prior front sprite.
    neck=C((173,428),(187,467,191,492,177,518),(199,551,243,553,269,516),(246,484,246,457,252,430),(222,417,193,418,173,428))
    gradient(im,neck,('#ad715d','#eeb788'));stroke(im,neck,INK,1.5)
    shape(im,C((189,472),(212,491,238,488,249,466),(248,490,253,503,264,516),(233,528,213,524,192,509),(190,496,189,482,189,472)),'#a16656')
    coat=C((104,545),(133,530,159,524,177,510),(208,542,246,544,269,510),(293,514,317,532,336,552),(378,587,386,643,371,710),(361,801,386,891,393,959),(254,971,99,974,22,959),(29,855,44,766,48,684),(53,617,69,569,104,545))
    gradient(im,coat,('#22445a','#58a0a0'));stroke(im,coat,INK,2)
    shape(im,[(178,514),(219,555),(269,514),(304,958),(146,958)],'#24394c',INK,1.8)
    shape(im,C((105,548),(134,539,164,528,178,511),(165,576,160,617,153,664),(143,740,139,881,150,959),(93,967,45,966,24,958),(35,849,46,743,48,684),(58,606,75,565,105,548)),'#397984')
    shape(im,C((268,513),(290,519,320,538,338,556),(359,600,362,666,348,721),(339,792,362,896,371,960),(326,963,286,963,275,960),(281,821,260,667,268,513)),'#245668')
    # Painterly fabric light with deliberately irregular crease panels.
    shape(im,[(68,585),(108,550),(154,544),(112,613),(95,734),(66,779),(80,676)],'#5b989a')
    shape(im,[(287,537),(328,558),(351,610),(323,593),(303,680),(285,703),(304,615)],'#437f87')
    shape(im,[(104,551),(180,514),(219,555),(174,642),(158,605),(139,659),(124,593)],'#76aaa7',INK,1.9)
    shape(im,[(269,513),(336,552),(311,593),(307,664),(279,613),(264,659),(219,555)],'#558e94',INK,1.9)
    stroke(im,C((126,552),(150,539,169,531,178,521)),'#b4cfc0',1.8)
    stroke(im,C((273,522),(294,533,317,541,333,556)),RIM,1.7)
    stroke(im,[(220,559),(231,959)],'#6e8d93',1.4)
    for y in (624,706,788,870):
        oval(im,(215,y-4,223,y+4),'#8d744f','#253c48',1);oval(im,(216,y-3,220,y+1),GOLD)
    # Cross body leather strap, stitched edges and brass buckle.
    strap=C((113,597),(152,634,206,702,257,783),(293,835,319,885,352,947), (339,957,331,961,324,958),(292,889,262,841,224,785),(175,714,136,656,100,615))
    gradient(im,strap,('#5b4d4b','#b89270'));stroke(im,strap,INK,1.3)
    stroke(im,C((111,610),(160,660,213,738,253,800),(288,854,319,908,337,951)),'#dab38a',1)
    for k in range(23):
        x=116+k*8.1;y=614+k*14.6;stroke(im,[(x,y),(x+2.3,y+3)],'#dfc196',.8)
    shape(im,[(91,757),(146,770),(140,832),(82,822)],'#306b7b',INK,1.4)
    stroke(im,[(92,764),(146,777)],'#a4b8ac',1.2)
    for pts in [[(60,674),(78,704),(80,737)],[(63,687),(94,717),(97,747)],[(307,721),(324,745),(330,781)],[(293,827),(321,850),(337,892)]]:
        stroke(im,pts,'#4c8290',1.2)
    return im

def head_base(up=False):
    im=I.canvas()
    # Hair silhouette genuinely re-inked in alternate orientation: tilted-up
    # crown and lifted chin, neck pivot retained; no rotated old PNG.
    if not up:
        hair=C((109,486),(67,443,54,340,67,245),(69,157,125,99,214,95),(280,87,329,132,347,193),(377,247,351,318,357,386),(361,438,347,483,376,522),(340,548,295,548,272,524),(228,541,197,547,151,525),(130,532,103,525,109,486))
        face=C((164,217),(191,194,234,191,271,205),(299,216,321,244,322,275),(322,294,322,307,337,322),(350,335,348,344,333,348),(330,354,335,360,333,367),(328,372,329,382,321,390),(311,411,288,433,263,443),(235,451,207,440,184,418),(157,395,145,370,143,338),(136,303,140,248,164,217))
        fringe=C((79,254),(76,168,131,108,211,105),(278,98,325,139,343,191),(353,216,346,246,327,272),(320,242,303,226,278,216),(252,238,231,235,204,225),(174,249,147,258,130,282),(127,300,119,322,105,331),(94,301,85,279,79,254))
    else:
        hair=C((107,493),(65,435,51,335,70,231),(83,147,145,85,224,87),(289,84,341,123,357,180),(381,242,353,306,359,380),(364,429,348,481,375,520),(341,546,299,549,270,523),(228,542,192,545,150,525),(125,534,100,527,107,493))
        face=C((165,203),(193,178,238,181,273,192),(302,204,324,230,327,261),(330,282,335,292,350,306),(361,316,357,325,342,331),(337,337,342,345,339,353),(334,361,334,371,326,379),(313,401,288,423,262,435),(235,446,207,435,181,413),(157,391,145,366,143,333),(137,295,142,236,165,203))
        fringe=C((78,251),(79,162,143,96,223,97),(289,94,336,131,350,181),(360,209,351,239,335,259),(327,235,307,216,281,207),(250,225,230,221,205,213),(175,237,148,245,130,268),(127,285,118,306,104,318),(93,295,83,273,78,251))
    gradient(im,hair,('#26364e','#1d263c'));stroke(im,hair,INK,2.3)
    # Hair deep masses and irregular highlight strands.
    shape(im,C((82,280),(82,380,104,455,143,498),(166,522,187,529,210,522),(172,470,163,413,156,359),(151,296,127,265,111,272),(95,269,87,274,82,280)),'#30435d')
    stroke(im,C((88,289),(90,363,109,440,146,484),(160,503,175,513,195,518)),'#6e8d9f',1.5)
    stroke(im,C((97,334),(107,408,126,453,154,481)),'#536a86',1)
    # Visible ear placed behind face on near side with independent earring.
    ear=C((148,301),(125,289,118,310,126,338),(132,359,146,373,158,360),(164,341,159,321,148,301))
    gradient(im,ear,('#b77763','#ebb68b'));stroke(im,ear,INK,1.5)
    stroke(im,C((138,310),(132,323,138,343,150,345)),'#945852',1.2)
    # Face broad near cheek, narrow far plane and defined lifted nose.
    gradient(im,face,('#ba8069','#f3bc90'));stroke(im,face,INK,1.8)
    dy=-11 if up else 0
    shape(im,C((166,231+dy),(150,260+dy,148,299+dy,155,332+dy),(164,368+dy,181,407+dy,214,429+dy),(230,439+dy,250,442+dy,263,440+dy),(223,441+dy,194,410+dy,180,372+dy),(165,336+dy,164,276+dy,166,231+dy)),'#c28a72')
    shape(im,C((302,267+dy),(316,284+dy,317,310+dy,332,325+dy),(342,332+dy,341,337+dy,334,341+dy),(324,344+dy,318,340+dy,312,337+dy),(306,326+dy,307,310+dy,302,267+dy)),'#e9ad81')
    stroke(im,C((312,291+dy),(313,311+dy,325,326+dy,337,333+dy),(334,340+dy,329,341+dy,325,339+dy)),'#9d6a5b',1.25)
    stroke(im,C((318,332+dy),(321,335+dy,325,336+dy,330,335+dy)),RIM,.9)
    shape(im,C((181,343+dy),(202,339+dy,225,345+dy,235,357+dy),(219,369+dy,191,368+dy,178,359+dy),(177,353+dy,178,347+dy,181,343+dy)),'#cc947b')
    for x,y,r in [(190,354,1),(199,350,1.3),(209,351,1),(218,354,.8),(306,348,.9)]:oval(im,(x-r,y+dy-r,x+r,y+dy+r),'#9e6559')
    # Deliberate warm highlight edge on jaw and bridge facing lantern.
    stroke(im,C((327,366+dy),(321,388+dy,298,416+dy,268,435+dy)),RIM,1.4)
    stroke(im,C((300,266+dy),(312,285+dy,312,305+dy,320,316+dy)),'#ffe1b3',.9)
    gradient(im,fringe,('#25334b','#3a4b66'));stroke(im,fringe,INK,2.5)
    shape(im,C((84,245),(93,179,141,126,208,113),(172,139,142,167,126,203),(108,219,94,237,84,259)),'#496681')
    shape(im,C((218,107),(276,109,319,144,335,186),(304,157,267,141,238,137),(227,128,221,118,218,107)),'#52677e')
    for p,col,w in [
        (((92,229),(114,164,158,133,209,119)),'#91b2bd',1.4),(((103,232),(130,178,170,150,198,136)),'#64849d',.9),
        (((223,114),(270,114,316,153,334,182)),'#c3b49a',1.25),(((231,124),(272,134,305,157,327,184)),'#8398a9',.8),
        (((299,184),(323,206,327,224,326,245)),'#879aa7',.8),
        (((109,285),(106,322,124,362,138,375)),'#627f97',.8)]:
        stroke(im,C(p[0],tuple(v for pt in p[1:] for v in pt)),col,w)
    # Original gold hairpins, near ear hoop, subtle warm reflected light.
    stroke(im,[(305,190+dy),(323,211+dy)],GOLD,3.2);stroke(im,[(301,199+dy),(319,220+dy)],'#ffe2a4',1.9)
    oval(im,(139,346,158,373),None,'#a97d49',3);stroke(im,C((147,346),(159,348,161,368,149,373)),GOLD,2)
    oval(im,(145,346,149,351),'#fff0bf')
    return im

def eyes(kind,up=False):
    im=I.canvas();dy=-11 if up else 0
    # Asymmetric eyelids intentionally encode a three-quarter head: nearer eye
    # is wider, far eye narrowed by perspective, both gaze toward lantern.
    near=(177,281+dy,242,315+dy);far=(276,285+dy,310,311+dy)
    for x0,y0,x1,y1 in (near,far):
        w=x1-x0;h=y1-y0;mid=(y0+y1)/2
        if kind=='closed':
            stroke(im,C((x0,mid),(x0+w*.3,mid+8,x0+w*.7,mid+7,x1,mid)),INK,2);continue
        top=y0+4 if kind=='half' else y0-4 if kind=='surprise' else y0
        eye=C((x0,mid),(x0+w*.21,top,x0+w*.69,top,x1,mid),(x0+w*.75,y1,x0+w*.23,y1,x0,mid))
        shape(im,eye,'#f2e3cf',INK,1.4)
        cx=x0+w*(.64 if kind in ('look-right','surprise','half') else .52)
        cy=mid+(1 if up else 4);rx=w*.18;ry=h*.32
        oval(im,(cx-rx,cy-ry,cx+rx,cy+ry),'#397985','#254453',1)
        oval(im,(cx-rx*.53,cy-ry*.66,cx+rx*.6,cy+ry*.66),'#1c3546')
        for n in range(10):
            a=.2+math.pi*.75*n/9;stroke(im,[(cx+rx*.67*math.cos(a),cy+ry*.65*math.sin(a)),(cx+rx*.92*math.cos(a),cy+ry*.92*math.sin(a))],'#8dc1b9',.35)
        oval(im,(cx-rx*.6,cy-ry*.68,cx-rx*.15,cy-ry*.25),'#fff4db');oval(im,(cx+rx*.25,cy+ry*.25,cx+rx*.48,cy+ry*.48),'#cde0d0')
        # Reapply lids; upper eyeliner and outer lashes.
        stroke(im,C((x0,mid),(x0+w*.21,top,x0+w*.69,top,x1,mid)),INK,2.1)
        stroke(im,[(x0,mid),(x0-3,mid-4)],INK,1.3)
        stroke(im,C((x0+2,mid+1),(x0+w*.23,y1,x0+w*.74,y1,x1-2,mid+1)),'#9c6b60',.65)
        if kind=='half':shape(im,C((x0,mid),(x0+w*.21,top,x0+w*.69,top,x1,mid),(x0+w*.68,mid-1,x0+w*.3,mid-1,x0,mid)),SKIN)
    return im

def brows(kind,up=False):
    im=I.canvas();dy=-11 if up else 0;raiseby=-7 if kind=='raised' else -3 if kind=='curious' else 0
    for p in [C((178,270+dy+raiseby),(193,257+dy+raiseby,225,256+dy+raiseby,241,268+dy+raiseby)),
              C((275,274+dy+raiseby),(283,263+dy+raiseby,301,264+dy+raiseby,309,275+dy+raiseby))]:
        stroke(im,p,'#4b3946',3);stroke(im,p,'#674b4e',.7)
    return im

def mouth(kind,up=False):
    im=I.canvas();dy=-11 if up else 0
    if kind=='wonder':
        shape(im,C((283,387+dy),(294,381+dy,306,383+dy,314,389+dy),(310,403+dy,290,404+dy,283,387+dy)),'#704656','#8f5856',1.1)
        shape(im,[(287,388+dy),(310,389+dy),(306,393+dy),(289,392+dy)],'#f2d8bf')
        oval(im,(293,397+dy,308,401+dy),'#ba7772')
    else:
        stroke(im,C((281,386+dy),(293,391+dy,305,392+dy,315,384+dy)),'#84505a',1.8)
        stroke(im,C((291,397+dy),(300,398+dy,307,395+dy,310,392+dy)),'#f3bc92',.75)
    return im

def sleeve():
    im=I.canvas()
    # Bent elbow and lifted wrist in bind pose, independent drawing with
    # actual continuous anatomy. Forearm reaches upwards around the lantern.
    outline=C((326,545),(348,546,364,573,369,599),(372,624,377,657,379,671),(390,664,392,630,389,610),
       (380,586,373,569,372,553),(370,540,382,529,395,534),(408,540,416,553,416,568),
       (424,611,423,674,399,704),(377,731,341,720,330,699),(316,674,307,619,303,590),(303,563,312,548,326,545))
    gradient(im,outline,('#24546a','#6aada9'));stroke(im,outline,INK,2)
    shape(im,C((329,565),(342,584,349,619,353,651),(357,674,364,696,381,699),(394,700,409,666,411,634),(407,670,394,704,377,711),(353,718,338,695,330,670),(321,637,316,591,329,565)),'#306d7b')
    stroke(im,C((339,565),(352,601,358,642,365,671),(370,693,382,700,394,684),(405,665,410,616,405,581)),'#a4b5a7',1.5)
    stroke(im,C((348,662),(354,674,363,679,370,677)),'#456d78',1.2)
    stroke(im,C((344,674),(355,690,367,696,378,691)),'#6ea4a6',1.4)
    cuff=C((372,550),(374,538,383,533,395,535),(407,537,415,547,416,559),(408,570,390,575,378,570),(376,562,373,556,372,550))
    gradient(im,cuff,('#26485e','#508991'));stroke(im,cuff,INK,1.7);stroke(im,[(380,553),(410,557)],RIM,1.2)
    return im

def hand():
    im=I.canvas()
    # Hand rotated in bind artwork: thumb and separated curled fingers wrap
    # brass handle at the exact shared pin [407.5,517.5].
    outline=C((377,551),(377,536,375,523,384,510),(390,501,397,498,404,502),
       (413,504,416,511,414,517),(421,516,425,523,421,529),(427,531,428,538,421,542),
       (415,546,408,546,404,550),(399,558,391,565,382,560),(378,558,377,555,377,551))
    gradient(im,outline,('#b67c65','#f1b68b'));stroke(im,outline,INK,1.8)
    shape(im,C((383,526),(389,521,396,520,403,522),(414,528,410,539,405,543),(398,549,390,553,386,551),(382,543,381,535,383,526)),'#c68c6d')
    stroke(im,C((387,511),(396,507,405,510,408,517)),'#f8d1a3',1.1)
    for p in [C((402,518),(407,519,413,520,416,523)),C((403,528),(410,528,416,531,421,533)),C((400,537),(407,539,412,539,417,539))]:
        stroke(im,p,'#945b4f',1.15)
    for x,y in [(409,513),(417,524),(420,534)]:oval(im,(x-1,y-2,x+2,y+2),'#edb895')
    stroke(im,C((380,540),(381,551,387,557,392,557)),RIM,.8)
    return im

def lantern():
    im=I.canvas();x,y=LAMP
    # The upper handle is a real separate silhouette; hand overlaps left arc.
    oval(im,(x-26,y-57,x+27,y-18),None,'#71604d',7)
    oval(im,(x-25,y-56,x+26,y-19),None,GOLD,2)
    # Explicit brass handle extension under hand contact.
    stroke(im,C((405,519),(410,511,417,511,425,513)),GOLD,4)
    top=[(x-42,y-28),(x+41,y-28),(x+33,y-42),(x-31,y-42)]
    gradient(im,top,('#715448','#ecc580'));stroke(im,top+[top[0]],'#384045',1.3)
    frame=[(x-39,y-27),(x+38,y-27),(x+29,y+57),(x-29,y+57)]
    gradient(im,frame,('#455766','#b18b60'));stroke(im,frame,'#233747',1.4)
    glass=[(x-26,y-18),(x+25,y-18),(x+19,y+42),(x-19,y+42)]
    gradient(im,glass,('#986f48','#ffe6a7'),'y');stroke(im,glass,'#bd9257',1.5)
    shape(im,[(x-19,y-14),(x+17,y-14),(x+11,y+36),(x-13,y+36)],'#e9bb71')
    oval(im,(x-8,y-6,x+8,y+29),'#fff2b9');oval(im,(x-4,y+1,x+4,y+29),'#ffffdb')
    for x1,x2 in ((x-33,x-25),(x+33,x+25)):
        stroke(im,[(x1,y-22),(x2,y+46)],'#b89360',5);stroke(im,[(x1+1,y-20),(x2+1,y+44)],GOLD,1.1)
    base=[(x-32,y+45),(x+31,y+45),(x+40,y+61),(x-40,y+61)]
    gradient(im,base,('#584e4b','#bb9360'));stroke(im,base+[base[0]],'#2f383d',1.5)
    stroke(im,[(x-30,y+48),(x+30,y+48)],RIM,1)
    return im

def glow():
    im=I.canvas();x,y=LAMP
    for r,a,blur in [(115,38,24),(70,73,18),(38,105,10)]:
        layer=I.canvas();oval(layer,(x-r,y-r,x+r,y+r),(255,180,82,a));im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur*I.ss)))
    return im

def foreground():
    im=I.canvas()
    # Foreground architecture edge deliberately soft, not a flat overlay.
    shape(im,[(0,0),(35,0),(27,245),(18,517),(36,790),(30,960),(0,960)],(15,27,40,165))
    return im.filter(ImageFilter.GaussianBlur(6*I.ss))

def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    entries=[('stage-far',background),('stage-mid',atmosphere),('torso-art',body),('head-down',lambda:head_base(False)),('head-up',lambda:head_base(True)),
      ('sleeve-art',sleeve),('hand-grip',hand),('lantern',lantern),('lantern-glow',glow),('foreground',foreground)]
    for variant,up in [('down',False),('up',True)]:
        for n in ('neutral','look-right','half','closed','surprise'):entries.append((f'eyes-{variant}-{n}',lambda n=n,up=up:eyes(n,up)))
        for n in ('neutral','raised','curious'):entries.append((f'brows-{variant}-{n}',lambda n=n,up=up:brows(n,up)))
        for n in ('neutral','wonder'):entries.append((f'mouth-{variant}-{n}',lambda n=n,up=up:mouth(n,up)))
    for name,fn in entries:I.save(fn(),out/(name+'.png'))
    # Alias familiar down-facing variant names; independent up cels explicit.
    import shutil
    for n in ('neutral','look-right','half','closed','surprise'):shutil.copyfile(out/f'eyes-down-{n}.png',out/f'eyes-{n}.png')
    for n in ('neutral','raised','curious'):shutil.copyfile(out/f'brows-down-{n}.png',out/f'brows-{n}.png')
    for n in ('neutral','wonder'):shutil.copyfile(out/f'mouth-down-{n}.png',out/f'mouth-{n}.png')
    controls=[('torso',TORSO,None),('head',HEAD,'torso'),('right-upper',UPPER,'torso'),('right-lower',ELBOW,'right-upper'),('right-hand',WRIST,'right-lower'),('lantern-control',LAMP,'right-hand')]
    rows=[]
    for name,p,parent in controls:
        x,y=I.point(p);r={'id':name,'pivot':[x,y],'transform':{'x':x,'y':y}}
        if parent:r['parent']=parent
        rows.append(r)
    for name in ('depth-far','depth-mid',' foreground'):
        rows.append({'id':name.strip()})
    # Bent sleeve follows upper control as an authored pose; keep elbow local
    # fixed in this insert and move shoulder/whole torso for a motivated lift.
    art=[('stage-far','stage-far','depth-far',-20),('stage-mid','stage-mid','depth-mid',-19),('torso-art','torso-art','torso',0),
         ('head-art','head-down','head',1),('eyes-art','eyes-down-look-right','head',2),('brows-art','brows-down-curious','head',3),('mouth-art','mouth-down-neutral','head',4),
         ('sleeve-art','sleeve-art','right-upper',5),('lantern-glow','lantern-glow','lantern-control',5.5),('lantern-art','lantern','lantern-control',6),('hand-art','hand-grip','right-hand',7),('foreground-art','foreground','foreground',20)]
    for name,asset,parent,z in art:
        r={'id':name,'asset':asset+'.png','parent':parent,'z':z}
        if name=='lantern-glow':r['transform']={'opacity':.15}
        rows.append(r)
    doc={'version':1,'canvas':{'width':W,'height':H,'fps':FPS,'duration':5,'background':'#14253c'},'layers':rows}
    scene=out/'three-quarter-scene.json';scene.write_text(json.dumps(doc,indent=2)+'\n')
    s=Scene(scene);s.frame(0).save(out/'neutral-preview.png')
    for row in doc['layers']:
        if row['id']=='head-art':row['asset']='head-up.png'
        if row['id']=='eyes-art':row['asset']='eyes-up-surprise.png'
        if row['id']=='brows-art':row['asset']='brows-up-raised.png'
        if row['id']=='mouth-art':row['asset']='mouth-up-wonder.png'
        if row['id']=='lantern-glow':row['transform']['opacity']=.85
    alt=out/'three-quarter-payoff.json';alt.write_text(json.dumps(doc,indent=2)+'\n');Scene(alt).frame(0).save(out/'payoff-preview.png')
    pin=tuple(round(v) for v in I.point(PIN));alphas={}
    for name in ('hand-grip','lantern'):
        with Image.open(out/(name+'.png')) as im:alphas[name]=im.getpixel(pin)[3]
    contract={'canvas':[W,H],'fps':FPS,'controls':{n:I.point(p) for n,p,_ in controls},'grip':I.point(PIN),'grip_alpha':alphas,
      'pose_variants':{'down':{'head':'head-down.png','eyes':'eyes-down-look-right.png','brows':'brows-down-curious.png','mouth':'mouth-down-neutral.png'},
                       'up':{'head':'head-up.png','eyes':'eyes-up-surprise.png','brows':'brows-up-raised.png','mouth':'mouth-up-wonder.png'}}}
    (out/'model-sheet.json').write_text(json.dumps(contract,indent=2)+'\n')
    if min(alphas.values())<128:raise ValueError('grip anchor must overlap solid source art')
    return scene

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');print(make(p.parse_args().folder))
