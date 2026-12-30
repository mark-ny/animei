"""A reproducible local inking revision to the original native explorer ORA.

A path-authored edit is applied to the exported paint layers, like an artist
inking in an ORA editor. It deliberately changes only interior RGB, preserving
the full registered alpha silhouette and all shot/rig metadata.
"""
import argparse,io,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image,ImageDraw
from anime_engine.registered_ora import export,revise
from anime_engine.core import Scene
from examples.registration_portrait_demo import curve

def ink_hand(image,left=False):
    out=image.copy();overlay=Image.new('RGBA',image.size);d=ImageDraw.Draw(overlay)
    def pts(p):return [(1080-x,y) if left else (x,y) for x,y in p]
    def line(p,col,w=2):d.line(pts(p),fill=col,width=w,joint='curve')
    # Three individually articulated knuckle creases and slim specular ink.
    line(curve((816,1234),(830,1238,845,1248,851,1259)),(134,80,66,180),2)
    line(curve((853,1263),(862,1255,867,1246,874,1241)),(118,75,63,170),2)
    line(curve((861,1272),(869,1268,877,1263,879,1257)),(136,86,70,175),2)
    line(curve((846,1280),(853,1281,859,1278,865,1273)),(151,91,71,180),2)
    line(curve((795,1226),(810,1221,826,1222,837,1229)),(255,216,171,170),2)
    line(curve((795,1263),(801,1279,812,1289,824,1293)),(232,174,127,150),2)
    out.alpha_composite(overlay);out.putalpha(image.getchannel('A'));return out

def ink_head(image):
    out=image.copy();overlay=Image.new('RGBA',image.size);d=ImageDraw.Draw(overlay)
    for points,col,w in [
      (curve((385,448),(413,376,470,334,535,322)),(130,161,181,118),2),
      (curve((405,445),(446,384,499,355,558,348)),(100,133,159,150),2),
      (curve((567,334),(615,337,666,368,701,405)),(169,184,184,125),2),
      (curve((577,346),(622,354,650,367,679,394)),(113,144,169,150),2),
      (curve((702,479),(713,528,709,578,685,620)),(200,135,98,130),2),
      (curve((659,641),(630,671,596,689,567,698)),(250,184,132,95),2)]:
        d.line(points,fill=col,width=w,joint='curve')
    out.alpha_composite(overlay);out.putalpha(image.getchannel('A'));return out

def edit_ora(source,target):
    with zipfile.ZipFile(source) as original,zipfile.ZipFile(target,'x',compression=zipfile.ZIP_STORED) as z:
        stack=ET.fromstring(original.read('stack.xml')).find('stack')
        edits={n.get('src'):n.get('name').split('__drawing-')[0] for n in stack}
        for item in original.infolist():
            data=original.read(item);name=edits.get(item.filename)
            if name in ('head-art','hand-art','left-hand-art'):
                im=Image.open(io.BytesIO(data)).convert('RGBA')
                changed=ink_head(im) if name=='head-art' else ink_hand(im,name=='left-hand-art')
                b=io.BytesIO();changed.save(b,format='PNG');data=b.getvalue()
            z.writestr(item.filename,data)
    # The paint demo edits individual layer records. A desktop editor would
    # regenerate its merged preview; revise deliberately trusts only those
    # named layers, never a cached mergedimage.

def make(scene,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    export(scene,['head-art','eyes-art','hand-art','left-hand-art'],out/'handoff')
    edit_ora(out/'handoff/artwork.ora',out/'edited.ora')
    report=revise(scene,out/'handoff/registration.json',out/'edited.ora',out/'revision')
    before=Scene(scene);after=Scene(out/'revision'/Path(scene).name)
    before.frame(0).save(out/'before.png');after.frame(0).save(out/'after.png')
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scene');p.add_argument('folder');a=p.parse_args();print(make(a.scene,a.folder))
