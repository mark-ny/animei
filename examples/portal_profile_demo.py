"""Original native profile full-body explorer and opening, occluding observatory portal."""
from __future__ import annotations
import argparse,copy,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFilter
from anime_engine.core import Scene
from anime_engine.mesh_strip import strip_mesh,_verify
from examples import three_quarter_explorer_demo as ink

I=ink.I;C=ink.C;shape=ink.shape;stroke=ink.stroke;oval=ink.oval;gradient=ink.gradient
W,H,FPS=1080,1920,24
INK=ink.INK;GOLD=ink.GOLD;RIM=ink.RIM
PIVOTS={'pelvis':(165,540),'torso':(165,540),'head':(175,330),
 'right-upper':(202.5,380),'right-lower':(237.5,480),'right-hand':(267.5,410),
 'left-upper':(142.5,385),'left-lower':(132.5,490),'left-hand':(145,590),
 'right-thigh':(182.5,550),'right-shin':(192.5,690),'right-foot':(205,817.5),
 'left-thigh':(147.5,552.5),'left-shin':(142.5,690),'left-foot':(137.5,817.5),
 'lantern-control':(297.5,432.5)}
GRIP=(279,390);GROUND=833
SOLES={'right':[435,1666],'left':[300,1666]}

def head(away=False):
    im=I.canvas()
    if not away:
        hair=C((105,314),(75,284,70,223,80,178),(88,133,119,103,161,104),
          (202,95,237,121,240,165),(251,210,234,241,237,268),(244,306,233,321,254,345),
          (224,359,199,356,181,344),(154,355,123,355,102,336),(106,328,108,322,105,314))
        face=C((132,171),(152,151,180,153,204,169),(227,182,234,199,234,215),
          (236,226,243,234,253,240),(260,246,257,252,249,254),(245,259,249,265,245,272),
          (243,281,236,290,225,301),(214,312,200,315,187,311),(165,306,148,294,137,279),
          (120,256,118,228,121,207),(124,186,128,176,132,171))
        fringe=C((83,194),(83,146,118,111,163,107),(207,102,235,128,242,162),
          (247,181,241,196,235,208),(229,187,214,177,199,173),(182,188,166,190,150,183),
          (133,197,125,207,121,225),(112,228,102,218,96,209),(89,204,85,202,83,194))
    else:
        # Rear-side view independently re-inked: hair obscures the cheek and
        # the ear sits farther back, bob mass and pin placement remain.
        hair=C((100,316),(69,281,66,218,80,174),(91,129,126,101,168,103),
          (210,98,239,126,244,163),(249,205,235,235,238,265),(242,302,231,325,249,345),
          (219,360,193,355,176,344),(148,356,122,353,101,337),(106,329,106,321,100,316))
        face=C((171,174),(191,158,218,172,231,195),(241,209,240,225,241,231),
          (247,239,254,242,253,248),(250,254,246,257,247,263),(247,275,235,291,224,300),
          (211,307,195,307,184,299),(167,287,161,274,162,253),(159,229,159,191,171,174))
        fringe=C((82,193),(86,144,123,108,168,107),(211,104,239,129,245,164),
          (249,182,243,202,237,215),(232,194,220,182,207,177),(192,190,185,199,180,218),
          (171,236,165,256,167,277),(159,297,143,308,125,312),(106,286,94,244,82,193))
    gradient(im,hair,('#20334e','#33485f'));stroke(im,hair,INK,1.8)
    shape(im,C((83,211),(79,249,92,296,111,319),(131,342,149,347,174,342),(153,313,143,284,140,256),(134,227,107,205,83,211)),'#2b4059')
    for p,col,w in [(C((87,220),(92,264,110,307,137,329)),'#6b8b9e',1.1),
                     (C((100,265),(110,296,121,317,145,334)),'#46637c',.65)]:stroke(im,p,col,w)
    ear=C((132,224),(120,217,112,228,117,242),(121,257,130,263,140,253),(146,243,142,231,132,224))
    gradient(im,ear,('#ad735d','#e9b28c'));stroke(im,ear,INK,1.2)
    gradient(im,face,('#b77b65','#efba91'));stroke(im,face,INK,1.6)
    if not away:
        shape(im,C((132,188),(124,214,125,247,135,268),(151,293,169,306,188,311),(160,308,141,296,132,281),(120,260,117,226,132,188)),'#c28b72')
        stroke(im,C((235,225),(238,236,249,244,253,247),(252,251,247,252,243,251)),'#9b6659',.9)
        stroke(im,C((245,276),(237,291,224,303,204,311)),RIM,1.1)
        for x,y in [(169,258),(176,258),(183,260)]:oval(im,(x-.8,y-.8,x+.8,y+.8),'#a16b5d')
    else:
        stroke(im,C((240,232),(245,240,252,244,250,249)),RIM,.9)
    gradient(im,fringe,('#1e3049','#43566c'));stroke(im,fringe,INK,1.9)
    shape(im,C((87,184),(95,145,128,118,163,114),(140,130,120,153,112,172),(101,183,94,190,87,194)),'#4c6b82')
    shape(im,C((171,111),(204,109,232,132,239,159),(217,141,192,132,177,129)),'#577086')
    for p,col,w in [(C((92,180),(111,143,136,127,163,118)),'#a3b7bc',1),
        (C((175,117),(204,122,225,140,236,158)),'#c8b697',.85),
        (C((213,164),(229,177,234,191,233,201)),'#798fa0',.7)]:stroke(im,p,col,w)
    stroke(im,[(220,165),(233,179)],GOLD,2.1);stroke(im,[(217,170),(230,185)],'#ffe3a6',1.45)
    oval(im,(122,246,133,263),None,'#d2a666',2.15);stroke(im,C((125,247),(135,248,136,259,128,263)),RIM,.85)
    return im

def eyes(kind,away=False):
    im=I.canvas()
    if away:
        # Tiny visible outer eye at edge of turned face, not a frontal face
        # recycled onto the rear silhouette.
        stroke(im,C((228,222),(235,220,239,221,241,224)),INK,1.2)
        if kind!='closed':oval(im,(233,220,237,225),'#366d78','#26394b',.65)
        return im
    if kind=='closed':stroke(im,C((184,221),(198,227,211,227,223,220)),INK,1.65);return im
    top=218 if kind=='half' else 209
    p=C((182,221),(192,top,211,top,225,221),(212,232,192,230,182,221))
    shape(im,p,'#f1e6cf',INK,.95);cx=210 if kind=='look-right' else 204;cy=221
    oval(im,(cx-7,cy-7,cx+7,cy+7),'#3f8087','#244453',.65)
    oval(im,(cx-3.7,cy-5,cx+3.7,cy+4.8),'#1c3548');oval(im,(cx-3.2,cy-4.5,cx-.4,cy-1.5),'#fff5dc')
    stroke(im,C((182,221),(192,top,211,top,225,221)),INK,1.55)
    return im

def brows(away=False):
    im=I.canvas()
    if away:stroke(im,C((230,212),(234,210,238,212,241,214)),'#4d3a49',1.2)
    else:stroke(im,C((184,205),(196,199,211,201,224,208)),'#4b3946',2)
    return im

def mouth(away=False):
    im=I.canvas();p=C((225,277),(232,280,239,279,244,274)) if not away else C((238,273),(241,274,243,273,244.5,271.5))
    stroke(im,p,'#8c5360',1.2);return im

def torso(away=False):
    im=I.canvas()
    neck=C((156,304),(160,318,159,332,151,344),(170,360,189,359,201,345),(190,329,189,316,193,305),(180,300,169,301,156,304))
    gradient(im,neck,('#ad715d','#ebb38c'));stroke(im,neck,INK,1.3)
    if away:
        outline=C((128,349),(148,338,162,337,177,338),(196,345,210,360,217,381),(224,420,209,463,205,496),
            (203,519,213,537,216,558),(182,570,137,568,112,554),(117,530,118,505,115,480),
            (107,446,102,403,109,379),(113,364,119,354,128,349))
    else:
        outline=C((131,348),(149,340,167,337,180,341),(199,347,209,363,217,381),(226,417,211,457,205,496),
            (202,518,211,539,216,557),(181,569,139,568,114,554),(118,531,119,506,115,480),
            (108,447,103,406,110,381),(114,363,123,353,131,348))
    gradient(im,outline,('#205165','#5d9d9d'));stroke(im,outline,INK,1.9)
    shape(im,C((116,378),(126,360,144,349,160,345),(154,380,149,410,150,443),(150,491,147,534,144,560),(130,559,117,556,114,552),(120,520,119,499,115,478),(108,439,109,400,116,378)),'#3e7f88')
    if away:
        # Rear side shows a shaped pack panel, with the cross-body strap now
        # crossing posterior rather than a duplicate of the front coat.
        pack=C((117,376),(106,375,94,390,93,411),(89,442,95,474,107,493),
           (127,503,146,501,157,489),(163,457,158,406,150,389),(143,378,127,375,117,376))
        gradient(im,pack,('#2b4556','#556d73'));stroke(im,pack,'#223443',1.6)
        stroke(im,C((108,391),(116,382,137,384,147,395)),'#9ba9a5',1)
        shape(im,[(104,434),(149,438),(148,465),(103,459)],'#405a65',INK,.8)
        stroke(im,[(105,438),(148,442)],'#9eac9d',.85)
        stroke(im,C((158,350),(167,375,166,420,158,463)),GOLD,1.2)
    else:
        shape(im,[(167,345),(184,359),(202,349),(197,554),(158,554)],'#283b4b',INK,1.05)
        shape(im,[(129,351),(161,344),(181,359),(158,401),(151,381),(137,407),(128,378)],'#77aaa7',INK,1.4)
        shape(im,[(201,352),(218,381),(208,407),(199,385),(190,409),(181,359)],'#558b8f',INK,1.25)
        stroke(im,[(182,362),(182,553)],'#90acaa',.9)
        for y in (412,458,505):oval(im,(179,y-2.5,184,y+2.5),GOLD,'#64574a',.55)
        shape(im,[(132,388),(140,384),(194,543),(187,549)],'#a08066',INK,.9);stroke(im,[(136,388),(190,545)],'#dfb88d',.7)
        shape(im,[(130,479),(153,482),(152,512),(128,509)],'#397887',INK,.9);stroke(im,[(130,482),(152,486)],'#9fb8ad',.8)
    shape(im,[(115,538),(212,538),(216,554),(114,554)],'#27394a',INK,1.2)
    shape(im,[(174,538),(191,538),(191,554),(174,554)],GOLD,INK,.8);shape(im,[(179,542),(187,542),(187,550),(179,550)],'#38474e')
    for p in [C((118,421),(128,435,134,450,135,467)),C((200,437),(208,450,209,472,201,488))]:stroke(im,p,'#4d8791',1)
    return im

def far_arm():
    im=I.canvas()
    outline=C((138,366),(126,367,116,385,115,409),(113,434,118,468,120,490),
       (122,522,132,552,132,579),(133,592,143,598,154,592),(164,586,164,574,161,563),
       (156,543,152,521,151,495),(151,463,152,425,158,399),(162,380,151,366,138,366))
    gradient(im,outline,('#234f60','#4f8b91'));stroke(im,outline,INK,1.6)
    shape(im,[(132,563),(160,563),(162,579),(158,591),(134,591),(131,578)],'#254b60',INK,1)
    stroke(im,[(135,569),(157,569)],'#9cb6ad',.9)
    stroke(im,C((133,381),(128,417,130,457,135,488),(141,529,141,549,146,559)),'#6fa5a3',1)
    return im

def far_hand():
    im=I.canvas();p=C((137,589),(136,601,136,616,141,621),(145,626,151,625,154,619),
       (160,615,161,606,157,598),(157,591,151,587,147,587),(143,587,140,587,137,589))
    gradient(im,p,('#b77c66','#e8ad87'));stroke(im,p,INK,1.25)
    stroke(im,C((143,607),(146,613,149,617,150,619)),'#946155',.7)
    return im

def near_arm():
    im=I.canvas()
    outline=C((200,363),(218,360,231,381,236,404),(243,427,250,454,251,471),
       (261,468,266,441,263,426),(257,413,254,402,259,395),(268,388,282,394,286,405),
       (292,429,290,460,283,483),(272,505,254,515,238,508),(221,502,212,487,206,467),
       (200,447,190,421,187,400),(185,383,190,368,200,363))
    gradient(im,outline,('#2b6170','#6daaa7'));stroke(im,outline,INK,1.7)
    shape(im,C((204,381),(216,405,222,438,232,468),(240,489,254,500,269,486),(280,470,281,442,277,421),
       (281,452,275,481,260,502),(243,510,228,493,218,468),(209,436,198,410,204,381)),'#356e7a')
    stroke(im,C((210,380),(224,414,228,445,241,475),(250,493,265,493,276,469),(281,454,282,432,278,414)),'#a7b8aa',1.2)
    shape(im,C((258,401),(262,390,270,390,279,394),(287,398,290,407,286,417),(277,425,269,425,260,420),(259,413,258,407,258,401)),'#30596a',INK,1.25)
    stroke(im,[(264,403),(283,407)],RIM,.85)
    return im

def near_hand():
    im=I.canvas();outline=C((260,404),(259,393,260,384,267,379),(272,374,279,376,283,382),
       (290,381,294,386,291,391),(296,392,296,398,290,401),(291,408,282,408,278,413),
       (270,417,262,415,260,410),(260,407,260,405,260,404))
    gradient(im,outline,('#b87e65','#efb68a'));stroke(im,outline,INK,1.3)
    stroke(im,C((268,383),(274,380,280,382,283,387)),'#f7cca1',.85)
    for p in [C((279,388),(283,390,288,391,291,392)),C((278,398),(282,400,286,401,290,400))]:stroke(im,p,'#9b6353',.7)
    return im

def lantern():
    im=I.canvas();x,y=PIVOTS['lantern-control']
    oval(im,(x-22,y-46,x+23,y-15),None,'#795e48',5)
    oval(im,(x-21,y-45,x+22,y-16),None,GOLD,1.5)
    stroke(im,C((276,391),(280,385,285,385,291,387)),GOLD,6)
    top=[(x-31,y-24),(x+32,y-24),(x+27,y-34),(x-25,y-34)]
    gradient(im,top,('#705547','#e9c481'));stroke(im,top+[top[0]],'#374248',1)
    frame=[(x-29,y-23),(x+29,y-23),(x+23,y+37),(x-22,y+37)]
    gradient(im,frame,('#435363','#ba9466'));stroke(im,frame,'#27394a',1.2)
    glass=[(x-19,y-15),(x+19,y-15),(x+15,y+29),(x-14,y+29)]
    gradient(im,glass,('#b1844e','#ffe3a3'),'y');stroke(im,glass,'#d4aa6a',.9)
    oval(im,(x-5,y-7,x+5,y+24),'#fff4bf')
    stroke(im,[(x-24,y-19),(x-19,y+32)],GOLD,3);stroke(im,[(x+23,y-19),(x+19,y+32)],GOLD,3)
    base=[(x-24,y+31),(x+24,y+31),(x+31,y+43),(x-31,y+43)]
    gradient(im,base,('#5e5148','#c09b64'));stroke(im,base+[base[0]],'#2e3a41',1)
    return im

def lantern_glow():
    im=I.canvas();x,y=PIVOTS['lantern-control']
    oval(im,(x-58,y-58,x+58,y+58),(255,170,63,95))
    return im.filter(ImageFilter.GaussianBlur(14*I.scale*I.ss))

def trousers(side):
    im=I.canvas();x0,y0=PIVOTS[side+'-thigh'];x1,y1=PIVOTS[side+'-shin'];x2,y2=PIVOTS[side+'-foot']
    # Profile-specific trousers with kneecap oriented forward, asymmetrical
    # seam, and wide clean bend topology. Separate boot attachment.
    outline=C((x0-25,y0-17),(x0-34,y0+34,x1-27,y1-45,x1-24,y1),
       (x1-25,y1+44,x2-19,y2-29,x2-19,y2+7),
       (x2-7,y2+11,x2+9,y2+11,x2+20,y2+7),
       (x2+22,y2-38,x1+28,y1+41,x1+27,y1),
       (x1+28,y1-41,x0+30,y0+12,x0+23,y0-17),
       (x0+9,y0-22,x0-8,y0-22,x0-25,y0-17))
    gradient(im,outline,('#27374e','#42576c') if side=='right' else ('#202f43','#34485d'));stroke(im,outline,INK,1.8)
    shape(im,C((x0-19,y0-2),(x0-13,y0+50,x1-14,y1-20,x1-13,y1+6),
       (x1-12,y1+44,x2-14,y2-25,x2-13,y2+6),(x2-7,y2+8,x2-3,y2+2,x2-2,y2-11),
       (x2-3,y2-63,x1-1,y1+29,x1-3,y1-1),(x1-4,y1-43,x0-1,y0+38,x0-9,y0-7)),'#41556b' if side=='right' else '#34495c')
    stroke(im,C((x0+18,y0-3),(x0+23,y0+55,x1+20,y1-30,x1+19,y1+6),
       (x1+20,y1+42,x2+15,y2-25,x2+15,y2+2)),'#718391' if side=='right' else '#536c7d',.8)
    for y in (-12,1,13):stroke(im,C((x1-20,y1+y),(x1-4,y1+y+6,x1+10,y1+y+5,x1+21,y1+y-1)),'#64778b',1)
    shape(im,[(x0-18,y0+30),(x0+9,y0+32),(x0+8,y0+66),(x0-18,y0+62)],'#354a60',INK,.9)
    stroke(im,[(x0-16,y0+35),(x0+9,y0+37)],'#788c96',.7)
    return im

def boot(side):
    im=I.canvas();x,y=PIVOTS[side+'-foot'];sole=GROUND-y
    p=C((x-19,y-12),(x-8,y-13,x+7,y-13,x+19,y-13),
      (x+23,y-4,x+23,y+1,x+28,y+4),(x+38,y+5,x+42,y+8,x+43,y+12),
      (x+43,y+sole,x+29,y+sole,x+14,y+sole),(x-4,y+sole,x-19,y+sole,x-21,y+sole-3),
      (x-23,y+7,x-20,y-3,x-19,y-12))
    gradient(im,p,('#17283e','#30485d'));stroke(im,p,INK,1.5)
    shape(im,[(x-19,y+sole-4),(x+42,y+sole-4),(x+42,y+sole),(x-19,y+sole)],'#465f6b',INK,.85)
    stroke(im,[(x-18,y+sole-4),(x+40,y+sole-4)],'#81959b',1.1)
    for yy in (-3,2,7):stroke(im,[(x-10,y+yy),(x+12,y+yy)],'#8c9d97',.8)
    return im

def leg_spec(side):
    names=[side+'-thigh',side+'-shin',side+'-foot'];(x0,y0),(x1,y1),(x2,y2)=(PIVOTS[n] for n in names)
    stations=[(x0,y0-31,36,{'pelvis':.7,names[0]:.3}),(x0,y0,36,{'pelvis':.4,names[0]:.6}),
      (x0,y0+38,35,{names[0]:1}),((x0+x1)/2,y1-57,34,{names[0]:.88,names[1]:.12}),
      (x1,y1-28,34,{names[0]:.68,names[1]:.32}),(x1,y1,34,{names[0]:.5,names[1]:.5}),
      (x1,y1+28,33,{names[0]:.32,names[1]:.68}),((x1+x2)/2,y1+57,33,{names[0]:.12,names[1]:.88}),
      (x2,y2-28,30,{names[1]:1}),(x2,y2,30,{names[1]:1}),(x2,y2+19,30,{names[1]:1})]
    sections=[{'left':[x-w,y],'right':[x+w,y],'weights':v} for x,y,w,v in stations]
    anchors=[{'id':q,'section':i,'column':2,'control':n,'point':list(PIVOTS[n])} for q,i,n in zip(('hip','knee','ankle'),(1,5,9),names)]
    return I.map_strip({'version':1,'layer':side+'-trouser-art','columns':5,'sections':sections,'anchors':anchors,
       'test_poses':[{names[0]:a,names[1]:b} for a in (-35,0,35) for b in (0,35,65,85)]})

def arch_shape():
    return C((340,833),(340,650,340,400,340,300),(340,236,370,202,420,202),
      (470,202,500,238,500,300),(500,500,500,690,500,833))

def backdrop():
    im=I.canvas();gradient(im,[(0,0),(540,0),(540,960),(0,960)],('#152b43','#556370'),'y')
    # Receding hall and masonry, with a distant arch and tall window.
    for x,w,h in [(24,115,340),(169,118,375)]:
        arch=C((x,755),(x,540,x,400,x,h),(x,h-85,x+w/2,h-128,x+w/2,h-128),(x+w,h-83,x+w,h-25,x+w,h),(x+w,580,x+w,650,x+w,755))
        gradient(im,arch,('#2d435c','#23374c'));stroke(im,arch,'#5b7383',4);stroke(im,arch,'#263a50',1.5)
    oval(im,(184,309,226,351),'#adc2c8');oval(im,(197,300,233,344),'#2d435c')
    for y in (410,535,660,755):stroke(im,[(0,y),(540,y)],'#60717d',1)
    shape(im,[(0,755),(540,755),(540,960),(0,960)],'#495c69')
    for y in (776,804,833,882,937):stroke(im,[(0,y),(540,y)],'#76868a',.85)
    for x in (-200,0,150,300,450,600,760):
        stroke(im,[(270+(x-270)*.25,755),(x,960)],'#344956',1.1)
    return im

def aperture():
    im=I.canvas();shape(im,arch_shape(),'white');return im

def interior():
    im=I.canvas();p=arch_shape();gradient(im,p,('#4d5960','#d0a06b'),'x')
    # The revealed exit looks deeper than the doorway; warm paving and distant
    # leading lines offer a real target rather than a flat black aperture.
    shape(im,[(340,630),(500,630),(500,833),(340,833)],'#7d7465')
    for x in (350,385,420,455,490):stroke(im,[(420+(x-420)*.22,630),(x,833)],'#d3b58b',.9)
    for y in (657,701,755,801):stroke(im,[(340,y),(500,y)],'#ad9a7f',.8)
    oval(im,(407,244,432,269),'#f7d59d')
    for x,y in [(371,322),(462,295),(401,375),(480,410)]:oval(im,(x-1.5,y-1.5,x+1.5,y+1.5),'#d5bd94')
    return im

def door_leaf(side):
    im=I.canvas();x0,x1=(340,420) if side=='left' else (420,500)
    gradient(im,[(x0,198),(x1,198),(x1,833),(x0,833)],('#30465a','#59707a'))
    stroke(im,[(x0+1,202),(x0+1,833)],'#263b4e',1.4);stroke(im,[(x1-1,202),(x1-1,833)],'#263b4e',1.4)
    for y0,y1 in [(260,432),(450,625),(643,808)]:
        p=[(x0+8,y0),(x1-8,y0),(x1-8,y1),(x0+8,y1)]
        shape(im,p,'#385465','#83928e',1)
        stroke(im,[(x0+12,y0+5),(x1-12,y0+5)],'#9ca69c',.7)
    # coherent halves of the recognizable compass emblem from prior shot
    cx=420;cy=490
    plate=I.canvas()
    for r in (37,30):oval(plate,(cx-r,cy-r,cx+r,cy+r),None,'#b4ac8f',.85)
    shape(plate,[(cx,cy-27),(cx+6,cy-6),(cx+25,cy),(cx+6,cy+6),(cx,cy+27),(cx-6,cy+6),(cx-25,cy),(cx-6,cy-6)],'#536d75','#b6b49b',.8)
    # crop the independent left/right painted panel into its own leaf.
    b=I.points([(x0,0),(x1,960)]);im.alpha_composite(plate.crop((b[0][0],b[0][1],b[1][0],b[1][1])),(b[0][0],b[0][1]))
    x=x1-8 if side=='left' else x0+8
    oval(im,(x-2.5,cy+47,x+2.5,cy+66),'#bba077','#344a53',.8)
    return im

def door_frame():
    im=I.canvas();p=arch_shape()
    stroke(im,p,'#1c2e42',13);stroke(im,p,'#73838b',8);stroke(im,p,'#a6aba1',1.5)
    # Stone threshold visible under feet, directly on grade y833.
    shape(im,[(330,826),(500,826),(516,833),(325,833)],'#8c9187','#4a5c66',1)
    return im

def front_jamb():
    im=I.canvas()
    # Physical foreground column occludes walker beyond x=950. Broad
    # perspective face and edge, no alpha fade masquerading as a doorway.
    p=[(500,192),(540,183),(540,960),(475,960),(475,840),(487,830),(487,295)]
    gradient(im,p,('#6f7e82','#263b4f'));stroke(im,p,'#253748',1.4)
    shape(im,[(500,192),(510,195),(510,817),(495,832),(487,830),(487,295)],'#80908e')
    stroke(im,[(500,207),(500,817)],'#b0b0a1',1.2)
    for y in (352,525,698,831):stroke(im,[(487,y),(540,y)],'#495c66',1)
    return im

def reveal():
    im=I.canvas();oval(im,(340,290,500,830),(255,186,95,67));return im.filter(ImageFilter.GaussianBlur(20*I.scale*I.ss))

def shadow():
    im=I.canvas();oval(im,(105,822,265,846),(12,24,35,110));return im.filter(ImageFilter.GaussianBlur(5*I.scale*I.ss))

def make(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    functions=[('head-profile',lambda:head(False)),('head-away',lambda:head(True)),('torso-profile',lambda:torso(False)),('torso-away',lambda:torso(True)),
       ('brows-profile',lambda:brows(False)),('brows-away',lambda:brows(True)),('mouth-profile',lambda:mouth(False)),('mouth-away',lambda:mouth(True)),
       ('left-sleeve-art',far_arm),('left-hand-art',far_hand),('sleeve-art',near_arm),('hand-grip',near_hand),
       ('lantern',lantern),('lantern-glow',lantern_glow),('stage-far',backdrop),('portal-aperture',aperture),('portal-interior',interior),
       ('door-left',lambda:door_leaf('left')),('door-right',lambda:door_leaf('right')),('door-frame',door_frame),('door-front',front_jamb),
       ('portal-reveal',reveal),('ground-shadow',shadow)]
    for side in ('left','right'):
        functions.extend([(side+'-trouser-art',lambda side=side:trousers(side)),(side+'-boot-art',lambda side=side:boot(side))])
    for pose,away in [('profile',False),('away',True)]:
        for n in ('neutral','look-right','half','closed'):functions.append((f'eyes-{pose}-{n}',lambda n=n,away=away:eyes(n,away)))
    for name,fn in functions:I.save(fn(),out/(name+'.png'))
    rows=[]
    for ident,p in PIVOTS.items():
        x,y=I.point(p);r={'id':ident,'pivot':[x,y],'transform':{'x':x,'y':y}}
        if ident=='torso':r['parent']='pelvis'
        elif ident=='head' or ident.endswith('-upper'):r['parent']='torso'
        elif ident.endswith('-lower'):r['parent']=ident.replace('-lower','-upper')
        elif ident.endswith('-hand'):r['parent']=ident.replace('-hand','-lower')
        elif ident.endswith('-thigh'):r['parent']='pelvis'
        elif ident.endswith('-shin'):r['parent']=ident.replace('-shin','-thigh')
        elif ident.endswith('-foot'):r['parent']=ident.replace('-foot','-shin')
        elif ident=='lantern-control':r['parent']='right-hand'
        rows.append(r)
    arts=[('stage-far','stage-far',None,-30),('portal-aperture','portal-aperture',None,-29),
      ('portal-interior','portal-interior',None,-28),('portal-reveal','portal-reveal',None,-27),
      ('door-left','door-left',None,-26),('door-right','door-right',None,-25),('door-frame','door-frame',None,-24),
      ('ground-shadow','ground-shadow',None,-10),('left-trouser-art','left-trouser-art',None,1),('left-boot-art','left-boot-art','left-foot',2),
      ('left-sleeve-art','left-sleeve-art','left-upper',3),('left-hand-art','left-hand-art','left-hand',3.5),
      ('right-trouser-art','right-trouser-art',None,4),('right-boot-art','right-boot-art','right-foot',5),('torso-art','torso-profile','torso',6),
      ('head-art','head-profile','head',7),('eyes-art','eyes-profile-look-right','head',8),('brows-art','brows-profile','head',9),('mouth-art','mouth-profile','head',10),
      ('sleeve-art','sleeve-art','right-upper',11),('lantern-glow','lantern-glow','lantern-control',11.5),('lantern-art','lantern','lantern-control',12),
      ('hand-art','hand-grip','right-hand',13),('door-front','door-front',None,30)]
    for ident,asset,parent,z in arts:
        r={'id':ident,'asset':asset+'.png','z':z}
        if parent:r['parent']=parent
        if ident=='portal-aperture':r['matte_only']=True
        if ident in ('portal-interior','portal-reveal','door-left','door-right'):r['alpha_matte']='portal-aperture'
        if ident=='portal-reveal':r['transform']={'opacity':.2};r['blend_mode']='screen'
        if ident=='lantern-glow':r['transform']={'opacity':.5}
        rows.append(r)
    doc={'version':1,'canvas':{'width':W,'height':H,'fps':FPS,'duration':7,'background':'#253a4f'},'layers':rows}
    neutral=out/'profile-neutral.json';neutral.write_text(json.dumps(doc,indent=2)+'\n')
    s=Scene(neutral);meshmap={}
    for side in ('left','right'):
        n,m,a,p=strip_mesh(s,leg_spec(side));meshmap[n]=(m,a,p)
    for r in rows:
        if r['id'] in meshmap:r['mesh']=meshmap[r['id']][0]
    scene=out/'portal-profile-scene.json';scene.write_text(json.dumps(doc,indent=2)+'\n')
    s=Scene(scene);checks={n:_verify(s,n,a,p) for n,(m,a,p) in meshmap.items()}
    (out/'mesh-report.json').write_text(json.dumps(checks,indent=2)+'\n');s.frame(0).save(out/'profile-preview.png')
    away=copy.deepcopy(doc)
    swap={'head-art':'head-away','torso-art':'torso-away','eyes-art':'eyes-away-look-right','brows-art':'brows-away','mouth-art':'mouth-away'}
    for r in away['layers']:
        if r['id'] in swap:r['asset']=swap[r['id']]+'.png'
        if r['id']=='door-left':r['transform']={'x':-176}
        if r['id']=='door-right':r['transform']={'x':176}
        if r['id']=='portal-reveal':r['transform']['opacity']=.75
    awayfile=out/'portal-away-scene.json';awayfile.write_text(json.dumps(away,indent=2)+'\n');Scene(awayfile).frame(0).save(out/'away-preview.png')
    coords={'grip':I.point(GRIP),'wrist':I.point(PIVOTS['right-hand']),'soles':SOLES,'ground':GROUND*2,
      'pivots':{k:I.point(v) for k,v in PIVOTS.items()},'door':{'left':'door-left','right':'door-right','travel':176,'aperture':[680,400,1000,1666],'front_jamb_x':950},
      'pose_variants':{'profile':{'torso':'torso-profile.png','head':'head-profile.png','eyes':'eyes-profile-look-right.png','brows':'brows-profile.png','mouth':'mouth-profile.png'},
                       'away':{'torso':'torso-away.png','head':'head-away.png','eyes':'eyes-away-look-right.png','brows':'brows-away.png','mouth':'mouth-away.png'}}}
    coords['pose_states']={pose:{'torso-art':row['torso'],'head-art':row['head'],'eyes-art':row['eyes'],'brows-art':row['brows'],'mouth-art':row['mouth']} for pose,row in coords['pose_variants'].items()}
    (out/'portal-model-sheet.json').write_text(json.dumps(coords,indent=2)+'\n')
    for n,xy in [('hand-grip',coords['grip']),('lantern',coords['grip']),('hand-grip',coords['wrist']),('sleeve-art',coords['wrist']),('left-boot-art',SOLES['left']),('right-boot-art',SOLES['right'])]:
        with Image.open(out/(n+'.png')) as im:
            if im.getpixel(tuple(round(v) for v in xy))[3]<128:raise ValueError('registered anchor outside artwork: '+n)
    return scene
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');print(make(p.parse_args().folder))
