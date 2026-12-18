"""Native Blender camera-roll contract probe; no production assets or authority."""

import json
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src/codex_blender_modeler/blender_scripts")]
from common import setup_camera  # noqa: E402
from render_qa_passes import _validate_actual_camera  # noqa: E402

BASE = dict(
    projection="ORTHO",
    location=[3.4, -6.0, 3.1],
    target=[0.0, 0.0, 0.67],
    focal_length_mm=70.0,
    ortho_scale=2.5,
    resolution=[64, 64],
)
checks = []
for roll in [0.0, -30.0, 45.0, 180.0]:
    spec = dict(BASE, roll_deg=roll)
    camera = setup_camera(spec)
    bpy.context.view_layer.update()
    _validate_actual_camera(bpy.context.scene, camera, spec)
    checks.append(dict(roll=roll, validated=True))
    camera.rotation_euler.rotate_axis("Z", 0.1)
    bpy.context.view_layer.update()
    try:
        _validate_actual_camera(bpy.context.scene, camera, spec)
    except RuntimeError:
        checks[-1]["tamper_rejected"] = True
    else:
        raise AssertionError("Actual roll tamper was accepted")
print(
    "CAMERA_ROLL_PROBE=" + json.dumps(dict(blender_version=bpy.app.version_string, checks=checks))
)
