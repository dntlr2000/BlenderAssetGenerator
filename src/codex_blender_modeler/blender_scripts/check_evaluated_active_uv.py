"""Opt-in, stdout-only audit of exact active evaluated UV layers in a saved blend."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


def audit_targets(objects, targets, measure):
    """Measure only explicit mesh targets and fail closed against the selected scope."""
    if not targets or len({item[0] for item in targets}) != len(targets):
        raise ValueError("one or more distinct object targets are required")
    report = []
    for object_id, expected_layer in targets:
        if not object_id.strip() or not expected_layer.strip():
            raise ValueError("target object and exact active layer must be nonempty")
        matches = [
            obj for obj in objects
            if obj.type == "MESH" and obj.get("cbm_id", obj.name) == object_id
        ]
        row = {"object_id": object_id, "expected_active_layer": expected_layer, "errors": []}
        errors = row["errors"]
        if len(matches) != 1:
            errors.append("mesh_target_missing_or_ambiguous")
        else:
            record = measure(matches[0])
            active = record.get("active_uv")
            layers = [
                layer for layer in record.get("evaluated_uv_layer_metrics", ())
                if layer.get("name") == expected_layer
            ]
            nonfinite = layers[0].get("non_finite_coordinate_count") if len(layers) == 1 else None
            count = record.get("degenerate_uv_triangles")
            triangle_count = record.get("triangle_count")
            row.update(
                active_uv=active,
                triangle_count=triangle_count,
                degenerate_uv_triangles=count,
                non_finite_coordinate_count=nonfinite,
                outside_unit_uv_loops=record.get("outside_unit_uv_loops"),
            )
            if active != expected_layer:
                errors.append("expected_layer_not_active")
            if nonfinite != 0:
                errors.append("missing_or_nonfinite_evaluated_uv_measurement")
            if type(triangle_count) is not int or triangle_count <= 0:
                errors.append("no_evaluated_triangles")
            if type(count) is not int or count != 0:
                errors.append("evaluated_uv_degeneracy_not_zero")
        report.append(row)
    return {
        "check": "evaluated_active_uv_v1",
        "scope": "explicit_targets_active_layer_only",
        "threshold_uv_area_inclusive": 1e-12,
        "ok": not any(row["errors"] for row in report),
        "targets": report,
    }


def main():
    """Bind to the expected blend bytes and print independent, non-approval evidence."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-blend-sha256", required=True)
    parser.add_argument(
        "--target", nargs=2, action="append", metavar=("OBJECT_ID", "ACTIVE_LAYER"), required=True
    )
    split = sys.argv.index("--") if "--" in sys.argv else len(sys.argv)
    args = parser.parse_args(sys.argv[split + 1 :])
    if not re.fullmatch(r"[0-9a-f]{64}", args.expected_blend_sha256):
        parser.error("expected blend SHA256 must be 64 lowercase hexadecimal digits")
    if "--disable-autoexec" not in sys.argv[:split]:
        parser.error("invoke Blender with --disable-autoexec before the blend")
    import bpy

    sys.dont_write_bytecode = True
    script_dir = str(Path(__file__).resolve().parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    from inspect_materials import object_uv_record

    if not bpy.app.background or bpy.app.version != (5, 0, 1) or not bpy.data.filepath:
        parser.error("requires a saved blend opened in Blender 5.0.1 background mode")
    blend = Path(bpy.data.filepath).resolve(strict=True)
    with blend.open("rb") as source:
        before = hashlib.file_digest(source, "sha256").hexdigest()
    if before != args.expected_blend_sha256:
        parser.error("loaded blend SHA256 does not match expected input")
    report = audit_targets(tuple(bpy.context.scene.objects), args.target, object_uv_record)
    with blend.open("rb") as source:
        after = hashlib.file_digest(source, "sha256").hexdigest()
    if after != before:
        raise RuntimeError("loaded blend changed during audit")
    report.update(blend_sha256=before, blender_version=bpy.app.version_string)
    print("CBM_EVALUATED_ACTIVE_UV " + json.dumps(report, sort_keys=True))
    if not report["ok"]:
        raise RuntimeError("evaluated active UV audit failed")


if __name__ == "__main__":
    main()
