"""PREPARED ONLY. Run once only under explicit read-only diagnostic authorization.
Blender opens the exact input blend; no save, edits or render. JSON uses create-once.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy

p = argparse.ArgumentParser()
p.add_argument("--expected-blend-sha", required=True)
p.add_argument("--output", required=True)
p.add_argument("--targets-json", required=True)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
blend = Path(bpy.data.filepath).resolve()
out = Path(a.output).resolve()
targets = json.loads(a.targets_json)
if (
    not isinstance(targets, list)
    or not targets
    or len(set(targets)) != len(targets)
    or out.name != "report.json"
    or out.parent.parent.name != "uv_diagnostics"
    or out.exists()
):
    raise RuntimeError("Invalid bounded diagnostic output or targets")


def hashfile():
    """Rehash input bytes before and after the read-only native pass."""
    return hashlib.sha256(blend.read_bytes()).hexdigest()


if hashfile() != a.expected_blend_sha:
    raise RuntimeError("Input blend hash changed")
report = {
    "status": "read_only_evaluated_uv_diagnostic",
    "blend_path": str(blend),
    "blend_sha256": a.expected_blend_sha,
    "blender_version": bpy.app.version_string,
    "saved_blend": False,
    "rendered": False,
    "threshold_uv_area": 1e-12,
    "objects": {},
}
dg = bpy.context.evaluated_depsgraph_get()
for obj in bpy.context.scene.objects:
    oid = obj.get("cbm_id")
    if oid not in targets:
        continue
    if oid in report["objects"]:
        raise RuntimeError("Duplicate semantic target")
    ev = obj.evaluated_get(dg)
    mesh = ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        uv = mesh.uv_layers.active
        if uv is None:
            raise RuntimeError("Missing evaluated UV layer")
        bad = []
        allarea = 0
        for t in mesh.loop_triangles:
            xyz = [ev.matrix_world @ mesh.vertices[v].co for v in t.vertices]
            worldarea = (xyz[1] - xyz[0]).cross(xyz[2] - xyz[0]).length / 2
            allarea += worldarea
            u = [uv.data[i].uv.copy() for i in t.loops]
            x = u[1] - u[0]
            y = u[2] - u[0]
            area = abs(x.x * y.y - x.y * y.x) / 2
            if area <= 1e-12:
                poly = mesh.polygons[t.polygon_index]
                bad.append(
                    {
                        "triangle_index": t.index,
                        "evaluated_polygon_index": t.polygon_index,
                        "source_polygon_identity": "not_available_from_existing_payload",
                        "vertex_indices": list(t.vertices),
                        "loop_indices": list(t.loops),
                        "world_xyz": [list(v) for v in xyz],
                        "uv": [list(v) for v in u],
                        "world_area_m2": worldarea,
                        "uv_area": area,
                        "material_index": poly.material_index,
                        "polygon_world_center": list(ev.matrix_world @ poly.center),
                        "polygon_normal_local": list(poly.normal),
                        "polygon_loop_uv": [list(uv.data[i].uv) for i in poly.loop_indices],
                    }
                )
        report["objects"][oid] = {
            "modifiers": [
                {
                    "name": m.name,
                    "type": m.type,
                    "width": getattr(m, "width", None),
                    "segments": getattr(m, "segments", None),
                }
                for m in obj.modifiers
            ],
            "source_faces": len(obj.data.polygons),
            "source_vertices": len(obj.data.vertices),
            "evaluated_faces": len(mesh.polygons),
            "evaluated_triangles": len(mesh.loop_triangles),
            "degenerate_uv_triangles": len(bad),
            "total_world_area_m2": allarea,
            "degenerate_uv_world_area_m2": sum(t["world_area_m2"] for t in bad),
            "triangles": bad,
        }
    finally:
        ev.to_mesh_clear()
if set(report["objects"]) != set(targets):
    raise RuntimeError("Missing diagnostic target")
if hashfile() != a.expected_blend_sha:
    raise RuntimeError("Input blend hash changed")
report["input_sha_unchanged"] = True
with out.open("x", encoding="utf8") as f:
    json.dump(report, f, indent=2)
print(
    json.dumps(
        {
            "read_only": True,
            "output": str(out),
            "counts": {k: v["degenerate_uv_triangles"] for k, v in report["objects"].items()},
        }
    )
)
