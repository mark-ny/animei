"""Optional one-frame reuse for exact evaluated held animation states.

Internal to rendering/profile; source scenes and cached artwork are immutable
for the duration of a render, as in the existing raster cache.
"""
from __future__ import annotations
import bisect
import os
import struct
import weakref
from .core import Scene, fail, integer

MAX_RETAINED_BYTES = 16 * 1024 * 1024


def _exact_state(scene, index):
    """Conservative equality: exact float bits, not approximate pose similarity.

    Every layer is included, including null controls, invisible art and matte
    sources. The exact scene identity also binds the unchanged source pixels,
    mesh topology/weights/bind matrices, matte relationships and layer order.
    """
    integer(index, 'frame', 0, scene.frames-1)
    t=index/scene.fps
    world,opacity=scene.world_matrices(t)
    camera=scene.camera.evaluate(t)
    # Explicit field order avoids relying on track dictionary insertion order.
    floats=[camera[k] for k in ('x','y','scale','rotation','opacity')]
    ids=[]
    for layer in scene.layers:
        ident=layer['id'];image=layer.get('asset')
        if 'mouths' in layer:
            image=layer['mouths'][layer['cues'].at(t-layer['offset'])]
        elif 'cels' in layer:
            image=layer['cels'][bisect.bisect_right(layer['times'],t)-1][1]
        # Bind the loaded layer and selected source identities, plus explicit
        # render relationships. Source pixel arrays and mesh topology remain
        # immutable during rendering (same contract as PatchCache).
        ids.append((id(layer),ident,layer.get('parent'),id(image),scene.bboxes.get(id(image)),
                    layer.get('blend_mode','normal'),layer.get('alpha_matte'),bool(layer.get('matte_only')),
                    id(layer.get('mesh'))))
        floats.extend(world[ident]);floats.append(opacity[ident]);floats.extend(scene.bind[ident])
        if 'mesh' in layer:
            # Mesh.deform also reads animated morph weights at the exact t;
            # evaluated bone matrices alone cannot establish equal shape.
            floats.extend(track.evaluate(t)['opacity'] for track in layer['mesh'].morph_tracks.values())
    return (tuple(ids), struct.pack('!'+str(len(floats))+'d',*floats),scene.background,scene.size,
            scene._affine_window,frozenset(scene._matte_sources))


class FrameReuse:
    """One retained full RGBA result; used only by immutable render consumers."""
    def __init__(self, owner, patch_cache=None):
        from .timeline import Project
        from .preview import PreviewRange
        self.owner=owner;self.patch_cache=patch_cache
        self.supported=type(owner) in (Scene,Project,PreviewRange)
        self.fits=owner.size[0]*owner.size[1]*4<=MAX_RETAINED_BYTES if self.supported else False
        self.last_scene=None;self.last_state=None;self.last_image=None
        self.requests=self.reused=self.rendered=self.signature_checks=self.bypassed=self.peak_retained_bytes=0

    def _source(self,index):
        """Perform the same timeline source validation/rebind before a hit.

        Distinct or same-source dissolve transitions fall back to the ordinary
        compositor; no reuse across transitions or unknown wrapper types.
        """
        from .timeline import Project
        from .preview import PreviewRange
        if not self.supported or not self.fits:
            return None
        owner=self.owner
        if type(owner) is Scene:
            return owner,index,None
        if type(owner) is PreviewRange:
            integer(index,'preview frame',0,owner.frames-1)
            index+=owner.start
            owner=owner.source_project
        if type(owner) is not Project:
            return None
        sources=owner.frame_sources(index)
        if len(sources)!=1:
            return None
        shot,local,_=sources[0]
        path=owner._checked_path(shot)
        # This is the existing source lifecycle: release stale scene/cache
        # references and verify new source dependency stamps before reuse.
        owner._prepare_sources([path],self.patch_cache)
        return owner._active_scene,local,shot.id

    def clear(self):
        self.last_scene=None;self.last_state=None;self.last_image=None

    def frame(self,index):
        self.requests+=1
        source=self._source(index)
        if source is None:
            self.bypassed+=1;self.clear();self.rendered+=1
            return self.owner.frame(index,patch_cache=self.patch_cache)
        scene,local,epoch=source
        self.signature_checks+=1
        state=(epoch,_exact_state(scene,local))
        # Weak scene identity cannot keep previous decoded asset pools alive,
        # and cannot alias a later scene whose Python object id was recycled.
        if self.last_scene is not None and self.last_scene() is scene and self.last_state==state and self.last_image is not None:
            if self.patch_cache is not None:self.patch_cache.bind(scene)
            self.reused+=1
            return self.last_image
        # Drop the previous full raster before a new render so only one
        # retained buffer is owned by this wrapper at a time.
        self.clear();self.rendered+=1
        image=self.owner.frame(index,patch_cache=self.patch_cache)
        if image.mode=='RGBA' and image.size==self.owner.size:
            self.last_scene=weakref.ref(scene);self.last_state=state;self.last_image=image
            self.peak_retained_bytes=max(self.peak_retained_bytes,image.width*image.height*4)
        return image

    def stats(self):
        return {'requests':self.requests,'reused':self.reused,'rendered':self.rendered,
                'signature_checks':self.signature_checks,'bypassed':self.bypassed,
                'peak_retained_bytes':self.peak_retained_bytes,'retained_limit_bytes':MAX_RETAINED_BYTES,
                'supported_owner':self.supported,'within_retained_limit':self.fits}


def make_frame_reuse(owner,patch_cache):
    mode=os.environ.get('ANIMEI_FRAME_REUSE','0')
    if mode not in ('0','1'):
        fail('ANIMEI_FRAME_REUSE must be 0 or 1')
    return FrameReuse(owner,patch_cache) if mode=='1' else None
