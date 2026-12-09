"""Generate the shared Source-style missing-material and missing-model assets.

Run with Blender:

    blender -b --python utils/models/generate_source_error_assets.py
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import addon_utils
import bpy


ROOT = Path(__file__).resolve().parents[2]
TEXTURE_DIR = ROOT / "gfx/interface/icons/source"
MODEL_DIR = ROOT / "gfx/models/ships/source"
MISSING_TEXTURE_PATH = TEXTURE_DIR / "touhou_missing_texture.dds"
MISSING_TEXTURE_PREVIEW = Path("/tmp/touhou4_missing_texture.png")
ERROR_TEXTURE_PATH = MODEL_DIR / "error.dds"
ERROR_TEXTURE_PREVIEW = Path("/tmp/touhou4_error_model_texture.png")
MESH_PATH = MODEL_DIR / "error.mesh"
BLEND_PATH = MODEL_DIR / "error.blend"
FONT_PATH = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
CHECKER_SIZE = 64
CHECKER_CELL = 8


def generate_missing_texture() -> None:
    """Render a two-colour, text-free missing-material checker."""
    TEXTURE_DIR.mkdir(parents=True, exist_ok=True)

    checker_rectangles = []
    for y in range(0, CHECKER_SIZE, CHECKER_CELL):
        for x in range(0, CHECKER_SIZE, CHECKER_CELL):
            if (x // CHECKER_CELL + y // CHECKER_CELL) % 2:
                checker_rectangles.append(
                    f"rectangle {x},{y} {x + CHECKER_CELL - 1},{y + CHECKER_CELL - 1}"
                )

    subprocess.run(
        [
            "magick",
            "-size",
            f"{CHECKER_SIZE}x{CHECKER_SIZE}",
            "xc:#7515a2",
            "-fill",
            "#120018",
            "-draw",
            " ".join(checker_rectangles),
            "-filter",
            "point",
            "-resize",
            "512x512",
            "-alpha",
            "off",
            str(MISSING_TEXTURE_PREVIEW),
        ],
        check=True,
    )

    subprocess.run(
        [
            "magick",
            str(MISSING_TEXTURE_PREVIEW),
            "-define",
            "dds:compression=dxt1",
            "-define",
            "dds:mipmaps=0",
            str(MISSING_TEXTURE_PATH),
        ],
        check=True,
    )


def generate_error_texture() -> None:
    """Render the solid red material used by the Source-style ERROR model."""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            "magick",
            "-size",
            "512x512",
            "xc:#ff1a12",
            "-alpha",
            "off",
            str(ERROR_TEXTURE_PREVIEW),
        ],
        check=True,
    )

    subprocess.run(
        [
            "magick",
            str(ERROR_TEXTURE_PREVIEW),
            "-define",
            "dds:compression=dxt1",
            "-define",
            "dds:mipmaps=0",
            str(ERROR_TEXTURE_PATH),
        ],
        check=True,
    )


def add_error_material(obj: bpy.types.Object) -> None:
    addon_utils.enable("io_pdx_mesh", default_set=True, persistent=True)
    from io_pdx_mesh.pdx_blender.blender_import_export import PDX_SHADER

    texture = bpy.data.images.load(str(ERROR_TEXTURE_PATH), check_existing=True)
    texture.alpha_mode = "CHANNEL_PACKED"

    material = bpy.data.materials.new("error_material")
    material.use_nodes = True
    material[PDX_SHADER] = "PdxMeshShip"

    nodes = material.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    image = nodes.new("ShaderNodeTexImage")
    image.image = texture
    image.interpolation = "Closest"

    material.node_tree.links.new(image.outputs["Color"], shader.inputs["Base Color"])
    material.node_tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    obj.data.materials.append(material)


def build_error_mesh() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    font = bpy.data.fonts.load(str(FONT_PATH), check_existing=True)
    curve = bpy.data.curves.new("error", type="FONT")
    curve.body = "ERROR"
    curve.font = font
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = 2.4
    curve.extrude = 0.34
    curve.bevel_depth = 0.09
    curve.bevel_resolution = 2
    curve.resolution_u = 3

    obj = bpy.data.objects.new("error", curve)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Blender's Z becomes Stellaris Y. This makes the text upright in game space,
    # with the extrusion running along the ship model's forward/backward axis.
    obj.rotation_euler[0] = math.pi / 2
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.active_object
    obj.name = "error"
    obj.data.name = "error"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    add_error_material(obj)

    from io_pdx_mesh.pdx_blender.blender_import_export import export_meshfile, set_mesh_index

    set_mesh_index(obj.data, 0)
    export_meshfile(
        str(MESH_PATH),
        exp_mesh=True,
        exp_skel=False,
        exp_locs=False,
        exp_selected=False,
        sort_verts="+",
    )

    for image in bpy.data.images:
        if image.filepath:
            image.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))


def main() -> None:
    generate_missing_texture()
    generate_error_texture()
    build_error_mesh()
    print(f"Generated {MISSING_TEXTURE_PATH.relative_to(ROOT)}")
    print(f"Generated {ERROR_TEXTURE_PATH.relative_to(ROOT)}")
    print(f"Generated {MESH_PATH.relative_to(ROOT)}")
    print(f"Generated {BLEND_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
