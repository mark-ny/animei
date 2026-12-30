"""Articulated bilateral native explorer, mirrored registration with explicit left controls."""
from pathlib import Path
import argparse,copy,json
from PIL import Image
from anime_engine.core import Scene
from examples.native_explorer_demo import make as native_make

def bilateral(folder):
    folder=Path(folder)
    scene_path=folder/'explorer-scene.json'
    d=json.loads(scene_path.read_text())
    w=d['canvas']['width']
    ids={r['id']:r for r in d['layers']}
    out=folder/'bilateral-scene.json'
    if out.exists() or any((folder/n).exists() for n in ('left-sleeve.png','left-grip.png','left-grip-tight.png')):
        raise ValueError('choose an untouched native explorer folder')
    for src,dst in [('sleeve-art.png','left-sleeve.png'),('hand-grip.png','left-grip.png'),('hand-grip-tight.png','left-grip-tight.png')]:
        with Image.open(folder/src) as im:im.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(folder/dst)
    controls=[]
    for ident in ('right-upper','right-lower','right-hand'):
        r=copy.deepcopy(ids[ident]);r['id']=ident.replace('right','left')
        r['parent']=r['parent'].replace('right','left');r['pivot'][0]=w-r['pivot'][0];r['transform']['x']=w-r['transform']['x']
        controls.append(r)
    sleeve=copy.deepcopy(ids['sleeve-art']);sleeve.update(id='left-sleeve-art',asset='left-sleeve.png',z=3.5)
    mesh=sleeve['mesh'];mesh['vertices']=[[w-x,y] for x,y in mesh['vertices']]
    mesh['triangles']=[[a,c,b] for a,b,c in mesh['triangles']]
    mesh['weights']=[{k.replace('right','left'):v for k,v in row.items()} for row in mesh['weights']]
    hand=copy.deepcopy(ids['hand-art']);hand.update(id='left-hand-art',asset='left-grip.png',parent='left-hand',z=10.5)
    d['layers']=[r for r in d['layers'] if r['id']!='left-arm-art']+controls+[sleeve,hand]
    out.write_text(json.dumps(d,indent=2)+'\n');Scene(out)
    return out

def make(folder):
    native_make(folder);return bilateral(folder)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder');p.add_argument('--existing-native',action='store_true')
    args=p.parse_args();print(bilateral(args.folder) if args.existing_native else make(args.folder))
