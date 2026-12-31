"""Shared explicit renderer environment options for checkpoint and profiling identity."""
from __future__ import annotations

import os
from .core import fail

# Keep the original preset options first; additional options default to off.
FLAGS = (
    'ANIMEI_AFFINE_WINDOW', 'ANIMEI_CACHE_SCAN_RESISTANT',
    'ANIMEI_MESH_TEXTURE_WINDOW', 'ANIMEI_FRAME_REUSE',
    'ANIMEI_COMPACT_RENDER_ASSETS', 'ANIMEI_VECTOR_DISSOLVE',
    'ANIMEI_MESH_RASTER_TILES', 'ANIMEI_OPAQUE_AFFINE_RGB',
)


def environment_flags():
    flags = {name: os.environ.get(name, '0') for name in FLAGS}
    for name, value in flags.items():
        if value not in ('0', '1'):
            fail(f'{name} must be 0 or 1')
    return flags
