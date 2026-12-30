"""Original native adult courier, grounded rig and independent expressive pose drawings."""
from __future__ import annotations
import argparse,copy,json,math,tempfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter,ImageChops
from anime_engine.native_ink import NativeInk
from anime_engine.core import Scene
from anime_engine.mesh_strip import strip_mesh,_verify
from anime_engine.project_bundle import _target,_rename_noreplace
from examples.registration_portrait_demo import curve as C
from examples.lockbox_insert_demo import Drawing
from examples import full_body_explorer_demo as prior
from examples import deformable_explorer_demo as sleeve_template

W,H,FPS=1080,1920,24
D=Drawing()
PIVOTS={k:prior.INK.point(v) for k,v in prior.PIVOTS.items()}
CENTER=(800,1316);PROP_GRIP=(800,1260);HAND_GRIP=(664,1155)
SOLE={'left':[310,1666],'right':[550,1666]}
INK='#243042';DEEP='#182a36';TEAL='#3a747c';TEAL_LIGHT='#8db1a7';GOLD='#e6b96f';SKIN='#c78e70';SKIN_LIGHT='#efbd91'
POSES=('upright','anticipate','bend','inspect')

def shape(im,p,col,edge=None,w=1):D.shape(im,p,col,edge,w)
def line(im,p,col,w=1):D.line(im,p,col,w)
def oval(im,b,col,edge=None,w=1):D.oval(im,b,col,edge,w)
def metal(im,p,colors,edge=INK,w=3,axis='y'):D.metal(im,p,colors,edge,w,axis)
def tapered(im,p,col,w0=2.5,w1=.8):
    if len(p)<2:return
    for i,(a,b) in enumerate(zip(p,p[1:])):
        t=i/max(1,len(p)-2);line(im,[a,b],col,w0+(w1-w0)*t)

def head_geometry(pose):
    # Independent observed head silhouettes: short swept hair, tapered jaw,
    # visible ear and differentiated expression-facing angles, fixed nape.
    if pose=='bend':
        hair=C((325,585),(298,550,308,485,338,451),(369,413,421,404,464,421),
            (507,429,529,461,529,503),(538,530,516,560,500,582),(476,615,454,648,442,669),
            (407,669,364,640,337,620),(323,611,326,596,325,585))
        skin=C((365,488),(393,462,435,467,468,486),(492,503,497,527,499,546),
            (507,559,524,574,535,585),(540,593,530,603,519,602),(515,614,516,624,505,635),
            (488,652,466,671,441,672),(409,675,382,655,361,632),(343,610,338,581,341,552),
            (342,521,351,500,365,488))
        fringe=C((321,536),(311,489,337,449,368,434),(406,409,458,416,492,435),
            (524,449,535,480,518,515),(497,495,474,477,451,473),(428,483,407,480,388,473),
            (371,490,357,511,354,531),(342,543,330,541,321,536))
        ear=(322,552,357,605)
    elif pose=='inspect':
        hair=C((324,578),(300,535,307,471,340,439),(374,404,428,398,472,417),
            (514,430,534,469,531,514),(534,550,516,577,497,599),(473,636,455,654,441,669),
            (409,666,363,640,337,622),(325,610,326,595,324,578))
        skin=C((360,474),(388,449,431,452,466,472),(490,490,503,514,503,536),
            (512,548,526,554,533,564),(539,572,532,581,520,582),(516,591,514,606,507,617),
            (494,637,470,657,444,663),(413,669,386,651,364,629),(344,608,339,580,339,549),
            (337,520,345,491,360,474))
        fringe=C((320,522),(310,473,337,438,371,422),(408,401,462,410,495,432),
            (526,452,538,485,520,514),(502,495,481,479,457,474),(431,483,407,476,390,466),
            (369,483,355,501,352,523),(339,534,329,529,320,522))
        ear=(322,547,357,601)
    else:
        anticipation=pose=='anticipate'
        hair=C((323,580),(302,536,309,473,340,440),(373,410,423,404,467,419),
            (509,430,532,466,530,506),(531,541,515,573,496,598),(477,626,457,652,441,669),
            (410,666,366,640,338,622),(322,611,327,596,323,580))
        skin=C((358,479),(387,453,430,454,465,476),(491,490,500,516,501,538),
            (509,550,525,561,532,570),(538,579,531,586,519,586),(515,599,515,612,508,622),
            (493,643,470,660,443,665),(412,670,384,652,363,631),(343,608,339,580,339,550),
            (338,521,345,495,358,479))
        fringe=C((319,523),(310,478,337,439,372,425),(409,405,462,411,494,434),
            (524,450,535,483,518,514),(501,495,478,479,455,474),(431,483,407,477,389,467),
            (370,483,356,503,352,523),(338,535,329,530,319,523))
        ear=(322,547,357,601)
        if anticipation:
            # Slightly uneven swept fringe and nape from a stopped motion:
            # it is another inked key drawing, not a rotated finished sprite.
            hair=C((323,582),(299,537,310,473,339,439),(371,406,423,402,467,419),
                (510,428,536,468,530,508),(532,544,517,571,498,598),(481,628,459,653,441,669),
                (410,666,366,640,338,622),(322,612,327,596,323,582))
    return hair,skin,fringe,ear

def head(pose):
    im=D.canvas();hair,skin,fringe,ear=head_geometry(pose)
    # Neck collar registration at the common pivot, actual solid coverage.
    neck=C((371,624),(385,647,385,671,377,693),(396,714,438,720,467,693),
       (451,673,449,651,460,627),(431,615,399,616,371,624))
    D.grad(im,neck,('#a76c58','#dba27a'),'x')
    shape(im,C((385,647),(407,655,434,652,453,642),(450,665,457,681,467,693),(434,709,411,701,388,684),(386,671,386,661,385,647)),'#a36f5e')
    metal(im,hair,('#182c3e','#3f5360'),w=3.8,axis='x')
    x0,y0,x1,y1=ear
    e=C((x0+3,y0+5),(x0-8,y0-3,x0-8,y0+21,x0+2,y0+34),(x0+8,y1,x1-1,y1+1,x1,y1-14),(x1+4,y0+11,x1-4,y0+4,x0+3,y0+5))
    metal(im,e,('#a66d5b','#dfa880'),w=2.5,axis='x')
    tapered(im,C((x0+9,y0+13),(x0+1,y0+24,x0+8,y0+35,x0+18,y0+38)),'#935c54',1.8,.6)
    metal(im,skin,('#ba7c66','#edb58d'),w=3,axis='x')
    dy=9 if pose=='bend' else -5 if pose=='inspect' else 0
    # Tapered cheek and jaw plane, clean cel shadows rather than black blur.
    paint=D.canvas()
    shape(paint,C((358,493+dy),(346,520+dy,344,557+dy,352,582+dy),(365,617+dy,391,643+dy,420,654+dy),
       (429,659+dy,438,663+dy,443,665+dy),(408,666+dy,384,650+dy,364,630+dy),
       (344,608+dy,339,579+dy,339,550+dy),(338,523+dy,346,504+dy,358,493+dy)),'#b9806b')
    shape(paint,C((476,494+dy),(493,510+dy,498,529+dy,501,538+dy),(510,550+dy,526,561+dy,532,570+dy),
       (534,579+dy,528,582+dy,519,586+dy),(513,600+dy,516,611+dy,508,622+dy),
       (493,643+dy,470,660+dy,443,665+dy),(470,648+dy,484,627+dy,489,606+dy),
       (493,580+dy,488,550+dy,485,519+dy),(483,508+dy,480,500+dy,476,494+dy)),'#d29a79')
    tapered(paint,C((511,596+dy),(507,618+dy,480,645+dy,450,656+dy)),'#f2c89a',2.3,.75)
    # Restrained individual freckles, lower-face stubble marks deliberately
    # small and sparse: courier adulthood without caricature.
    for x,y in [(386,585),(396,587),(405,584),(415,588),(471,592)]:
        oval(paint,(x-1,y+dy-1,x+1,y+dy+1),'#99695e')
    for x,y in [(416,646),(426,650),(437,653),(447,649),(457,647),(470,639)]:
        line(paint,[(x,y+dy),(x+1,y+dy+2)],'#9f7164',.8)
    # More deliberate cheekbone and temple planes, clipped to visible skin.
    shape(paint,C((365,527+dy),(371,510+dy,382,498+dy,396,496+dy),
          (382,520+dy,374,547+dy,376,569+dy),(378,591+dy,386,613+dy,399,629+dy),
          (380,618+dy,366,596+dy,361,573+dy),(357,555+dy,359,538+dy,365,527+dy)),'#c08b72')
    tapered(paint,C((373,575+dy),(389,569+dy,403,574+dy,418,581+dy)),'#e6ae8b',2.0,.4)
    mask=D.canvas();shape(mask,skin,'white');paint.putalpha(ImageChops.multiply(paint.getchannel('A'),mask.getchannel('A')))
    im.alpha_composite(paint)
    metal(im,fringe,('#203647','#445b67'),w=3.5,axis='x')
    for p,col,w0,w1 in [
       (C((326,507),(333,469,357,445,395,430)),'#76979d',3.3,.9),
       (C((339,506),(348,477,375,450,406,439)),'#60838f',2.1,.7),
       (C((414,426),(451,426,489,445,507,471)),'#8b9a91',2.9,.7),
       (C((432,433),(470,445,492,462,509,490)),'#66818a',1.9,.6),
       (C((316,546),(317,580,332,607,351,622)),'#506f7c',2.6,.8),
       (C((329,574),(331,598,345,618,357,629)),'#5d808b',1.7,.6)]:
        tapered(im,p,col,w0,w1)
    # Distinct asymmetrical part and sideburn rather than generic helmet.
    shape(im,C((340,523),(343,544,340,559,344,572),(334,566,329,548,328,536),(331,531,335,526,340,523)),'#263d4a')
    # Individual tapered short locks and a low brass ear stud, not the previous gold hairpins.
    for p in [C((335,490),(357,453,385,438,416,430)),C((350,503),(368,466,390,453,419,441)),
              C((420,436),(458,441,489,459,507,483)),C((448,452),(473,462,491,478,503,495))]:
        tapered(im,p,'#536f7b',1.45,.45)
    oval(im,(330,589,337,596),'#c3a16d','#6f5c4a',1.1)
    return im

def face(pose,blink=False):
    im=D.canvas()
    bend=pose=='bend';inspect=pose=='inspect';anticipate=pose=='anticipate'
    dy=10 if bend else -5 if inspect else 0
    # Asymmetric near/far eyes; downward pupils in bend and anticipation, an
    # actual lifted inspect gaze rather than a translated eyebrow.
    for i,(x0,x1,cy) in enumerate([(378,435,551),(467,492,554)]):
        cy+=dy;w=x1-x0
        upper=cy-11 if inspect else cy-9 if anticipate else cy-7 if bend else cy-10
        lower=cy+8 if bend else cy+10
        if blink:
            tapered(im,C((x0,cy),(x0+w*.28,cy+5,x0+w*.7,cy+4,x1,cy-1)),INK,2.7,1.1)
        else:
            eye=C((x0,cy),(x0+w*.25,upper,x0+w*.75,upper,x1,cy),(x0+w*.75,lower,x0+w*.25,lower,x0,cy))
            shape(im,eye,'#f3e5ca',INK,1.6)
            # Clip pupil within authored lid path (no iris spilling through).
            layer=D.canvas();cx=x0+w*(.72 if inspect else .68 if anticipate else .63);pc=cy+(3.6 if bend or anticipate else -2 if inspect else 0)
            r=7.5 if i==0 else 4.4
            oval(layer,(cx-r,pc-r,cx+r,pc+r),'#487a79','#304b52',1)
            oval(layer,(cx-r*.49,pc-r*.7,cx+r*.49,pc+r*.7),'#192f39')
            oval(layer,(cx-r*.52,pc-r*.65,cx-r*.05,pc-r*.16),'#fff3d5')
            mask=D.canvas();shape(mask,eye,'white')
            from PIL import ImageChops
            layer.putalpha(ImageChops.multiply(layer.getchannel('A'),mask.getchannel('A')))
            im.alpha_composite(layer)
            tapered(im,C((x0,cy),(x0+w*.25,upper,x0+w*.75,upper,x1,cy)),INK,2.9,1.2)
        if not blink:
            tapered(im,C((x0+w*.24,cy+12),(x0+w*.42,cy+14,x0+w*.64,cy+13,x0+w*.82,cy+10)),
                    '#a16f60',1.1,.3)
        by=cy-20
        if bend:by+=4
        if anticipate:by-=5
        tapered(im,C((x0+1,by+2),(x0+w*.25,by-3,x0+w*.7,by-3,x1,by+(4 if bend else 0))),
                '#493e42',4.1,1.5)
    # Actual narrow bridge/nose contour and mouth pose tied to orientation.
    tapered(im,C((497,538+dy),(498,553+dy,518,566+dy,529,573+dy),(528,578+dy,523,582+dy,517,580+dy)),
            '#9c675c',2.2,.85)
    line(im,[(514,577+dy),(520,580+dy)],'#efc39a',1.2)
    if inspect:
        tapered(im,C((469,619+dy),(482,624+dy,495,621+dy,506,615+dy)),'#8a5253',2.5,.8)
        line(im,C((479,625+dy),(487,628+dy,496,624+dy,501,622+dy)),'#e9ad8d',1.2)
    elif bend or anticipate:
        tapered(im,C((469,616+dy),(483,612+dy,496,615+dy,505,617+dy)),'#875258',2.3,.8)
    else:
        tapered(im,C((469,617),(481,618,496,620,505,616)),'#865455',2.4,.8)
    return im

def torso(pose):
    im=D.canvas();bend=pose=='bend';anticipate=pose=='anticipate';inspect=pose=='inspect'
    # Same explicit shoulder/pelvis registration with distinct fabric silhouettes.
    if bend:
        outline=C((357,708),(322,699,290,719,272,752),(244,808,256,870,275,923),
         (294,985,282,1049,270,1128),(327,1162,397,1170,440,1160),
         (491,1169,537,1157,567,1139),(556,1062,537,998,551,943),(581,867,586,798,562,753),
         (548,721,517,703,480,708),(441,721,398,720,357,708))
    else:
        shift=5 if anticipate else -7 if inspect else 0
        outline=C((357,708),(324,698,291,719,272,752),(244,811,256,879,275,929),
         (292,983,282,1069,273,1138+shift),(329,1164,395,1171,438,1160),
         (492,1173,541,1158,567,1140+shift),(554,1069,537,996,551,943),(580,867,586,799,562,753),
         (547,721,517,703,480,708),(440,721,397,718,357,708))
    neck=C((379,648),(383,674,379,701,363,717),(394,738,438,742,478,716),(460,694,454,666,459,647),(431,638,405,639,379,648))
    metal(im,neck,('#986755','#dba27a'),w=3,axis='x')
    metal(im,outline,('#254d60','#5f9695'),w=4,axis='x')
    # Tailored coat underlying central shirt and overlapping weatherproof
    # shoulder panel, subtle angular fabric value planes.
    shape(im,[(365,718),(421,755),(478,717),(491,1158),(357,1162)],'#263a47',INK,2.8)
    for p,col in [
       (C((281,768),(309,735,343,725,364,718),(342,777,339,843,329,915),(318,1006,315,1094,321,1154),(302,1153,287,1144,273,1138),(288,1061,288,989,275,929),(259,865,254,817,281,768)),'#3c7781'),
       (C((480,719),(515,721,549,748,567,775),(585,834,559,898,545,948),(535,1003,552,1091,566,1141),(544,1151,523,1156,502,1159),(510,1065,494,965,490,881),(486,815,478,759,480,719)),'#2e5c69'),
       (C((289,786),(312,757,338,742,353,749),(330,799,318,848,312,885),(303,932,294,962,285,985),(282,924,272,850,289,786)),'#5e9192')]:
        shape(im,p,col)
    # Gold ochre travelling scarf. Its tail is independently drawn in bend
    # and inspect; no identical cloth silhouette on every acting key.
    collar=C((360,701),(378,690,397,698,416,707),(438,696,459,692,482,704),
       (488,719,478,741,462,752),(439,768,402,767,375,753),(360,746,349,724,360,701))
    metal(im,collar,('#a87543','#d9aa58'),w=3,axis='x')
    tapered(im,C((359,716),(381,705,412,725,436,731),(458,733,470,720,481,712)),'#f5cc79',3,.7)
    if bend:
        tail=C((412,747),(396,782,403,830,416,868),(443,865,457,839,457,802),(449,781,434,758,412,747))
    elif inspect:
        tail=C((412,748),(419,792,453,825,482,847),(497,830,493,809,479,786),(450,776,428,758,412,748))
    else:
        tail=C((412,748),(421,783,419,824,412,857),(434,878,458,883,470,868),(466,823,446,780,431,754),(425,748,419,748,412,748))
    metal(im,tail,('#ae8247','#d8aa59'),w=2.5,axis='x')
    tapered(im,C((424,760),(431,791,442,821,447,849)),'#efd087',2.6,.7)
    # Lapel and stitched seam hierarchy; believable fabric folds compressed
    # at waist on bend, vertical on release.
    shape(im,[(282,754),(365,718),(389,772),(360,815),(343,793),(316,837),(296,799)],'#7eaaa5',INK,2.8)
    shape(im,[(478,719),(562,754),(535,791),(522,834),(496,802),(472,813),(451,770)],'#58898e',INK,2.8)
    tapered(im,C((288,757),(315,739,341,732,360,724)),'#b3c5b7',2.6,.9)
    tapered(im,C((484,728),(515,734,544,749,556,756)),'#e6c39a',2.1,.65)
    line(im,[(421,767),(430,1157)],'#607b7d',2)
    # Cross-body satchel strap with edge stitch; bag tucked left hip.
    strap=C((331,750),(359,788,395,847,437,908),(490,989,531,1068,554,1135),(544,1145,532,1147,523,1140),
         (492,1068,453,1002,409,939),(363,873,328,818,313,772),(317,761,324,753,331,750))
    metal(im,strap,('#665044','#ae8a61'),w=2.5,axis='x')
    tapered(im,C((324,763),(359,817,390,869,432,932),(468,988,501,1050,537,1136)),'#d6b587',2,.7)
    for i in range(16):
        x=344+i*11.5;y=801+i*18.7;line(im,[(x,y),(x+3,y+3)],'#dcb98a',1.05)
    # Actual leather messenger satchel at the receiving end of the strap.
    # Its silhouette and creases stay attached to the torso.
    bag_y=1080 if bend else 1072 if inspect else 1085
    bag=C((489,bag_y),(512,bag_y-10,548,bag_y-4,575,bag_y+4),
       (589,bag_y+27,587,bag_y+68,573,bag_y+94),(548,bag_y+111,512,bag_y+108,490,bag_y+97),
       (477,bag_y+72,477,bag_y+24,489,bag_y))
    metal(im,bag,('#735244','#ae855b'),w=3.8,axis='x')
    flap=C((490,bag_y+8),(515,bag_y+1,550,bag_y+4,575,bag_y+13),
       (580,bag_y+29,568,bag_y+45,550,bag_y+48),(526,bag_y+44,503,bag_y+40,489,bag_y+33),(485,bag_y+23,486,bag_y+15,490,bag_y+8))
    metal(im,flap,('#a57c52','#765443'),w=2.3,axis='y')
    tapered(im,C((495,bag_y+13),(520,bag_y+9,548,bag_y+13,570,bag_y+17)),'#dab183',2.3,.8)
    shape(im,[(529,bag_y+33),(543,bag_y+36),(542,bag_y+65),(528,bag_y+63)],'#86644a',INK,1.6)
    oval(im,(529,bag_y+57,542,bag_y+70),'#c3a470','#66513f',1.6)
    for i in range(6):line(im,[(500+i*11,bag_y+90),(504+i*11,bag_y+91)],'#ceb08b',1.0)
    # Front pocket and metal closure.
    pouch=C((299,966),(325,961,355,965,375,977),(382,1002,380,1036,371,1060),(344,1069,316,1064,295,1053),(289,1023,291,991,299,966))
    metal(im,pouch,('#3d6973','#2e4d5c'),w=2.8,axis='y')
    shape(im,[(298,969),(375,980),(371,1001),(298,991)],'#527e83',INK,2)
    oval(im,(332,988,341,997),'#b99562','#594b43',1.5)
    for y in (891,945,1003,1061,1115):
        oval(im,(416,y-4,426,y+5),'#c3a16d','#46505a',1)
    folds=([
        C((291,960),(315,986,337,996,363,1004)),
        C((282,1079),(319,1058,353,1088,392,1103)),
        C((477,1047),(502,1035,531,1050,552,1068)),
        C((475,1091),(512,1082,535,1105,558,1127))
      ] if bend else [
        C((285,942),(305,974,304,1007,300,1030)),
        C((290,1091),(315,1115,348,1122,366,1130)),
        C((548,949),(531,983,532,1025,543,1062)),
        C((514,1090),(532,1111,544,1123,559,1132))])
    for p in folds:tapered(im,p,'#345764',2.4,.8)
    return im

def sleeve(side):
    im=D.canvas()
    def m(p):return [(840-x,y) for x,y in p] if side=='left' else p
    outline=C((543,727),(569,720,594,753,608,792),(624,831,654,873,664,922),
        (675,975,683,1040,684,1080),(682,1104,663,1127,642,1126),(620,1126,604,1108,607,1085),
        (609,1037,603,987,603,948),(605,913,596,878,579,844),(563,812,544,785,529,754),(526,742,531,731,543,727))
    metal(im,m(outline),('#254b5c','#588f8d') if side=='right' else ('#244654','#497c7d'),w=3.8,axis='x')
    # The shoulder cap is joined cloth, not a black circular doll joint.
    # Repaint only the upper rim in body-matching pigment while preserving
    # the exact original alpha support/mesh geometry.
    alpha=im.getchannel('A');seam=D.canvas()
    line(seam,m(C((543,727),(569,720,594,753,608,792))),'#3b6a72' if side=='right' else '#416d75',3.8)
    line(seam,m(C((563,812),(552,790,538,771,529,754),(526,742,531,731,543,727))),'#3e7177' if side=='right' else '#487b80',3.8)
    im.alpha_composite(seam);im.putalpha(alpha)
    shape(im,m(C((555,740),(577,754,589,792,603,821),(618,850,627,888,634,929),
        (643,978,646,1031,648,1080),(643,1096,632,1102,624,1096),(619,1047,612,997,613,956),
        (611,911,597,881,584,850),(568,817,546,771,555,740))),'#4a8285' if side=='right' else '#3b6870')
    shape(im,m(C((601,809),(627,852,656,889,662,930),(668,981,680,1047,684,1080),
        (680,1094,669,1100,659,1097),(653,1036,650,991,645,943),(637,896,614,852,601,809))),'#294f5e')
    tapered(im,m(C((546,744),(572,759,584,797,597,832),(609,866,618,900,621,938),(630,994,632,1032,636,1068))),'#9bbab0',2.9,.8)
    for p,col in [(C((608,906),(620,898,641,902,656,914)),'#2b5867'),(C((609,923),(625,914,643,918,657,930)),'#729e9e'),(C((614,945),(630,938,645,941,660,951)),'#345f6b')]:
        tapered(im,m(p),col,2.4,.7)
    cuff=[(607,1068),(683,1072),(684,1090),(673,1119),(642,1126),(616,1112),(607,1090)]
    metal(im,m(cuff),('#5b9291','#294f5d'),w=3)
    line(im,m([(612,1076),(680,1080)]),'#b7c5ac',2.3)
    oval(im,((660 if side=='right' else 167),1092,(669 if side=='right' else 176),1101),'#c19b67','#334955',1)
    return im

def trouser(side):
    im=D.canvas();(x0,y0),(x1,y1),(x2,y2)=(PIVOTS[f'{side}-{k}'] for k in ('thigh','shin','foot'))
    outline=C((x0-45,y0-35),(x0-54,y0+28,x1-47,y1-70,x1-45,y1),(x1-44,y1+75,x2-40,y2-64,x2-41,y2+13),
      (x2-25,y2+23,x2+18,y2+23,x2+40,y2+11),(x2+44,y2-58,x1+49,y1+74,x1+47,y1),
      (x1+50,y1-70,x0+48,y0+29,x0+45,y0-35),(x0+16,y0-46,x0-18,y0-45,x0-45,y0-35))
    metal(im,outline,('#303c50','#52616a') if side=='right' else ('#29394d','#475969'),w=4,axis='x')
    shape(im,C((x0-38,y0-14),(x0-28,y0+57,x1-29,y1-80,x1-25,y1),(x1-22,y1+71,x2-30,y2-66,x2-26,y2+10),
          (x2-11,y2+13,x2-3,y2-14,x2-2,y2-43),(x2-4,y2-110,x1-8,y1+45,x1-8,y1-4),
          (x1-9,y1-70,x0-7,y0+35,x0-13,y0-24),(x0-22,y0-27,x0-30,y0-20,x0-38,y0-14)),'#536879' if side=='right' else '#43586b')
    tapered(im,C((x0+33,y0-6),(x0+37,y0+65,x1+30,y1-66,x1+35,y1),(x1+36,y1+72,x2+32,y2-44,x2+28,y2+7)),'#82948d',2.4,.7)
    # Layered pocket stitching and bent knees, organic rather than blocks.
    pocket=C((x0-32,y0+47),(x0-17,y0+40,x0+16,y0+49,x0+28,y0+55),
       (x0+27,y0+83,x0+25,y0+113,x0+22,y0+129),(x0+5,y0+137,x0-20,y0+132,x0-31,y0+125),(x0-34,y0+97,x0-33,y0+66,x0-32,y0+47))
    metal(im,pocket,('#48596a','#344657'),w=2.3)
    shape(im,[(x0-32,y0+50),(x0+29,y0+57),(x0+25,y0+76),(x0-31,y0+70)],'#60737d',INK,2)
    tapered(im,C((x0-28,y0+58),(x0-9,y0+59,x0+9,y0+65,x0+23,y0+64)),'#98a3a0',1.8,.65)
    for dy in (-24,-4,16):
        tapered(im,C((x1-35,y1+dy),(x1-15,y1+dy+14,x1+12,y1+dy+12,x1+36,y1+dy-3)),'#6d8089' if dy==-4 else '#354a5b',2.7,.6)
    for dy in (-58,-32):
        tapered(im,C((x2-30,y2+dy),(x2-9,y2+dy+10,x2+9,y2+dy+7,x2+33,y2+dy+2)),'#506777',2,.55)
    return im

def boot(side):
    im=D.canvas();x,y=PIVOTS[f'{side}-foot'];sgn=-1 if side=='left' else 1
    def p(points):return [(x+sgn*a,y+b) for a,b in points]
    outline=C((-42,-23),(-23,-28,15,-29,36,-21),(43,-2,43,10,52,20),(70,24,93,32,97,48),
        (100,58,94,62,79,62),(52,64,9,63,-31,62),(-48,63,-53,53,-50,38),(-48,12,-42,-5,-42,-23))
    metal(im,p(outline),('#263746','#614e43'),w=4,axis='x')
    metal(im,p([(-46,42),(93,43),(97,52),(93,63),(-44,63),(-50,55)]),('#444d52','#252e38'),w=2.7)
    shape(im,p(C((-35,-14),(-15,-17,15,-17,29,-14),(35,-2,37,11,42,22),(20,28,-8,25,-34,20),(-40,6,-40,-1,-35,-14))),'#5b504c',INK,2)
    for dy in (-5,4,13):line(im,p([(-20,dy),(24,dy+2)]),'#c6aa84',2.5)
    tapered(im,p(C((43,25),(65,28,83,35,91,45))),'#bda17d',2.7,.8)
    line(im,p([(-43,47),(91,48)]),'#8f8d7c',2)
    for i in range(8):
        q=-33+i*17;line(im,p([(q,55),(q+5,60)]),'#141f2d',2)
    oval(im,(x-5,y-9,x+5,y+1),'#b39b76','#34434c',1.6)
    return im

def hand(kind,side='right'):
    im=D.canvas();m=lambda p:[(840-x,y) for x,y in p] if side=='left' else p
    if kind=='pinch':
        # Adult thumb/index pinch around a small circular handle, distinct
        # compressed ring and little fingers, precise center grip registration.
        outline=C((628,1088),(618,1101,618,1119,632,1134),(641,1144,640,1155,648,1167),
           (654,1177,666,1174,669,1162),(672,1151,665,1144,665,1136),
           (673,1144,682,1145,687,1137),(692,1144,702,1137,700,1127),
           (709,1123,704,1112,693,1105),(685,1094,671,1085,658,1083),(646,1082,635,1085,628,1088))
    elif kind=='open':
        outline=C((628,1087),(618,1098,619,1116,609,1129),(600,1141,608,1148,618,1142),
          (626,1137,631,1129,635,1127),(631,1145,627,1169,634,1175),(641,1177,645,1168,646,1153),
          (647,1147,648,1141,648,1138),(649,1158,649,1178,657,1180),(667,1180,669,1168,667,1156),
          (667,1147,667,1140,668,1136),(672,1158,677,1168,685,1162),(693,1157,689,1141,687,1134),
          (691,1144,698,1152,704,1146),(712,1138,704,1125,698,1114),(689,1094,677,1085,660,1083),
          (646,1081,634,1083,628,1087))
    else:
        outline=C((628,1087),(618,1100,621,1120,633,1143),(641,1156,650,1163,662,1158),
            (673,1163,684,1158,686,1149),(696,1152,700,1141,695,1131),(706,1126,700,1116,691,1108),
            (683,1093,674,1085,658,1083),(646,1081,634,1083,628,1087))
    metal(im,m(outline),('#ad7562','#eeb28c'),w=3,axis='x')
    tapered(im,m(C((628,1108),(643,1100,654,1101,667,1110))),'#efc39b',2.7,.8)
    tapered(im,m(C((632,1132),(640,1139,647,1145,652,1153))),'#995f57',2.1,.65)
    for p in ([C((665,1136),(674,1143,680,1144,687,1137)),C((685,1117),(691,1122,695,1125,700,1127)),C((651,1163),(657,1168,663,1168,666,1164))]
              if kind=='pinch' else [C((646,1133),(654,1139,657,1144,659,1152)),C((667,1128),(675,1135,682,1143,686,1148))]):
        tapered(im,m(p),'#97665a',2,.6)
    if kind=='pinch':
        # Visible nail follows the grip finger pad; central pin remains solid.
        b=(655,1155,666,1166)
        oval(im,b if side=='right' else (840-b[2],b[1],840-b[0],b[3]),'#edb89a','#a87569',1.0)
    return im

def stage():
    im=D.canvas()
    D.grad(im,[(0,0),(1080,0),(1080,1920),(0,1920)],('#23394a','#77695c'))
    # Dusk city gate; layered far silhouettes, lit carved arch and cobbles.
    shape(im,[(0,0),(295,0),(295,1470),(0,1470)],'#344b54')
    arch=C((245,1445),(245,1110,239,823,239,538),(238,352,374,211,541,195),
          (729,182,866,337,871,531),(880,809,869,1120,869,1445))
    metal(im,arch,('#293e4d','#4d6666'),w=9,axis='y')
    inside=C((301,1418),(301,1110,299,833,300,540),(301,382,405,266,547,253),
           (692,251,809,385,811,540),(813,810,812,1121,812,1418))
    D.grad(im,inside,('#668384','#ba9876'),'y')
    line(im,inside,'#8a9e8d',5)
    # Far roofline and amber window lights in arch, not repetitive texture.
    shape(im,[(301,1054),(380,906),(428,952),(495,884),(552,947),(613,857),(686,929),(748,900),(812,959),(812,1418),(301,1418)],'#52676a')
    shape(im,[(301,1175),(370,1076),(431,1110),(490,1060),(552,1126),(621,1027),(688,1126),(754,1062),(812,1127),(812,1418),(301,1418)],'#445b63')
    for x,y in [(388,1070),(505,1040),(643,1050),(750,1094)]:
        shape(im,[(x,y),(x+26,y-7),(x+26,y+36),(x,y+42)],'#ad9570')
    # Stone masonry with warm light captured along right edge.
    for x in (75,173,889,1001):
        shape(im,[(x,790),(x+68,784),(x+68,1450),(x,1450)],'#536264','#344b56',3)
        line(im,[(x+4,801),(x+4,1443)],'#798b80',2)
    for y in (855,1032,1250,1420):
        line(im,[(0,y),(238,y-5)],'#657775',2)
        line(im,[(873,y-7),(1080,y-35)],'#73817a',2)
    for a in range(188,359,18):
        t=math.radians(a);x=548+math.cos(t)*310;y=520+math.sin(t)*310
        u=548+math.cos(t)*335;v=520+math.sin(t)*335
        line(im,[(x,y),(u,v)],'#83907d',2.6)
    # Lantern high on right column, hand-painted brass edges and glow.
    shape(im,[(925,571),(968,559),(978,654),(932,665)],'#8f7658',INK,3)
    shape(im,[(934,579),(961,573),(967,643),(939,651)],'#d6b36e','#927549',2)
    line(im,[(951,579),(956,646)],'#f3d599',2.5)
    # Ground paving perspective, warm desaturated foreground.
    D.grad(im,[(0,1450),(1080,1450),(1080,1920),(0,1920)],('#78807c','#504e54'))
    for y in (1468,1518,1585,1666,1775,1900):line(im,[(0,y),(1080,y)],'#525f62',3)
    for x in (-520,-170,185,490,850,1200,1540):line(im,[(540+(x-540)*.16,1450),(x,1920)],'#526064',3)
    for x,y,w in [(190,1568,57),(689,1704,87),(952,1807,71),(380,1850,63),(38,1781,70)]:
        line(im,C((x,y),(x+w*.3,y-5,x+w*.7,y+5,x+w,y)), '#8f8c7d',1.7)
    return im

def ground_shadow():
    im=D.canvas()
    oval(im,(224,1638,624,1695),(17,29,39,116))
    # Only the ground shadow is intentionally soft; alpha blur on neutral
    # dark pigment avoids the earlier skin-light halo problem.
    return im.filter(ImageFilter.GaussianBlur(10*D.ink.ss))

def step():
    im=D.canvas()
    metal(im,[(703,1350),(852,1350),(883,1369),(882,1659),(696,1659),(696,1369)],('#7f857c','#42565b'),w=4)
    metal(im,[(696,1369),(882,1369),(852,1350),(703,1350)],('#b5a68a','#777f75'),w=3)
    shape(im,[(710,1390),(868,1383),(868,1643),(710,1648)],'#53676b','#85918a',2)
    for y in (1432,1525,1619):line(im,[(712,y),(866,y-6)],'#77837d',2)
    line(im,[(704,1374),(878,1374)],'#c6b495',2.8)
    return im

def capsule():
    im=D.canvas();x,y=CENTER
    # Small brass travel capsule with a real handle grip and flat base.
    ring=C((x-26,y-30),(x-31,y-46,x-25,y-59,x-12,y-61),(x+2,y-69,x+21,y-64,x+27,y-51),(x+34,y-39,x+25,y-30,x+20,y-26))
    line(im,ring,'#5c5149',11);line(im,ring,'#d4a86c',7);line(im,C((x-25,y-45),(x-19,y-59,x-9,y-62,x+5,y-61)), '#f2d29a',2.5)
    # Full brass handle cap gives a solid declared contact pixel at 800,1260.
    shape(im,[(x-10,y-63),(x+11,y-63),(x+13,y-52),(x-12,y-52)],'#bd965f','#665347',1.4)
    outline=C((x-27,y-35),(x-37,y-27,x-36,y-9,x-36,y+14),(x-36,y+29,x-28,y+34,x-14,y+34),
         (x+6,y+34,x+23,y+34,x+32,y+28),(x+37,y+4,x+37,y-22,x+26,y-34),(x+12,y-42,x-12,y-42,x-27,y-35))
    metal(im,outline,('#b09976','#596a66'),w=3,axis='x')
    shape(im,[(x-22,y-29),(x+22,y-28),(x+22,y+24),(x-22,y+25)],'#42696c','#395358',1.6)
    line(im,[(x-22,y-25),(x+21,y-26)],'#c3b391',2)
    shape(im,[(x-27,y+24),(x+28,y+24),(x+30,y+32),(x-29,y+33)],'#b39465','#564f4a',1.6)
    shape(im,[(x,y-14),(x+12,y-2),(x,y+10),(x-12,y-2)],'#d8b980','#42565a',1.6)
    line(im,[(x-34,y-16),(x-32,y+20)],'#e1c79a',2.5)
    return im

def control_rows():
    rows=[]
    for ident,p in PIVOTS.items():
        r={'id':ident,'pivot':p,'transform':{'x':p[0],'y':p[1]}}
        if ident=='torso':r['parent']='pelvis'
        elif ident=='head' or ident.endswith('-upper'):r['parent']='torso'
        elif ident.endswith('-lower'):r['parent']=ident.replace('-lower','-upper')
        elif ident.endswith('-hand'):r['parent']=ident.replace('-hand','-lower')
        elif ident.endswith('-thigh'):r['parent']='pelvis'
        elif ident.endswith('-shin'):r['parent']=ident.replace('-shin','-thigh')
        elif ident.endswith('-foot'):r['parent']=ident.replace('-foot','-shin')
        rows.append(r)
    rows.append({'id':'capsule-control','pivot':list(CENTER),'transform':{'x':CENTER[0],'y':CENTER[1]}})
    return rows

def _make(folder,ss=2):
    global D
    out=Path(folder);out.mkdir(parents=True,exist_ok=False)
    old=D;D=Drawing(ss=ss)
    try:
        body_ink=D
        head_ink=Drawing(ss=ss);head_ink.ink=NativeInk(W,H,.88,(420*.12,680*.12),supersample=ss)
        for pose in POSES:
            D=head_ink
            for n,fn in [('head',head),('face',face)]:
                D.save(fn(pose),out/f'{n}-{pose}.png')
            D=body_ink;D.save(torso(pose),out/f'torso-{pose}.png')
        D=head_ink
        for pose in ('bend','inspect'):
            D.save(face(pose,blink=True),out/f'face-{pose}-blink.png')
        D=body_ink
        for side in ('left','right'):
            D.save(sleeve(side),out/f'{side}-sleeve-art.png')
            D.save(trouser(side),out/f'{side}-trouser-art.png')
            D.save(boot(side),out/f'{side}-boot.png')
        for kind in ('rest','open','pinch'):
            D.save(hand(kind),out/f'hand-{kind}.png')
        D.save(hand('rest','left'),out/'left-hand-rest.png')
        for name,fn in [('stage-far',stage),('ground-shadow',ground_shadow),('step-front',step),('capsule-art',capsule)]:
            D.save(fn(),out/(name+'.png'))
    finally:D=old
    rows=control_rows()
    art=[('stage-far','stage-far',None,-20),('ground-shadow','ground-shadow',None,-11),('step-front','step-front',None,-10),
      ('left-trouser-art','left-trouser-art',None,1),('right-trouser-art','right-trouser-art',None,2),
      ('left-boot','left-boot','left-foot',3),('right-boot','right-boot','right-foot',4),
      ('torso-art','torso-upright','torso',5),('left-sleeve-art','left-sleeve-art',None,6),
      ('head-art','head-upright','head',7),('face-art','face-upright','head',8),
      ('right-sleeve-art','right-sleeve-art',None,10),('capsule-art','capsule-art','capsule-control',11),
      ('hand-art','hand-rest','right-hand',12),('left-hand-art','left-hand-rest','left-hand',13)]
    for ident,asset,parent,z in art:
        r={'id':ident,'asset':asset+'.png','z':z}
        if parent:r['parent']=parent
        rows.append(r)
    doc={'version':1,'canvas':{'width':W,'height':H,'fps':FPS,'duration':5,'background':'#273d4b'},'layers':rows}
    neutral=out/'courier-neutral.json';neutral.write_text(json.dumps(doc,indent=2)+'\n')
    scene=Scene(neutral)
    spec=prior.INK.map_strip(sleeve_template.strip_spec());spec['layer']='right-sleeve-art'
    n,m,a,p=strip_mesh(scene,spec)
    meshmap={n:(m,a,p),'left-sleeve-art':(prior.mirror_mesh(m),[],[])}
    for side in ('left','right'):
        n,m,a,p=strip_mesh(scene,prior.leg_spec(side));meshmap[n]=(m,a,p)
    for r in rows:
        if r['id'] in meshmap:r['mesh']=meshmap[r['id']][0]
    final=out/'courier-scene.json';final.write_text(json.dumps(doc,indent=2)+'\n')
    s=Scene(final)
    checks={n:_verify(s,n,a,p) for n,(m,a,p) in meshmap.items()}
    (out/'mesh-report.json').write_text(json.dumps(checks,indent=2)+'\n')
    states={pose:{'torso-art':f'torso-{pose}.png','head-art':f'head-{pose}.png','face-art':f'face-{pose}.png'} for pose in POSES}
    contract={'canvas':[W,H],'fps':FPS,'ground':1666,'pivots':PIVOTS,'prop':CENTER,'prop_grip':PROP_GRIP,
              'grip_bind':HAND_GRIP,'left_sole':SOLE['left'],'right_sole':SOLE['right'],'pose_states':states,
              'blink_variants':{'bend':'face-bend-blink.png','inspect':'face-inspect-blink.png'},
              'hand_states':{'rest':'hand-rest.png','open':'hand-open.png','pinch':'hand-pinch.png'}}
    pins=[]
    for pose in POSES:
        for name,pt in [(f'torso-{pose}',PIVOTS['pelvis']),(f'torso-{pose}',PIVOTS['right-upper']),
                       (f'torso-{pose}',PIVOTS['left-upper']),(f'head-{pose}',PIVOTS['head'])]:
            with Image.open(out/(name+'.png')) as im:
                alpha=im.getpixel(tuple(round(v) for v in pt))[3]
                if alpha<128:raise ValueError(f'pose registration lost: {name} {pt}')
                pins.append({'asset':name,'point':pt,'alpha':alpha})
    for name,pt in [('hand-pinch',HAND_GRIP),('hand-pinch',PIVOTS['right-hand']),('hand-open',PIVOTS['right-hand']),
                  ('hand-rest',PIVOTS['right-hand']),('left-hand-rest',PIVOTS['left-hand']),('capsule-art',PROP_GRIP),
                  ('left-boot',SOLE['left']),('right-boot',SOLE['right'])]:
        with Image.open(out/(name+'.png')) as im:
            alpha=im.getpixel(tuple(round(v) for v in pt))[3]
            if alpha<128:raise ValueError(f'attachment lost: {name} {pt} {alpha}')
            pins.append({'asset':name,'point':pt,'alpha':alpha})
    contract['pin_checks']=pins
    (out/'courier-model-sheet.json').write_text(json.dumps(contract,indent=2)+'\n')
    s.frame(0).save(out/'courier-neutral-preview.png')
    # Actual full-canvas pose bank bind preview; same rigid controls and
    # independently drawn source variants, no copied raster transformations.
    for pose in POSES[1:]:
        d=copy.deepcopy(doc)
        for r in d['layers']:
            if r['id'] in states[pose]:r['asset']=states[pose][r['id']]
        f=out/f'courier-{pose}-scene.json';f.write_text(json.dumps(d,indent=2)+'\n')
        Scene(f).frame(0).save(out/f'courier-{pose}-preview.png')
    return final



def make(folder,ss=2):
    """Generate into a private stage and publish only a complete fixture."""
    target=_target(folder,folder=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.courier-art-') as td:
        stage=Path(td)/'courier'
        _make(stage,ss)
        _rename_noreplace(stage,target)
    return target/'courier-scene.json'

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder')
    args=parser.parse_args();print(make(args.folder))
