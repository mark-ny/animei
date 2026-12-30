"""A new original relaxed hand silhouette and explicit registered review."""
import argparse,json
from pathlib import Path
from anime_engine.geometry_revision import inspect,apply
from anime_engine.core import Scene
from examples.full_body_explorer_demo import INK
from examples.registration_portrait_demo import curve

def hand():
    im=INK.canvas()
    # Retain established wrist/cuff axis. Individual fingers now curl gently
    # instead of an undifferentiated oval; the thumb has its own silhouette.
    outline=curve((423,449),(421,458,416,468,418,478),
       (420,483,424,482,427,475),(427,485,429,496,433,498),
       (438,501,441,497,440,489),(442,499,447,500,449,495),
       (451,491,450,485,450,482),(454,490,459,487,459,482),
       (458,475,454,466,453,460),(452,450,444,445,437,446),
       (430,445,426,446,423,449))
    INK.shape(im,outline,'#d59a74','#242038',1.8)
    INK.shape(im,curve((424,468),(428,468,434,474,437,483),(443,485,451,477,452,468),
       (451,481,448,487,444,493),(437,488,431,484,427,481),(424,478,424,472,424,468)),'#c18466')
    for p in [((427,475),(427,470,428,466,431,461)),((440,489),(439,484,439,480,438,476)),
              ((450,482),(448,477,447,473,445,470))]:
        INK.stroke(im,curve(p[0],tuple(v for pair in p[1:] for v in pair)),'#985f50',.85)
    INK.stroke(im,curve((426,457),(434,454,442,455,446,459)),'#efc09a',1)
    for x,y in [(432,491),(442,492),(452,482)]:
        INK.oval(im,(x,y,x+3,y+4),'#ebb295')
    return im

def make(scene,folder):
    p=Path(folder);p.mkdir(parents=True,exist_ok=False)
    INK.save(hand(),p/'hand-new.png')
    (p/'anchors.json').write_text(json.dumps({'version':1,'anchors':[
      {'id':'wrist','point':[650,1090]},{'id':'palm','point':[650,1135]}]},indent=2)+'\n')
    report=inspect(scene,'hand-art',p/'hand-new.png',p/'anchors.json',p/'review')
    # The example author approves their own original test drawing only.
    # An interactive workflow must present the report and use the chosen
    # digest; never fabricate approval for another artist's drawing.
    apply(scene,'hand-art',p/'hand-new.png',p/'anchors.json',report['approval_sha256'],p/'revision')
    Scene(p/'revision'/Path(scene).name).frame(0).save(p/'revised-render.png')
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scene');p.add_argument('folder');a=p.parse_args();print(make(a.scene,a.folder))
