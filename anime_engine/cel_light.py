"""Artist-directed registered lighting masks; pigment changes, coverage does not."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
from pathlib import Path
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from PIL import Image, ImageChops
from .core import fail, integer, MAX_FILE
from .registered_ora import _read, _json, _png_bytes
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest

MAX_CANVAS = 4_194_304
MAX_MASKS = 12
MAX_MASK_PIXELS = 48_000_000
MAX_SPEC = 256*1024
MAX_SOURCE = 96*1024*1024
ORA_LIMIT = 64*1024*1024
ID = re.compile(r'[a-z][a-z0-9_-]{0,47}\Z')
SHA = re.compile(r'[0-9a-f]{64}\Z')


def _keys(obj, required, optional=()):
    if not isinstance(obj, dict) or not set(required) <= obj.keys() or obj.keys() - set(required) - set(optional):
        fail('missing or unsupported cel-light fields')


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _expect(obj, field, actual):
    if field in obj and (not isinstance(obj[field], str) or not SHA.fullmatch(obj[field]) or obj[field] != actual):
        fail(f'{field}: source fingerprint differs from approved input')


def _load(root, name, size=None, channel=None):
    if not isinstance(name, str) or not name.lower().endswith('.png'):
        fail('cel-light inputs require local relative PNG paths')
    raw = _read(root,name,MAX_FILE)
    with Image.open(io.BytesIO(raw)) as src:
        if src.format != 'PNG' or getattr(src,'n_frames',1) != 1 or min(src.size)<16 or max(src.size)>3840 or src.width*src.height>MAX_CANVAS:
            fail('invalid single-frame cel-light PNG or canvas exceeds budget')
        if size is not None and src.size != size:
            fail('all cel-light assets must have identical registered canvas')
        if channel == 'gray':
            if src.mode != 'L':
                fail('gray mask channel requires an 8-bit grayscale L PNG')
            image = src.copy()
        elif channel == 'alpha':
            if 'A' not in src.getbands() and 'transparency' not in src.info:
                fail('alpha mask requires an explicit alpha channel')
            image = src.convert('RGBA').getchannel('A')
        elif channel is None:
            image = src.convert('RGBA')
        else:
            fail('mask channel must be gray or alpha')
    return raw, image


def _layer_mask(mask):
    im=Image.new('RGBA',mask.size,(255,255,255,255))
    im.putalpha(mask)
    return im


def _editable_ora(path,size,layers):
    """Visible resolved pigment and ink; hidden explicit artist inputs."""
    root=ET.Element('image',{'w':str(size[0]),'h':str(size[1]),'name':'Animei cel light (re-bake on mask edit)'})
    stack=ET.SubElement(root,'stack')
    merged=Image.new('RGBA',size)
    for _,im,visible in layers:
        if visible:
            merged.alpha_composite(im)
    total=0
    def put(archive,name,data,compress=True):
        nonlocal total
        total+=len(data)
        if total>ORA_LIMIT:
            fail('cel-light ORA unpacked byte budget exceeded')
        zinfo=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
        zinfo.compress_type=zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED
        archive.writestr(zinfo,data)
    with zipfile.ZipFile(path,'x',allowZip64=False) as z:
        put(z,'mimetype',b'image/openraster',False)
        for i,(name,im,visible) in reversed(list(enumerate(layers))):
            src=f'data/layer-{i:03d}.png'
            ET.SubElement(stack,'layer',{'name':name,'src':src,'x':'0','y':'0','opacity':'1',
                                        'visibility':'visible' if visible else 'hidden','composite-op':'svg:src-over'})
            put(z,src,_png_bytes(im))
        put(z,'stack.xml',ET.tostring(root,encoding='utf-8'))
        put(z,'mergedimage.png',_png_bytes(merged))
        thumb=merged.copy();thumb.thumbnail((256,256),Image.Resampling.LANCZOS)
        put(z,'Thumbnails/thumbnail.png',_png_bytes(thumb))
    if path.stat().st_size>ORA_LIMIT:
        fail('cel-light ORA compressed byte budget exceeded')
    return merged


def shade(spec_path, target):
    """Bake independent artist light masks and keep original alpha exactly."""
    p=Path(spec_path).absolute()
    if p.is_symlink() or p.suffix.lower()!='.json':
        fail('select a direct cel-light JSON file')
    root=p.parent.resolve(strict=True)
    target=_target(target,folder=True)
    raw=_read(root,p.name,MAX_SPEC)
    spec=_json(raw)
    _keys(spec,('version','base','lights'),('ink','expect_base_sha256','expect_ink_sha256'))
    if type(spec['version']) is not int or spec['version']!=1:
        fail('unsupported cel-light version')
    base_bytes,base=_load(root,spec['base'])
    _expect(spec,'expect_base_sha256',_sha(base_bytes))
    size=base.size
    alpha=base.getchannel('A')
    if not alpha.getbbox():
        fail('base artwork has no visible coverage')
    ink_bytes=None;ink=None
    sources={spec['base']:base_bytes}
    if 'ink' in spec:
        ink_bytes,ink=_load(root,spec['ink'],size)
        _expect(spec,'expect_ink_sha256',_sha(ink_bytes))
        if spec['ink'] in sources and sources[spec['ink']]!=ink_bytes:
            fail('source input changed between reads')
        sources[spec['ink']]=ink_bytes
    elif 'expect_ink_sha256' in spec:
        fail('expected ink fingerprint requires a source ink image')
    rows=spec['lights']
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_MASKS or size[0]*size[1]*len(rows)>MAX_MASK_PIXELS:
        fail('cel-light mask count or pixel budget exceeded')
    # This is straight-RGB pigment editing, *not* another source-over layer.
    # Partial base alpha remains unmodified; completely invisible pixels,
    # including hidden original RGB, are preserved by zeroing their weight.
    visible=alpha.point([0]+[255]*255)
    current=base.convert('RGB')
    records=[];masks=[];weights=[];seen=set()
    for row in rows:
        _keys(row,('id','mask','channel','mode','color','strength'),('expect_mask_sha256','expect_coverage_sha256'))
        ident=row['id']
        if not isinstance(ident,str) or not ID.fullmatch(ident) or ident in seen:
            fail('invalid or duplicate cel-light ID')
        seen.add(ident)
        if row['mode'] not in ('tint','multiply','screen'):
            fail('cel-light mode must be tint, multiply or screen')
        rgb=row['color']
        if not isinstance(rgb,list) or len(rgb)!=3:
            fail('light color requires RGB [r,g,b]')
        rgb=[integer(x,'color channel',0,255) for x in rgb]
        strength=integer(row['strength'],'light strength',0,255)
        if row['channel'] not in ('gray','alpha'):
            fail('mask channel must be gray or alpha')
        data,mask=_load(root,row['mask'],size,row['channel'])
        if row['mask'] in sources and sources[row['mask']]!=data:
            fail('source input changed between reads')
        sources[row['mask']]=data
        if sum(map(len,sources.values()))>MAX_SOURCE:
            fail('cel-light aggregate source byte budget exceeded')
        _expect(row,'expect_mask_sha256',_sha(data))
        _expect(row,'expect_coverage_sha256',_sha(mask.tobytes()))
        weight=ImageChops.multiply(mask.point([(a*strength+127)//255 for a in range(256)]),visible)
        color=Image.new('RGB',size,tuple(rgb))
        if row['mode']=='multiply':
            candidate=ImageChops.multiply(current,color)
        elif row['mode']=='screen':
            candidate=ImageChops.screen(current,color)
        else:
            candidate=color
        current=Image.composite(candidate,current,weight)
        raw_hist=mask.histogram();weight_hist=weight.histogram()
        records.append({'id':ident,'mode':row['mode'],'color':rgb,'strength':strength,
                        'mask_source_sha256':_sha(data),'coverage_sha256':_sha(mask.tobytes()),
                        'coverage_pixels':sum(raw_hist[1:]),'coverage_bbox':list(mask.getbbox()) if mask.getbbox() else None,
                        'weight_sha256':_sha(weight.tobytes()),'effective_pixels':sum(weight_hist[1:]),
                        'effective_bbox':list(weight.getbbox()) if weight.getbbox() else None,
                        'outside_base_pixels':sum(ImageChops.multiply(mask,ImageChops.invert(visible)).histogram()[1:])})
        masks.append(mask);weights.append(weight)

    lit=current.convert('RGBA')
    lit.putalpha(alpha)
    baseline=Image.new('RGBA',size);baseline.alpha_composite(base)
    if ink is not None:
        baseline.alpha_composite(ink)
    baseline_alpha=baseline.getchannel('A').tobytes()
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.cel-light-') as td:
        stage=Path(td)/'shade';stage.mkdir()
        (stage/'source-base.png').write_bytes(base_bytes)
        if ink_bytes is not None:
            (stage/'source-ink.png').write_bytes(ink_bytes)
        (stage/'recipe.json').write_bytes(_canonical(spec))
        baseline.save(stage/'baseline.png')
        lit.save(stage/'lit-pigment.png')
        layers=[('Source base (hidden)',base,False)]
        for row,record,mask,weight in zip(rows,records,masks,weights):
            ident=record['id']
            (stage/f'source-mask-{ident}.png').write_bytes(sources[row['mask']])
            mask.save(stage/f'mask-{ident}.png');weight.save(stage/f'weight-{ident}.png')
            layers.append((f'Edit mask: {ident} (hidden)',_layer_mask(mask),False))
        layers.append(('Resolved pigment (visible)',lit,True))
        if ink is not None:
            layers.append(('Original ink (visible)',ink,True))
        result_im=_editable_ora(stage/'artwork.ora',size,layers)
        if result_im.getchannel('A').tobytes()!=baseline_alpha:
            fail('internal alpha-preservation check failed')
        result_im.save(stage/'merged.png')
        diff=ImageChops.difference(result_im.convert('RGB'),baseline.convert('RGB'))
        changed=ImageChops.lighter(ImageChops.lighter(diff.getchannel('R'),diff.getchannel('G')),diff.getchannel('B'))
        result={'format':'animei-cel-light-1','canvas':list(size),'source_base_sha256':_sha(base_bytes),
                'source_ink_sha256':_sha(ink_bytes) if ink_bytes is not None else None,
                'base_alpha_sha256':_sha(alpha.tobytes()),'lit_alpha_sha256':_sha(lit.getchannel('A').tobytes()),
                'baseline_alpha_sha256':_sha(baseline_alpha),'merged_alpha_sha256':_sha(result_im.getchannel('A').tobytes()),
                'changed_pixels':sum(changed.histogram()[1:]),'lights':records,
                'editable_ora_semantics':'hidden source base and masks; visible baked pigment and original ink; re-bake after edit'}
        result['files_sha256']={f.name:_sha(f.read_bytes()) for f in sorted(stage.iterdir()) if f.is_file()}
        result['record_sha256']=_digest(result)
        (stage/'lighting-report.json').write_bytes(_canonical(result))
        if _read(root,p.name,MAX_SPEC)!=raw or any(_read(root,name,MAX_FILE)!=data for name,data in sources.items()):
            fail('source input changed during cel-light operation')
        _rename_noreplace(stage,target)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    try:
        print(json.dumps(shade(args.spec,args.output),indent=2))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    main()
