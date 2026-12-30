"""Original expressive native explorer dialogue portrait with registered phoneme banks."""
from __future__ import annotations
import argparse,copy,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter
from anime_engine.core import Scene
from anime_engine.mesh_strip import strip_mesh,_verify
from examples import three_quarter_explorer_demo as ink

I=ink.I;C=ink.C;shape=ink.shape;stroke=ink.stroke;oval=ink.oval;gradient=ink.gradient
INK=ink.INK;GOLD=ink.GOLD;RIM=ink.RIM
W,H,FPS=1080,1920,24
PIVOTS={'torso':(270,745),'head':(270,505),'right-upper':(355,555),'right-lower':(400,645),'right-hand':(412.5,735),
 'left-upper':(180,550),'left-lower':(150,655),'left-hand':(182.5,715),'map-control':(215,700)}
TARGET=(265,680);LEFT_GRIP=(182.5,725);TIP=(421,782)
CROPS={'eyes':(330,525,790,690),'brows':(330,470,790,575),'mouth':(430,760,730,900)}

def stage():
    im=I.canvas();gradient(im,[(0,0),(540,0),(540,960),(0,960)],('#14243c','#3c4a5a'),'y')
    # Off-centre vaulted window and shelf; visual attention leads to face/map.
    arch=C((329,690),(329,510,329,334,329,260),(329,182,372,129,422,129),(476,129,518,182,518,260),(518,430,518,590,518,690))
    gradient(im,arch,('#213d56','#34556b'));stroke(im,arch,'#1c3048',9);stroke(im,arch,'#718793',3)
    oval(im,(379,181,447,249),'#b4ccd1');oval(im,(401,170,452,237),'#2c4960')
    shape(im,[(329,505),(371,433),(397,466),(444,400),(478,448),(518,420),(518,690),(329,690)],'#36536b')
    shape(im,[(329,566),(380,502),(419,534),(468,470),(518,518),(518,690),(329,690)],'#294459')
    for x,y,r in [(355,282,1.5),(428,298,1),(487,337,1.5),(369,384,1.3)]:oval(im,(x-r,y-r,x+r,y+r),'#9db7c3')
    for y in (310,445,595,735):stroke(im,[(0,y),(540,y)],'#42596a',1)
    return im

def shelf():
    im=I.canvas()
    shape(im,[(0,218),(103,218),(103,742),(0,742)],'#253b50','#506471',2)
    for y in (350,478,610,742):shape(im,[(0,y),(103,y),(103,y+11),(0,y+11)],'#182d42','#5d7180',.7)
    for x,w,h,c in [(11,13,88,'#71665d'),(27,13,107,'#38586b'),(44,17,78,'#576a77'),(65,12,95,'#846c5d'),(80,15,72,'#476775')]:
        shape(im,[(x,350-h),(x+w,350-h),(x+w,347),(x,347)],c,'#263747',.8);stroke(im,[(x+2,350-h+12),(x+w-2,350-h+12)],'#b4a68a',.6)
    for x,h in ((12,79),(32,61),(55,95)):
        shape(im,[(x,475-h),(x+15,475-h),(x+15,475),(x,475)],'#486979','#263747',.7)
    oval(im,(75,409,98,471),'#465b69','#223749',1)
    return im

def desk():
    im=I.canvas();shape(im,[(0,843),(540,843),(540,960),(0,960)],'#55463d','#273848',2)
    gradient(im,[(0,843),(540,843),(540,868),(0,868)],('#6e584b','#a68563'))
    stroke(im,[(0,845),(540,845)],'#d0ab7e',1.5);stroke(im,[(0,867),(540,867)],'#242d3b',1.8)
    return im

def torso():
    im=I.canvas()
    neck=C((223,445),(228,472,228,496,213,520),(240,551,286,551,315,520),(300,494,299,468,308,443),(280,433,250,433,223,445))
    gradient(im,neck,('#b67b67','#e9b58d'));stroke(im,neck,INK,1.6)
    shape(im,C((232,468),(253,484,283,487,303,466),(299,485,300,502,309,512),(282,526,250,519,230,501),(228,488,230,475,232,468)),'#a66d60')
    coat=C((171,530),(193,519,212,511,222,505),(249,538,285,542,312,507),(330,517,350,531,365,550),
       (399,583,411,627,402,681),(389,759,399,833,420,960),(305,970,162,970,93,960),(107,843,114,756,108,680),(104,616,123,556,171,530))
    gradient(im,coat,('#245366','#619c9b'));stroke(im,coat,INK,2.1)
    shape(im,[(222,509),(268,551),(313,509),(335,960),(199,960)],'#283a4d',INK,1.65)
    shape(im,C((171,531),(192,522,212,512,222,506),(210,569,206,617,203,666),(201,753,202,861,199,960),
       (162,966,118,964,93,960),(104,857,114,771,108,681),(111,605,132,556,171,531)),'#397b85')
    shape(im,C((312,508),(335,515,353,536,367,552),(389,600,392,654,378,707),(370,788,396,891,405,960),
       (379,965,346,965,327,960),(333,833,311,669,312,508)),'#286274')
    shape(im,[(171,532),(222,508),(268,551),(216,620),(201,591),(183,629),(171,574)],'#7ab1ad',INK,1.7)
    shape(im,[(313,507),(365,550),(343,584),(337,625),(322,592),(306,623),(268,551)],'#558f94',INK,1.7)
    stroke(im,C((176,533),(194,523,209,515,221,512)),'#bbd0c2',1.25)
    stroke(im,C((316,513),(337,524,352,537,363,552)),RIM,1.25)
    stroke(im,[(268,554),(276,958)],'#78939b',1.3)
    for y in (599,650,705,760,815):oval(im,(264,y-3,271,y+3),GOLD,'#68574d',.65)
    # Original travel strap wraps across jacket, leather highlights and buckle.
    strap=C((184,572),(219,606,258,660,301,729),(339,790,370,850,407,926),(403,936,393,941,388,938),(352,866,319,805,280,745),(241,679,197,622,174,589))
    gradient(im,strap,('#66544c','#b99674'));stroke(im,strap,INK,1.15)
    stroke(im,C((182,585),(224,632,260,689,298,750),(332,810,363,870,396,931)),'#dabe91',.8)
    for n in range(19):
        x=187+n*10;y=591+n*17;stroke(im,[(x,y),(x+2,y+3)],'#e1c49b',.65)
    shape(im,[(134,710),(179,720),(177,775),(132,764)],'#367887',INK,1)
    stroke(im,[(136,715),(177,725)],'#a6c3b5',.8)
    for p in (C((129,620),(141,643,150,672,148,692)),C((365,624),(381,656,377,690,367,712)),C((130,820),(143,848,145,875,149,901))):
        stroke(im,p,'#55959a',1.15)
    return im

def head(pose):
    im=I.canvas();front=pose=='front'
    if not front:
        hair=C((130,457),(82,418,71,330,81,236),(85,163,133,106,213,100),(283,83,361,113,397,171),
          (433,223,418,277,418,335),(421,392,408,452,434,493),(396,520,357,518,326,493),
          (286,510,237,519,205,506),(174,519,135,508,123,495),(132,483,130,467,130,457))
        face=C((165,213),(186,187,225,177,262,181),(301,180,340,198,362,226),(380,248,381,275,381,298),
          (384,312,397,324,405,335),(410,346,401,350,390,354),(385,360,390,368,386,379),
          (380,391,381,402,369,416),(349,443,321,466,289,477),(258,482,225,472,203,452),
          (174,431,157,402,148,369),(140,330,142,279,149,247),(153,231,159,219,165,213))
        fringe=C((87,254),(88,181,125,129,199,111),(266,91,344,111,382,159),(416,200,412,243,389,280),
          (377,253,359,239,331,229),(302,247,263,244,235,226),(205,247,181,255,158,280),
          (152,301,140,318,124,326),(112,304,100,279,87,254))
        ear_positions=[(142,312,165,370),(375,304,395,349)]
    else:
        hair=C((120,458),(79,417,66,332,79,233),(87,159,140,104,214,99),(286,82,362,104,405,163),
          (440,215,432,281,429,340),(431,394,420,450,441,492),(406,519,366,519,330,493),
          (288,513,239,518,202,505),(165,518,128,510,118,496),(125,482,122,468,120,458))
        face=C((153,217),(174,188,220,172,267,177),(313,172,359,187,383,216),(406,245,414,287,408,326),
          (402,371,387,410,359,438),(333,465,302,479,270,481),(238,479,206,465,180,440),
          (155,411,139,371,135,330),(130,289,137,247,153,217))
        fringe=C((85,255),(89,179,134,124,201,109),(264,90,343,105,386,152),(425,195,424,241,402,281),
          (388,255,365,240,336,226),(310,236,285,238,263,220),(234,239,207,248,181,244),
          (161,268,153,289,146,317),(131,320,112,292,100,277),(94,268,90,260,85,255))
        ear_positions=[(128,307,154,368),(393,306,419,369)]
    gradient(im,hair,('#20334f','#34465f'));stroke(im,hair,INK,2.4)
    shape(im,C((91,283),(86,367,109,432,145,468),(167,491,185,501,206,500),(180,452,165,412,158,365),
       (149,320,124,282,91,283)),'#2f435e')
    stroke(im,C((99,286),(103,371,129,441,163,472),(178,486,189,493,205,499)),'#6e8fa4',1.25)
    stroke(im,C((112,342),(123,399,145,439,169,469)),'#4c6f87',.8)
    for x0,y0,x1,y1 in ear_positions:
        ear=C((x0+2,y0+4),(x0-6,y0,x0-6,y0+23,x0+1,y0+40),(x0+8,y1,x1-2,y1,x1,y1-12),
          (x1+4,y0+22,x1-2,y0+2,x0+2,y0+4))
        gradient(im,ear,('#b87864','#eab28b'));stroke(im,ear,INK,1.3)
        stroke(im,C((x0+5,y0+12),(x0+1,y0+24,x0+8,y0+36,x0+15,y0+39)),'#945852',.95)
    gradient(im,face,('#b97f69','#efb88d'));stroke(im,face,INK,1.9)
    if front:
        shape(im,C((154,234),(137,275,139,322,150,365),(166,412,190,448,219,463),(236,473,253,479,270,480),
           (230,473,197,448,178,404),(160,365,156,288,154,234)),'#c38c73')
        shape(im,C((384,237),(401,280,402,329,388,368),(368,414,345,450,320,463),(306,472,288,479,270,480),
           (311,468,345,437,360,396),(376,353,382,281,384,237)),'#d19778')
        stroke(im,C((268,306),(265,329,258,346,262,352),(267,357,276,357,280,352)),'#9f675b',1.2)
        stroke(im,C((269,350),(272,353,276,352,279,350)),RIM,.8)
        for x,y in [(184,352),(194,354),(204,350),(335,350),(345,354),(355,352)]:oval(im,(x-1,y-1,x+1,y+1),'#a16a5b')
    else:
        shape(im,C((170,231),(154,264,151,309,158,348),(171,394,194,430,223,456),(245,470,267,477,289,475),
           (242,474,206,448,184,409),(165,369,164,286,170,231)),'#c28a72')
        shape(im,C((366,278),(378,297,380,318,399,337),(404,343,400,347,390,350),(382,352,372,345,369,336),(366,319,370,303,366,278)),'#e7ad82')
        stroke(im,C((374,302),(375,322,389,334,400,341),(396,348,390,349,385,347)),'#9d675a',1.15)
        stroke(im,C((385,342),(389,345,394,344,397,342)),RIM,.8)
        stroke(im,C((387,378),(380,402,350,443,311,466)),RIM,1.2)
        for x,y in [(202,353),(211,350),(221,353),(342,350),(350,352)]:oval(im,(x-1,y-1,x+1,y+1),'#a16a5b')
    gradient(im,fringe,('#25364e','#40536d'));stroke(im,fringe,INK,2.2)
    shape(im,C((91,246),(99,180,143,134,204,116),(173,142,141,173,125,207),(111,225,97,237,91,246)),'#4c6a83')
    shape(im,C((223,105),(295,103,354,136,382,175),(343,152,294,136,250,133),(234,126,226,116,223,105)),'#566d84')
    for p,col,w in [(C((97,233),(124,167,161,136,212,120)),'#a8bec6',1.25),
       (C((110,235),(141,181,180,150,213,139)),'#6e8fa3',.8),
       (C((232,113),(291,115,350,143,378,173)),'#c7bca7',1.2),
       (C((243,125),(293,137,333,154,369,179)),'#8ba0ad',.75),
       (C((359,191),(383,213,388,233,388,254)),'#879dad',.9)]:stroke(im,p,col,w)
    hp=(365,196) if front else (355,193)
    stroke(im,[hp,(hp[0]+19,hp[1]+23)],GOLD,2.8);stroke(im,[(hp[0]-5,hp[1]+7),(hp[0]+14,hp[1]+30)],'#ffe3a7',1.7)
    ex,ey=(141,347) if front else (153,347)
    oval(im,(ex-7,ey,ex+9,ey+25),None,'#d0a665',2.4)
    stroke(im,C((ex+1,ey),(ex+12,ey+4,ex+10,ey+22,ex+2,ey+25)),RIM,1.1)
    return im

def eyes(pose,kind):
    im=I.canvas()
    # Exact independent pose-specific socket geometry. Attentive near eye is
    # broad, far eyelid foreshortened; front eyes align symmetrically.
    sockets=[(181,278,251,317),(318,282,370,318)] if pose=='attentive' else [(169,278,247,318),(294,278,372,318)]
    for x0,y0,x1,y1 in sockets:
        w=x1-x0;h=y1-y0;mid=(y0+y1)/2
        if kind=='closed':
            stroke(im,C((x0,mid),(x0+w*.25,mid+8,x0+w*.72,mid+8,x1,mid)),INK,2.05);continue
        top=y0+7 if kind=='half' else y0-4 if kind=='wonder' else y0
        eye=C((x0,mid),(x0+w*.20,top,x0+w*.69,top-1,x1,mid),(x0+w*.74,y1,x0+w*.24,y1,x0,mid))
        shape(im,eye,'#f7e7d4',INK,1.25)
        gx={'look-right':.66,'look-left':.36,'neutral':.53,'half':.56,'wonder':.61}[kind]
        cx=x0+w*gx;cy=mid+1;rx=w*.18;ry=h*.31
        oval(im,(cx-rx,cy-ry,cx+rx,cy+ry),'#43818a','#264a55',.9)
        oval(im,(cx-rx*.57,cy-ry*.70,cx+rx*.59,cy+ry*.7),'#1d3546')
        for n in range(11):
            a=.18+math.pi*.77*n/10;stroke(im,[(cx+rx*.67*math.cos(a),cy+ry*.65*math.sin(a)),(cx+rx*.94*math.cos(a),cy+ry*.92*math.sin(a))],'#a1d0c3',.35)
        oval(im,(cx-rx*.62,cy-ry*.72,cx-rx*.14,cy-ry*.2),'#fff8e0');oval(im,(cx+rx*.20,cy+ry*.27,cx+rx*.48,cy+ry*.5),'#d4e5d6')
        stroke(im,C((x0,mid),(x0+w*.20,top,x0+w*.69,top-1,x1,mid)),INK,2.35)
        stroke(im,[(x0,mid),(x0-3,mid-4)],INK,1.15)
        stroke(im,C((x0+2,mid+1),(x0+w*.24,y1,x0+w*.74,y1,x1-2,mid+1)),'#9d7064',.75)
        if kind=='half':shape(im,C((x0,mid),(x0+w*.2,top,x0+w*.69,top-1,x1,mid),(x0+w*.6,mid-1,x0+w*.3,mid-1,x0,mid)),'#d99f80')
    return im

def brows(pose,kind):
    im=I.canvas()
    if pose=='attentive':sockets=[(182,264,252),(316,268,370)]
    else:sockets=[(170,264,247),(294,264,372)]
    for i,(x0,y,x1) in enumerate(sockets):
        w=x1-x0
        if kind=='raised':a=y-7;b=y-15;c=y-6
        elif kind=='concerned':a=y-4 if i==0 else y+3;b=y-10;c=y+3 if i==0 else y-4
        else:a=y;b=y-8;c=y
        p=C((x0,a),(x0+w*.23,b,x0+w*.72,b,x1,c));stroke(im,p,'#4d3948',3);stroke(im,p,'#694e51',.7)
    return im

def mouth(pose,kind):
    im=I.canvas();cx,cy=(326,410) if pose=='attentive' else (270,409)
    # Rhubarb visual categories: A closed, B small open, C open, D wide,
    # E rounded, F pursed, G teeth/lip, H tongue, X neutral rest.
    dark='#633946';lip='#925961';teeth='#f6e1ca';tongue='#c78279'
    def p(points):return [(cx+x,cy+y) for x,y in points]
    def cp(start,*controls):return C((cx+start[0],cy+start[1]),*(tuple(v+(cx if i%2==0 else cy) for i,v in enumerate(row)) for row in controls))
    if kind in ('A','X'):
        if kind=='A':stroke(im,cp((-28,1),(-14,0,14,0,27,1)),lip,2.2)
        else:stroke(im,cp((-28,-1),(-13,7,14,7,27,-1)),lip,2)
        stroke(im,cp((-13,10),(-4,12,7,12,15,9)),'#edb890',.75);return im
    if kind=='B':
        outline=cp((-26,0),(-14,-6,14,-6,26,0),(17,10,-15,10,-26,0))
        shape(im,outline,dark,lip,1.15);shape(im,p([(-20,0),(19,0),(15,3),(-17,3)]),teeth)
    elif kind=='C':
        outline=cp((-25,-2),(-13,-9,13,-9,25,-2),(21,17,-18,18,-25,-2))
        shape(im,outline,dark,lip,1.2);shape(im,p([(-20,-3),(20,-3),(15,3),(-16,3)]),teeth);oval(im,(cx-10,cy+8,cx+11,cy+13),tongue)
    elif kind=='D':
        outline=cp((-26,-5),(-15,-12,14,-12,25,-4),(21,26,-22,27,-26,-5))
        shape(im,outline,dark,lip,1.4);shape(im,p([(-20,-5),(19,-5),(15,2),(-16,2)]),teeth);oval(im,(cx-13,cy+13,cx+14,cy+21),tongue)
    elif kind=='E':
        oval(im,(cx-17,cy-11,cx+17,cy+18),dark,lip,1.55);oval(im,(cx-10,cy-8,cx+10,cy-2),teeth)
    elif kind=='F':
        oval(im,(cx-11,cy-7,cx+12,cy+13),dark,lip,1.5)
    elif kind=='G':
        outline=cp((-24,-2),(-12,-6,13,-6,24,-2),(14,9,-14,9,-24,-2));shape(im,outline,dark,lip,1.1)
        shape(im,p([(-19,-2),(19,-2),(15,2),(-17,2)]),teeth);stroke(im,p([(-13,6),(14,6)]),'#c88074',1.1)
    elif kind=='H':
        outline=cp((-24,-3),(-12,-8,13,-8,24,-3),(18,16,-18,16,-24,-3));shape(im,outline,dark,lip,1.1)
        shape(im,p([(-19,-3),(19,-3),(15,2),(-15,2)]),teeth);oval(im,(cx-12,cy+4,cx+11,cy+11),tongue)
    else:raise ValueError('unknown phoneme')
    return im

def right_sleeve():
    im=I.canvas()
    outline=C((354,536),(373,535,390,565,398,593),(410,614,424,632,426,651),
       (430,681,437,708,438,733),(440,751,424,760,412,754),(398,755,390,744,391,729),
       (392,704,386,674,383,650),(380,631,367,606,355,586),(344,567,333,550,345,539),(348,537,351,536,354,536))
    gradient(im,outline,('#28576c','#6aaca9'));stroke(im,outline,INK,2)
    shape(im,C((375,557),(398,589,411,623,414,651),(418,681,418,707,426,730),(423,740,418,746,415,744),
       (407,721,401,692,399,659),(393,624,382,591,375,557)),'#376f7d')
    stroke(im,C((358,547),(376,575,389,608,398,636),(404,667,408,701,409,727)),'#a2b7ad',1.4)
    for p in (C((384,648),(394,642,408,644,416,651)),C((387,660),(397,657,408,659,416,663))):stroke(im,p,'#507d86',1.1)
    shape(im,[(391,727),(438,724),(440,739),(432,752),(401,755),(391,742)],'#284d61',INK,1.25)
    stroke(im,[(397,733),(433,731)],RIM,.9)
    return im

def right_mesh_spec():
    stations=[(348,524,35,{'torso':.7,'right-upper':.3}),(355,555,35,{'torso':.4,'right-upper':.6}),
      (371,580,33,{'right-upper':.93,'right-lower':.07}),(383,606,34,{'right-upper':.84,'right-lower':.16}),
      (393,627,34,{'right-upper':.65,'right-lower':.35}),(400,645,34,{'right-upper':.5,'right-lower':.5}),
      (405,666,34,{'right-upper':.34,'right-lower':.66}),(409,687,34,{'right-upper':.14,'right-lower':.86}),
      (410,711,34,{'right-lower':1}),(412.5,735,35,{'right-lower':1}),(413,763,35,{'right-lower':1})]
    sections=[]
    for i,(x,y,w,v) in enumerate(stations):
        prev=stations[max(0,i-1)];nxt=stations[min(len(stations)-1,i+1)];dx,dy=nxt[0]-prev[0],nxt[1]-prev[1];length=math.hypot(dx,dy)
        nx,ny=-dy/length,dx/length;sections.append({'left':[x+nx*w,y+ny*w],'right':[x-nx*w,y-ny*w],'weights':v})
    anchors=[{'id':n,'section':i,'column':2,'control':c,'point':list(PIVOTS[c])} for n,i,c in [('shoulder',1,'right-upper'),('elbow',5,'right-lower'),('wrist',9,'right-hand')]]
    return I.map_strip({'version':1,'layer':'sleeve-art','columns':5,'sections':sections,'anchors':anchors,
      'test_poses':[{'right-upper':a,'right-lower':b} for a in (-40,0,40,70) for b in (-60,0,60,80)]})

def right_hand(kind):
    im=I.canvas()
    if kind=='point':
        outline=C((399,735),(395,746,397,756,403,765),(407,775,412,780,415,783),
           (419,789,425,788,428,783),(431,778,428,774,425,768),(435,773,441,769,438,763),
           (445,765,447,758,441,753),(439,742,432,735,424,732),(415,730,405,731,399,735))
    elif kind=='open':
        outline=C((399,735),(394,745,394,752,388,760),(383,767,387,774,393,773),(397,770,399,767,401,764),
           (400,780,406,790,412,783),(415,783,417,775,418,770),(422,783,430,781,432,773),(438,780,445,776,445,767),
           (451,766,451,758,444,749),(440,742,432,735,425,732),(415,730,405,731,399,735))
    elif kind=='half':
        outline=C((399,735),(395,746,396,759,402,769),(406,779,414,783,420,776),(426,784,433,780,434,773),
           (440,779,447,771,444,762),(450,759,445,750,441,746),(436,739,429,733,424,732),(414,730,405,731,399,735))
    else:
        outline=C((399,735),(394,746,397,763,404,774),(411,784,426,785,435,774),
           (442,765,445,750,438,741),(433,735,427,732,420,732),(411,730,404,732,399,735))
    gradient(im,outline,('#b77b65','#f1bb91'));stroke(im,outline,INK,1.55)
    shape(im,C((399,751),(404,747,413,750,419,755),(429,760,431,768,425,775),(418,779,411,774,407,770),(402,764,399,758,399,751)),'#c58b6d')
    stroke(im,C((403,742),(411,738,422,741,428,747)),'#f5cda2',.75)
    if kind=='point':
        stroke(im,C((421,780),(421,775,418,770,415,766)),'#9e6158',.9)
        stroke(im,C((428,765),(432,766,437,766,440,762)),'#986151',.85)
        oval(im,(418,779,424,784),'#efb99a')
    else:
        stroke(im,C((407,760),(411,769,417,774,420,776)),'#986052',1)
    return im

def left_sleeve():
    im=I.canvas()
    p=C((179,533),(160,531,142,554,137,582),(129,615,124,642,126,661),(128,683,146,705,167,725),
       (176,733,189,729,195,718),(201,706,194,695,186,689),(166,675,159,663,161,648),
       (164,615,183,592,190,567),(196,546,189,535,179,533))
    gradient(im,p,('#28596d','#4c9396'));stroke(im,p,INK,1.85)
    stroke(im,C((172,543),(155,577,147,616,145,650),(142,674,160,697,181,713)),'#90b1ab',1.25)
    shape(im,C((165,706),(176,695,185,696,194,704),(200,712,198,721,191,728),(182,735,171,729,164,720)),'#2a4f63',INK,1.25)
    return im

def left_hand():
    im=I.canvas()
    p=C((173,710),(170,719,172,729,179,736),(185,744,193,747,200,740),(205,734,205,727,201,722),
      (205,718,202,711,195,707),(185,702,177,705,173,710))
    gradient(im,p,('#b87d66','#efb68a'));stroke(im,p,INK,1.35)
    stroke(im,C((177,717),(184,713,193,715,198,720)),'#f0c59c',.75);stroke(im,C((184,730),(189,735,194,736,200,731)),'#976253',.8)
    return im

def map_art():
    im=I.canvas()
    # Hand-held two-page map with real marked target. The left grip overlaps
    # bottom-left cover; right fingertip can land on the drawn circular mark.
    cover=[(155,647),(220,661),(292,645),(292,736),(220,754),(157,739)]
    gradient(im,cover,('#6f5749','#a18065'));stroke(im,cover+[cover[0]],'#342e36',1.8)
    left=[(159,650),(220,666),(220,748),(159,735)];right=[(220,666),(288,649),(288,732),(220,748)]
    gradient(im,left,('#bba17c','#e4cda0'));gradient(im,right,('#e8cea0','#d4b583'))
    stroke(im,[(220,666),(220,748)],'#977d62',1.3)
    stroke(im,[(165,659),(215,672),(215,740),(165,729),(165,659)],'#b19872',.7)
    stroke(im,[(225,671),(282,657),(282,727),(225,741),(225,671)],'#a78b66',.7)
    # Folded map geometry, hand-inked paths and compass glyph.
    for p in [[(167,673),(186,676),(192,691),(209,696)],[(166,709),(179,705),(190,715),(211,719)],
              [(230,680),(242,691),(252,687),(265,680)],[(237,713),(252,700),(265,680),(279,673)]]:
        stroke(im,p,'#9d8664',1.1)
    for x,y,r in [(180,684,2.3),(203,704,2.5),(243,701,2.0),(278,715,2.2)]:oval(im,(x-r,y-r,x+r,y+r),'#867458')
    x,y=TARGET;oval(im,(x-7,y-7,x+7,y+7),None,'#a35e4d',1.25);oval(im,(x-3,y-3,x+3,y+3),'#ac7258','#855548',.65)
    stroke(im,[(x-10,y),(x+10,y)],'#a96d53',.65);stroke(im,[(x,y-10),(x,y+10)],'#a96d53',.65)
    # Left cover extension at actual grip pin.
    stroke(im,[(177,725),(190,728)],'#c2a37e',2)
    return im

def hand_light():
    # Mild authored warm practical reflection, no protected texture.
    im=I.canvas();oval(im,(130,633,290,790),(255,175,88,45));return im.filter(ImageFilter.GaussianBlur(18*I.scale*I.ss))

def save_crop(fn,path,crop):
    image=I.finish(fn());image.crop(crop).save(path,format='PNG')

def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    art=[('stage-far',stage),('stage-mid',shelf),('desk-front',desk),('torso-art',torso),('head-attentive',lambda:head('attentive')),('head-front',lambda:head('front')),
      ('sleeve-art',right_sleeve),('left-sleeve-art',left_sleeve),('left-hand-art',left_hand),('map-art',map_art),('map-glow',hand_light)]
    for n in ('rest','half','point','open'):art.append(('hand-'+n,lambda n=n:right_hand(n)))
    for n,fn in art:I.save(fn(),out/(n+'.png'))
    for pose in ('attentive','front'):
        for n in ('neutral','look-right','look-left','half','closed','wonder'):save_crop(lambda n=n,pose=pose:eyes(pose,n),out/f'eyes-{pose}-{n}.png',CROPS['eyes'])
        for n in ('neutral','raised','concerned'):save_crop(lambda n=n,pose=pose:brows(pose,n),out/f'brows-{pose}-{n}.png',CROPS['brows'])
        for n in 'ABCDEFGHX':save_crop(lambda n=n,pose=pose:mouth(pose,n),out/f'mouth-{pose}-{n}.png',CROPS['mouth'])
    rows=[]
    for name,p in PIVOTS.items():
        x,y=I.point(p);r={'id':name,'pivot':[x,y],'transform':{'x':x,'y':y}}
        if name=='head' or name.endswith('-upper'):r['parent']='torso'
        elif name.endswith('-lower'):r['parent']=name.replace('-lower','-upper')
        elif name.endswith('-hand'):r['parent']=name.replace('-hand','-lower')
        elif name=='map-control':r['parent']='left-hand'
        rows.append(r)
    for n in ('depth-far','depth-mid','depth-foreground'):rows.append({'id':n})
    assets=[('stage-far','stage-far','depth-far',-20),('stage-mid','stage-mid','depth-mid',-19),('torso-art','torso-art','torso',0),
      ('head-art','head-attentive','head',1),('eyes-art','eyes-attentive-look-right','head',2),('brows-art','brows-attentive-neutral','head',3),('mouth-art','mouth-attentive-X','head',4),
      ('left-sleeve-art','left-sleeve-art','left-upper',5),('map-glow','map-glow','map-control',5.5),('map-art','map-art','map-control',6),('left-hand-art','left-hand-art','left-hand',7),
      ('sleeve-art','sleeve-art',None,8),('hand-art','hand-rest','right-hand',9),('desk-front','desk-front','depth-foreground',20)]
    for n,asset,parent,z in assets:
        r={'id':n,'asset':asset+'.png','z':z}
        if parent:r['parent']=parent
        key=n.split('-')[0]
        if key in CROPS:r['transform']={'x':CROPS[key][0],'y':CROPS[key][1]}
        if n=='map-glow':r['transform']={'opacity':.35}
        rows.append(r)
    doc={'version':1,'canvas':{'width':W,'height':H,'fps':FPS,'duration':6,'background':'#172a40'},'layers':rows}
    neutral=out/'dialogue-neutral.json';neutral.write_text(json.dumps(doc,indent=2)+'\n');s=Scene(neutral)
    name,m,a,p=strip_mesh(s,right_mesh_spec())
    for r in rows:
        if r['id']==name:r['mesh']=m
    scene=out/'dialogue-portrait-scene.json';scene.write_text(json.dumps(doc,indent=2)+'\n');s=Scene(scene)
    report=_verify(s,name,a,p);(out/'mesh-report.json').write_text(json.dumps(report,indent=2)+'\n')
    s.frame(0).save(out/'attentive-preview.png')
    front=copy.deepcopy(doc)
    replacement={'head-art':'head-front.png','eyes-art':'eyes-front-neutral.png','brows-art':'brows-front-raised.png','mouth-art':'mouth-front-D.png','hand-art':'hand-open.png'}
    for r in front['layers']:
        if r['id'] in replacement:r['asset']=replacement[r['id']]
    f=out/'dialogue-front-scene.json';f.write_text(json.dumps(front,indent=2)+'\n');Scene(f).frame(0).save(out/'front-preview.png')
    contract={'canvas':[W,H],'fps':FPS,'pivots':{k:I.point(v) for k,v in PIVOTS.items()},'crops':{k:list(v) for k,v in CROPS.items()},
       'map_target':I.point(TARGET),'left_grip':I.point(LEFT_GRIP),'point_tip':I.point(TIP),
       'pose_states':{pose:{'head-art':f'head-{pose}.png','eyes-art':f'eyes-{pose}-neutral.png','brows-art':f'brows-{pose}-neutral.png','mouth-art':f'mouth-{pose}-X.png'} for pose in ('attentive','front')},
       'mouths':{pose:{kind:f'mouth-{pose}-{kind}.png' for kind in 'ABCDEFGHX'} for pose in ('attentive','front')},
       'hands':{n:f'hand-{n}.png' for n in ('rest','half','point','open')}}
    for asset,pt in [('map-art',contract['map_target']),('map-art',contract['left_grip']),('left-hand-art',contract['left_grip']),('hand-point',contract['point_tip'])]:
        im=Image.open(out/(asset+'.png'));value=im.getpixel(tuple(round(v) for v in pt))[3]
        if value<128:raise ValueError('source anchor outside solid alpha '+asset+str(pt)+str(value))
    (out/'dialogue-model-sheet.json').write_text(json.dumps(contract,indent=2)+'\n')
    return scene

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');print(make(p.parse_args().folder))
