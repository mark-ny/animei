"""Read-only decoded-art inventory and render resource preflight.

This is a planning ledger, not an RSS prediction or a replacement for
the renderer's complete decode, frame review or dependency verification.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .core import Scene, integer
from .timeline import Project


def _scene_inventory(scene, root):
    by_image = {id(image): path for path, image in scene.assets.items()}
    uses = {path: set() for path in scene.assets}
    for layer in scene.layers:
        images = ([layer["asset"]] if "asset" in layer else
                  layer["mouths"].values() if "mouths" in layer else
                  [im for _, im in layer.get("cels", [])])
        for image in images:
            uses[by_image[id(image)]].add(layer["id"])
    assets = []
    for path, image in scene.assets.items():
        bounds = scene.bboxes[id(image)]
        pixels = image.width * image.height
        bound_pixels = ((bounds[2]-bounds[0]) * (bounds[3]-bounds[1])
                        if bounds else 0)
        assets.append({
            "path": path.relative_to(root).as_posix(),
            "size": list(image.size),
            "alpha_bounds": list(bounds) if bounds else None,
            "decoded_rgba_bytes": pixels * 4,
            "outside_alpha_bounds_bytes": (pixels - bound_pixels) * 4,
            "file_bytes": path.stat().st_size,
            "layers": sorted(uses[path]),
        })
    assets.sort(key=lambda row: (-row["outside_alpha_bounds_bytes"], row["path"]))
    return {
        "scene": scene.path.relative_to(root).as_posix(),
        "size": list(scene.size),
        "fps": scene.fps,
        "frames": scene.frames,
        "layers": len(scene.layers),
        "mesh_layers": sum("mesh" in layer for layer in scene.layers),
        "unique_assets": len(assets),
        "decoded_rgba_bytes": sum(a["decoded_rgba_bytes"] for a in assets),
        "outside_alpha_bounds_bytes": sum(a["outside_alpha_bounds_bytes"] for a in assets),
        "compressed_asset_bytes": sum(a["file_bytes"] for a in assets),
        "assets": assets,
    }


class _InventoryProject(Project):
    """Collect lightweight inventory during the normal validated scene loads."""
    def __init__(self, source):
        self.inventories = {}
        super().__init__(source)

    def _load_checked(self, path):
        scene = super()._load_checked(path)
        self.inventories[path] = _scene_inventory(scene, self.root)
        return scene


def _pool(paths, inventories, surfaces, canvas_bytes, cache_bytes, **location):
    unique = tuple(dict.fromkeys(paths))
    source_bytes = sum(inventories[p]["decoded_rgba_bytes"] for p in unique)
    output_bytes = surfaces * canvas_bytes
    return {
        **location,
        "scenes": [inventories[p]["scene"] for p in unique],
        "simultaneous_source_rgba_bytes": source_bytes,
        "full_rgba_surfaces": surfaces,
        "full_rgba_surface_bytes": output_bytes,
        "configured_cache_bytes": cache_bytes,
        "tracked_bytes": source_bytes + output_bytes + cache_bytes,
    }


def inspect_resources(source, *, scope="scene", cache_mib=0, max_tracked_mib=None):
    """Inventory source pixels and worst simultaneous source/surface/cache pool.

    The full configured cache allocation is a reservation, not measured use.
    Excludes private premultiplied mesh sampling textures, decoder scratch,
    transient patches, matte/blend scratch, conversion, Python metadata,
    allocator overhead and the external encoder. A successful
    policy comparison is NOT a guarantee of fitting into process RAM.
    """
    cache_mib = integer(cache_mib, "cache MiB", 0, 128)
    if max_tracked_mib is not None:
        max_tracked_mib = integer(max_tracked_mib, "max tracked MiB", 1, 4096)
    cache_bytes = cache_mib * 1024**2
    source = Path(source).resolve()
    if scope == "scene":
        scene = Scene(source)
        width, height = scene.size
        inventories = {scene.path: _scene_inventory(scene, scene.root)}
        pools = [_pool((scene.path,), inventories, 1, width*height*4, cache_bytes,
                       start=0, end=scene.frames, kind="scene")]
        frames, fps, audio = scene.frames, scene.fps, bool(scene.audio)
    elif scope == "project":
        project = _InventoryProject(source)
        width, height = project.size
        inventories = project.inventories
        pools = []
        for n, shot in enumerate(project.shots):
            following = project.shots[n+1].dissolve if n+1 < len(project.shots) else 0
            pools.append(_pool((shot.scene_path,), inventories, 1, width*height*4,
                               cache_bytes, start=shot.timeline_start + shot.dissolve,
                               end=shot.timeline_end-following, kind="shot", shot=shot.id))
            if shot.dissolve:
                previous = project.shots[n-1]
                pools.append(_pool((previous.scene_path, shot.scene_path), inventories, 3,
                                   width*height*4, cache_bytes,
                                   start=shot.timeline_start,
                                   end=shot.timeline_start + shot.dissolve,
                                   kind="dissolve", outgoing=previous.id, incoming=shot.id))
        pools.sort(key=lambda row: row["start"])
        frames, fps, audio = project.frames, project.fps, bool(project.audio)
    else:
        raise ValueError("scope must be scene or project")
    peak = max(pools, key=lambda row: row["tracked_bytes"])
    limit_bytes = max_tracked_mib * 1024**2 if max_tracked_mib is not None else None
    return {
        "valid": True, "scope": scope, "size": [width, height], "frames": frames,
        "fps": fps, "audio": audio,
        "configured_cache_mib": cache_mib,
        "tracked_bytes_limit": limit_bytes,
        "within_tracked_budget": peak["tracked_bytes"] <= limit_bytes if limit_bytes is not None else None,
        "peak": peak,
        "intervals": pools,
        "sources": list(inventories.values()),
        "limitations": [
            "Validated using the ordinary local scene/project loader; this is not an early OOM guard.",
            "Tracked bytes = retained decoded RGBA source canvases + full RGBA output/dissolve surfaces + configured cache reservation.",
            "Excluded: private mesh sampling textures, temporary decoder/raster/matte/blend/encoding buffers, Python metadata, allocator and FFmpeg memory.",
            "Outside-alpha-bounds bytes are a diagnostic only, not a safe crop or predicted savings; registered pivots, cels and mesh coordinates must be preserved.",
            "Does not render frames or judge pose, fidelity, speech or visual quality.",
        ]
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="local scene or project JSON")
    parser.add_argument("--scope", choices=("scene", "project"), default="scene")
    parser.add_argument("--cache-mib", type=int, default=0)
    parser.add_argument("--max-tracked-mib", type=int,
                        help="optional planned working-set ceiling; exceed exits 3 with JSON report")
    args = parser.parse_args(argv)
    try:
        report = inspect_resources(args.source, scope=args.scope, cache_mib=args.cache_mib,
                                   max_tracked_mib=args.max_tracked_mib)
        print(json.dumps(report, indent=2))
        return 3 if report["within_tracked_budget"] is False else 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, IndexError, AttributeError) as exc:
        print(f"animei preflight: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
