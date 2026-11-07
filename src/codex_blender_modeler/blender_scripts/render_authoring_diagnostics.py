"""Render four fixed neutral views without saving or mutating the authoring blend."""

import argparse
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import configure_render  # noqa: E402


def main() -> None:
    """Render exactly four named views using evaluated mesh bounds and a temporary material."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    args = parser.parse_args(argv)
    output = Path(args.output_dir).resolve()
    if output.exists():
        raise FileExistsError("diagnostics output must be new")
    meshes = [
        obj for obj in bpy.context.scene.objects if obj.type == "MESH" and not obj.hide_render
    ]
    if not meshes:
        raise ValueError("no visible mesh for authoring diagnostics")
    points = [obj.matrix_world @ Vector(corner) for obj in meshes for corner in obj.bound_box]
    lower = Vector(tuple(min(point[i] for point in points) for i in range(3)))
    upper = Vector(tuple(max(point[i] for point in points) for i in range(3)))
    center = (lower + upper) * 0.5
    extent = max(upper - lower)
    if extent <= 0:
        raise ValueError("degenerate asset bounds")
    scene = bpy.context.scene
    configure_render("eevee", "auto")
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    neutral = bpy.data.materials.new("AuthoringDiagnosticNeutral")
    neutral.use_nodes = True
    shader = neutral.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (0.45, 0.45, 0.45, 1)
    shader.inputs["Roughness"].default_value = 0.85
    scene.view_layers[0].material_override = neutral
    camera_data = bpy.data.cameras.new("AuthoringDiagnosticCamera")
    camera = bpy.data.objects.new("AuthoringDiagnosticCamera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = extent * 1.4
    camera_data.clip_end = max(100, extent * 20)
    output.mkdir(parents=True, exist_ok=False)
    views = {
        "rear": (0, 1, 0.25),
        "top": (0, 0, 1),
        "end_left": (-1, 0, 0.1),
        "end_right": (1, 0, 0.1),
    }
    records = []
    for name, direction in views.items():
        camera.location = center + Vector(direction).normalized() * extent * 3
        camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(output / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        records.append(
            {
                "view": name,
                "location": list(camera.location),
                "rotation": list(camera.rotation_euler),
                "ortho_scale": camera_data.ortho_scale,
            }
        )
    (output / "views.json").write_text(
        json.dumps({"views": records, "blender_version": bpy.app.version_string}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
