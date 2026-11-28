"""Create a tiny GLB asset for the headless Blender integration test."""
from pathlib import Path
import subprocess
import sys
import bpy

# Debian-packaged Blender may ship its own Python without NumPy, while the
# bundled glTF exporter requires it. Install into Blender's own interpreter.
try:
    import numpy  # noqa: F401
except ImportError:
    blender_python = bpy.app.binary_path_python
    subprocess.check_call([blender_python, "-m", "ensurepip", "--upgrade"])
    subprocess.check_call([blender_python, "-m", "pip", "install", "numpy"])


def main():
    if "--" not in sys.argv:
        raise SystemExit("Expected output GLB path after --")
    args = sys.argv[sys.argv.index("--") + 1:]
    if len(args) != 1:
        raise SystemExit("Usage: blender --background --python create_test_glb.py -- output.glb")
    output = Path(args[0]).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.7, location=(0, 1.2, 0))
    sphere = bpy.context.object
    sphere.name = "GLB Test Sphere"
    material = bpy.data.materials.new("GLB Test Material")
    material.diffuse_color = (0.1, 0.45, 0.9, 1.0)
    material.use_nodes = True
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.1, 0.45, 0.9, 1.0)
    sphere.data.materials.append(material)

    bpy.ops.object.select_all(action="DESELECT")
    sphere.select_set(True)
    bpy.context.view_layer.objects.active = sphere
    bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB", use_selection=True)
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError(f"Failed to create GLB fixture: {output}")
    print(f"GLB_FIXTURE_OK: {output}")


if __name__ == "__main__":
    main()
