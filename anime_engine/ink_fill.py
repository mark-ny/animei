"""Explicit seeded local ink-and-paint regions, preserving the source line drawing."""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from PIL import Image, ImageChops, ImageFilter
from .core import fail, integer, MAX_FILE
from .registered_ora import _read, _json, _png_bytes
from .project_bundle import _target, _rename_noreplace
from .project_history import _canonical, _digest

MAX_CANVAS = 4_194_304
MAX_REGION_PIXELS = 48_000_000
MAX_REGIONS = 32
MAX_SPEC = 256 * 1024
ID = re.compile(r'[a-z][a-z0-9_-]{0,47}\Z')
SHA = re.compile(r'[0-9a-f]{64}\Z')


def _keys(obj, required, optional=()):
    if not isinstance(obj, dict) or not set(required) <= obj.keys() or obj.keys() - set(required) - set(optional):
        fail('missing or unsupported ink-fill fields')


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _name(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        fail('invalid ink-fill ID')
    return value


def _png_local(root, name, size=None):
    if not isinstance(name, str) or not name.lower().endswith('.png'):
        fail('ink and matte must be relative PNG paths')
    data = _read(root, name, MAX_FILE)
    with Image.open(io.BytesIO(data)) as source:
        if source.format != 'PNG' or getattr(source, 'n_frames', 1) != 1 or min(source.size) < 16 or max(source.size) > 3840 or source.width * source.height > MAX_CANVAS:
            fail('invalid single-frame ink-fill PNG or canvas exceeds pixel budget')
        if size is not None and source.size != size:
            fail('matte must have the same registered canvas as ink')
        im = source.convert('RGBA')
    return data, im


def _flood(labels, w, h, seed, label, max_area):
    """4-connected bounded scanline raster fill. 0 = open, 255 = barrier.

    Each pixel is marked before enqueue, so nonselected regions and all
    previous labels remain untouched; no recursion or one-item-per-pixel queue.
    """
    sx, sy = seed
    if labels[sy*w+sx]:
        fail('seed is on ink or on a previously selected component')
    queue = deque()
    count = 0

    def span(x, y):
        nonlocal count
        row = y*w
        left = right = x
        while left and labels[row + left - 1] == 0:
            left -= 1
        while right + 1 < w and labels[row + right + 1] == 0:
            right += 1
        if not left or right == w-1 or y == 0 or y == h-1:
            fail('selected region leaks to canvas boundary; repair lines or move seed')
        length = right-left+1
        count += length
        if count > max_area:
            fail('selected region exceeds its area bound')
        labels[row+left:row+right+1] = bytes([label])*length
        queue.append((left, right, y))
        return right

    span(sx, sy)
    while queue:
        left, right, y = queue.popleft()
        for ny in (y-1, y+1):
            x = left
            row = ny*w
            while x <= right:
                if labels[row+x] == 0:
                    x = span(x, ny)+1
                else:
                    x += 1
    return count


def _binary(im, threshold):
    return im.point([255 if a >= threshold else 0 for a in range(256)])


def _ora(path, size, drawings):
    """Standard editable alpha-over ORA, stable archive timestamps."""
    root = ET.Element('image', {'w': str(size[0]), 'h': str(size[1]), 'name': 'Animei ink and fill'})
    stack = ET.SubElement(root, 'stack')
    merged = Image.new('RGBA', size)
    for _, im in drawings:
        merged.alpha_composite(im)
    total = 0
    def put(z, name, data, compressed=True):
        nonlocal total
        total += len(data)
        if total > 64*1024*1024:
            fail('editable ORA exceeds unpacked byte budget')
        member = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
        member.compress_type = zipfile.ZIP_DEFLATED if compressed else zipfile.ZIP_STORED
        z.writestr(member, data)
    with zipfile.ZipFile(path, 'x', allowZip64=False) as z:
        put(z, 'mimetype', b'image/openraster', False)
        for i, (name, im) in reversed(list(enumerate(drawings))):
            src = f'data/layer-{i:03d}.png'
            ET.SubElement(stack, 'layer', {'name': name, 'src': src, 'x': '0', 'y': '0',
                                         'opacity': '1', 'visibility': 'visible', 'composite-op': 'svg:src-over'})
            put(z, src, _png_bytes(im))
        put(z, 'stack.xml', ET.tostring(root, encoding='utf-8'))
        put(z, 'mergedimage.png', _png_bytes(merged))
        thumb = merged.copy()
        thumb.thumbnail((256, 256), Image.Resampling.LANCZOS)
        put(z, 'Thumbnails/thumbnail.png', _png_bytes(thumb))
    if path.stat().st_size > 64*1024*1024:
        fail('editable ORA exceeds byte budget')
    return merged


def fill(spec_path, target):
    """Create a fresh editable folder from an explicit seed-and-palette recipe."""
    p = Path(spec_path).absolute()
    if p.is_symlink() or p.suffix.lower() != '.json':
        fail('select a direct ink-fill JSON file')
    root = p.parent.resolve(strict=True)
    target = _target(target, folder=True)
    raw = _read(root, p.name, MAX_SPEC)
    spec = _json(raw)
    _keys(spec, ('version', 'ink', 'palette', 'regions'),
          ('matte', 'threshold', 'gap_close', 'underpaint', 'expect_ink_sha256', 'expect_matte_sha256'))
    if type(spec['version']) is not int or spec['version'] != 1:
        fail('unsupported ink-fill version')
    ink_bytes, ink = _png_local(root, spec['ink'])
    ink_sha = _sha(ink_bytes)
    if 'expect_ink_sha256' in spec and spec['expect_ink_sha256'] != ink_sha:
        fail('ink source fingerprint differs from approved recipe')
    w, h = ink.size
    matte_bytes = None
    matte = None
    if 'matte' in spec:
        matte_bytes, matte_rgba = _png_local(root, spec['matte'], ink.size)
        matte = matte_rgba.getchannel('A')
        if 'expect_matte_sha256' in spec and spec['expect_matte_sha256'] != _sha(matte_bytes):
            fail('matte source fingerprint differs from approved recipe')
    elif 'expect_matte_sha256' in spec:
        fail('expected matte fingerprint requires a matte')
    threshold = integer(spec.get('threshold', 128), 'ink threshold', 1, 255)
    gap = integer(spec.get('gap_close', 0), 'gap closure radius', 0, 2)
    under = integer(spec.get('underpaint', 1), 'underpaint radius', 0, 3)
    palette = spec['palette']
    if not isinstance(palette, dict) or not 1 <= len(palette) <= MAX_REGIONS:
        fail('palette requires 1–32 named opaque RGB colors')
    for key, rgb in palette.items():
        _name(key)
        if not isinstance(rgb, list) or len(rgb) != 3:
            fail('palette color requires opaque RGB [r,g,b]')
        for v in rgb:
            integer(v, 'palette channel', 0, 255)
    regions = spec['regions']
    if not isinstance(regions, list) or not 1 <= len(regions) <= MAX_REGIONS or w*h*len(regions) > MAX_REGION_PIXELS:
        fail('region count or pixel budget exceeded')
    barrier = _binary(ink.getchannel('A'), threshold)
    closed = barrier.filter(ImageFilter.MaxFilter(gap*2+1)).filter(ImageFilter.MinFilter(gap*2+1)) if gap else barrier.copy()
    repaired = ImageChops.subtract(closed, barrier)
    # Closing is permitted only to add barriers, never reopen original ink.
    closed = ImageChops.lighter(closed, barrier)
    labels = bytearray(closed.tobytes())
    seen = set()
    records = []
    for label, row in enumerate(regions, 1):
        _keys(row, ('id', 'seed', 'color'), ('min_area', 'max_area', 'expect_mask_sha256'))
        ident = _name(row['id'])
        if ident in seen:
            fail('duplicate region ID')
        seen.add(ident)
        color = _name(row['color'])
        if color not in palette:
            fail('unknown palette color')
        seed = row['seed']
        if not isinstance(seed, list) or len(seed) != 2:
            fail('seed requires exact pixel [x,y]')
        x = integer(seed[0], 'seed x', 0, w-1)
        y = integer(seed[1], 'seed y', 0, h-1)
        if matte is not None and matte.getpixel((x, y)) < 128:
            fail('seed outside usable silhouette matte')
        low = integer(row.get('min_area', 1), 'minimum region area', 1, w*h)
        high = integer(row.get('max_area', w*h), 'maximum region area', low, w*h)
        try:
            area = _flood(labels, w, h, (x, y), label, high)
        except ValueError as exc:
            fail(f'{ident}: {exc}')
        if area < low:
            fail(f'{ident}: selected region below its area bound')
        records.append({'id': ident, 'label': label, 'seed': [x, y], 'color': color, 'area': area})
    labels_im = Image.frombytes('L', (w, h), bytes(labels))
    consumed = Image.new('L', (w, h))
    masks = []
    for record, row in zip(records, regions):
        label = record['label']
        mask = labels_im.point([255 if i == label else 0 for i in range(256)])
        record['bbox'] = list(mask.getbbox())
        if under:
            # Underpaint only into *original* ink barrier, never into a
            # neighboring transparent component or virtual gap closure.
            left, top, right, bottom = record['bbox']
            box = (max(0,left-under), max(0,top-under), min(w,right+under), min(h,bottom+under))
            patch = mask.crop(box)
            used = consumed.crop(box)
            extra = ImageChops.multiply(patch.filter(ImageFilter.MaxFilter(under*2+1)), barrier.crop(box))
            extra = ImageChops.subtract(extra, used)
            mask.paste(ImageChops.lighter(patch, extra), box)
            consumed.paste(ImageChops.lighter(used, extra), box)
        if matte is not None:
            mask = ImageChops.multiply(mask, matte)
        if not mask.getbbox():
            fail('selected region has no visible fill')
        digest = _sha(mask.tobytes())
        expected = row.get('expect_mask_sha256')
        if 'expect_mask_sha256' in row and (not isinstance(expected, str) or not SHA.fullmatch(expected) or expected != digest):
            fail('region coverage differs from approved mask fingerprint')
        record['mask_sha256'] = digest
        record['mask_bbox'] = list(mask.getbbox())
        record['coverage_pixels'] = sum(mask.histogram()[1:])
        masks.append(mask)

    with tempfile.TemporaryDirectory(dir=target.parent, prefix='.ink-fill-') as td:
        stage = Path(td)/'fill'
        stage.mkdir()
        (stage/'source-ink.png').write_bytes(ink_bytes)
        if matte_bytes is not None:
            (stage/'source-matte.png').write_bytes(matte_bytes)
        (stage/'recipe.json').write_bytes(_canonical(spec))
        repaired.save(stage/'virtual-gap-repairs.png')
        drawings = []
        for record, mask in zip(records, masks):
            name = record['id']
            mask.save(stage/f'mask-{name}.png')
            layer = Image.new('RGBA', (w, h), tuple(palette[record['color']])+(255,))
            layer.putalpha(mask)
            layer.save(stage/f'fill-{name}.png')
            drawings.append((f'Fill: {name}', layer))
        drawings.append(('Original ink', ink))
        merged = _ora(stage/'artwork.ora', ink.size, drawings)
        merged.save(stage/'merged.png')
        result = {'format': 'animei-ink-fill-1', 'canvas': [w, h], 'source_ink_sha256': ink_sha,
                  'source_matte_sha256': _sha(matte_bytes) if matte_bytes is not None else None,
                  'palette': palette, 'threshold': threshold, 'gap_close': gap, 'underpaint': under,
                  'virtual_repair_pixels': repaired.histogram()[255], 'regions': records}
        result['files_sha256'] = {f.name: _sha(f.read_bytes()) for f in sorted(stage.iterdir()) if f.is_file()}
        result['record_sha256'] = _digest(result)
        (stage/'fill-report.json').write_bytes(_canonical(result))
        if _read(root, p.name, MAX_SPEC) != raw or _read(root, spec['ink']) != ink_bytes or (
             matte_bytes is not None and _read(root, spec['matte']) != matte_bytes):
            fail('source input changed during ink-fill operation')
        _rename_noreplace(stage, target)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(fill(args.spec, args.output), indent=2))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
