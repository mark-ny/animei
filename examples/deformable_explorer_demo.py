"""Original explorer with a connected, weighted jacket sleeve."""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
from examples.registration_portrait_demo import canvas,curve,shape,stroke,save,INK
from examples.pose_atlas_demo import COAT,DARK,LIGHT
from examples.articulated_explorer_demo import make as make_rigid
from anime_engine.mesh_strip import author


def sleeve():
    im=canvas()
    # One piece of jacket artwork from shoulder to cuff. There is no hard
    # proximal/distal overlay seam at the elbow; the mesh deforms this ink.
    outline=curve((390,267),(408,267,422,293,431,321),(442,342,448,360,449,377),
        (449,400,450,427,452,443),(453,454,447,465,435,468),
        (421,469,414,459,415,444),(415,418,410,394,410,376),
        (409,357,398,335,389,320),(378,303,369,282,381,272),(383,269,386,267,390,267))
    shape(im,outline,COAT,INK,3)
    shape(im,curve((412,289),(428,316,439,343,442,365),(446,390,446,414,449,435),
                   (450,443,446,450,441,453),(436,431,436,406,433,382),
                   (431,355,417,326,404,298),(405,292,408,289,412,289)),DARK)
    # Continuous curved highlight, gentle fabric folds at elbow, separate cuff.
    stroke(im,curve((388,278),(401,294,412,318,417,337),(423,352,425,366,426,383),(428,400,429,416,430,430)),LIGHT,1.8)
    stroke(im,curve((413,367),(420,362,428,363,435,369)),"#285b69",1.5)
    stroke(im,curve((416,378),(422,375,428,376,431,380)),"#548c91",1.2)
    shape(im,[(416,437),(452,437),(453,454),(447,466),(421,467),(415,453)],"#1b4357",INK,2)
    stroke(im,[(420,442),(448,442)],LIGHT,1.4)
    return im


def strip_spec():
    # Explicit centerline stations and artist-chosen cross-section width.
    # The source is an S-like gentle arm bend, not a rectangular lattice.
    stations=[(383,257,29,{'torso':.70,'right-upper':.30}),
        (390,282,26,{'torso':.45,'right-upper':.55}),
        (402,305,25,{'torso':.05,'right-upper':.95}),
        (414,333,26,{'right-upper':.82,'right-lower':.18}),
        (425,352,26,{'right-upper':.66,'right-lower':.34}),
        (429,365,26,{'right-upper':.50,'right-lower':.50}),
        (431,379,26,{'right-upper':.34,'right-lower':.66}),
        (433,399,25,{'right-upper':.14,'right-lower':.86}),
        (434,423,25,{'right-lower':1}),
        (435,450,26,{'right-lower':1}),
        (435,477,26,{'right-lower':1})]
    sections=[]
    for i,(x,y,width,w) in enumerate(stations):
        prev=stations[max(0,i-1)];nxt=stations[min(len(stations)-1,i+1)]
        dx,dy=nxt[0]-prev[0],nxt[1]-prev[1];length=math.hypot(dx,dy)
        nx,ny=-dy/length,dx/length
        sections.append({'left':[x+nx*width,y+ny*width],'right':[x-nx*width,y-ny*width],'weights':w})
    anchors=[{'id':'shoulder','section':1,'column':2,'control':'right-upper','point':[390,282]},
             {'id':'elbow','section':5,'column':2,'control':'right-lower','point':[429,365]},
             {'id':'wrist','section':9,'column':2,'control':'right-hand','point':[435,450]}]
    # Actual acting range plus wider safety samples. Relative bone rotation
    # pairs, not a claim about arbitrary poses or all possible rotations.
    test_poses=[{'right-upper':a,'right-lower':b} for a in (-65,-50,-25,0,15) for b in (-70,-40,0,40,80)]
    return {'version':1,'layer':'sleeve-art','columns':5,'sections':sections,'anchors':anchors,'test_poses':test_poses}


def make(out):
    out=Path(out);make_rigid(out)
    original=out/'explorer-scene.json';rigid=out/'rigid-source.json';original.rename(rigid)
    doc=json.loads(rigid.read_text())
    sleeve_art=sleeve();save(sleeve_art,out/'sleeve-art.png')
    # Preserve all face/hand/control layers and their original depth. Sleeve
    # replaces only the upper/lower sprite pair, at the upper sprite's depth.
    rows=[]
    for row in doc['layers']:
        if row['id']=='upper-arm-art':rows.append({'id':'sleeve-art','asset':'sleeve-art.png','z':row['z']})
        elif row['id']!='lower-arm-art':rows.append(row)
    doc['layers']=rows
    neutral=out/'sleeve-neutral.json';neutral.write_text(json.dumps(doc,indent=2)+'\n')
    spec=out/'mesh-strip.json';spec.write_text(json.dumps(strip_spec(),indent=2)+'\n')
    report=author(neutral,spec,original);(out/'mesh-report.json').write_text(json.dumps(report,indent=2)+'\n')
    return original


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('folder')
    print(make(parser.parse_args().folder))
