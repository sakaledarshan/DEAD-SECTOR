"""Blender 5.0.1 batch 3D-to-16-bit pixel-art asset builder for DEAD SECTOR.

Run via:
  D:\\blender\\blender.exe --background --python build_blender_assets.py

Upgrades:
  - 26 deg orthographic camera tilt for humanoids (faces, visors, ties, bandoliers pop clearly!)
  - 50 deg tilt for vehicles & static environment props
  - Larger 32x36 standard humanoid canvases (brutes 42x44, strongman 48x40, boss 42x56)
  - Distinct silhouettes: sprint-leaning runners, giant balloons + strings, thick metallic barbell,
    angular beveled brute armor, sharper geometric helmets & specular visors
  - Emissive-only *_glow.png sprite-strip pass for glowing enemies using Holdout occlusion
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy


OUT_DIR = Path(__file__).resolve().parent.parent / "assets"

_MAT_CACHE: dict[str, bpy.types.Material] = {}
_EMISSIVE_MAT_NAMES: set[str] = set()
_HOLDOUT_MAT: bpy.types.Material | None = None


# ---------------------------------------------------------------------------
# Color & Toon Material Helpers (Hue-shifted 3-band Constant ramp!)
# ---------------------------------------------------------------------------

def hex_to_lin(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    srgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def toon_mat(
    name: str,
    shadow_hex: str,
    mid_hex: str,
    hi_hex: str,
    *,
    emissive: bool = False,
    emit_strength: float = 1.0,
) -> bpy.types.Material:
    if name in _MAT_CACHE:
        return _MAT_CACHE[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if emissive:
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*hex_to_lin(hi_hex), 1.0)
        em.inputs["Strength"].default_value = emit_strength
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        _EMISSIVE_MAT_NAMES.add(name)
    else:
        bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
        bsdf.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        s2r = nt.nodes.new("ShaderNodeShaderToRGB")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.interpolation = "CONSTANT"
        cr.elements[0].position = 0.0
        cr.elements[0].color = (*hex_to_lin(shadow_hex), 1.0)
        cr.elements[1].position = 0.28
        cr.elements[1].color = (*hex_to_lin(mid_hex), 1.0)
        e_hi = cr.elements.new(0.70)
        e_hi.color = (*hex_to_lin(hi_hex), 1.0)
        nt.links.new(bsdf.outputs["BSDF"], s2r.inputs["Shader"])
        nt.links.new(s2r.outputs["Color"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], out.inputs["Surface"])

    _MAT_CACHE[name] = mat
    return mat


def _get_holdout_mat() -> bpy.types.Material:
    global _HOLDOUT_MAT
    if _HOLDOUT_MAT is not None and _HOLDOUT_MAT.name in bpy.data.materials:
        return _HOLDOUT_MAT
    mat = bpy.data.materials.new(name="__HoldoutMask__")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hold = nt.nodes.new("ShaderNodeHoldout")
    nt.links.new(hold.outputs["Holdout"], out.inputs["Surface"])
    _HOLDOUT_MAT = mat
    return mat


def _init_palette() -> dict[str, bpy.types.Material]:
    return {
        "skin_human": toon_mat("skin_human", "#A47254", "#E2AC88", "#F8D4B2"),
        "skin_zombie": toon_mat("skin_zombie", "#3B5734", "#76A458", "#A8D47C"),
        "skin_toxic": toon_mat("skin_toxic", "#2D5224", "#64A83E", "#9DE25E"),
        "skin_drowned": toon_mat("skin_drowned", "#3A5448", "#6C947C", "#9EC0AA"),
        "skin_bog": toon_mat("skin_bog", "#364C24", "#6F8E44", "#A4BC6A"),
        "skin_ice": toon_mat("skin_ice", "#547694", "#98BED8", "#D4ECFC"),
        "skin_clown": toon_mat("skin_clown", "#969098", "#E4E2DC", "#FAF8F4"),
        "skin_magma": toon_mat("skin_magma", "#1B161A", "#282226", "#3A3236"),
        "skin_electro": toon_mat("skin_electro", "#5E4868", "#A884AA", "#D4B4D0"),
        "cap_brown": toon_mat("cap_brown", "#462E22", "#845A3B", "#B28258"),
        "jacket_tan": toon_mat("jacket_tan", "#6A4A2E", "#B68652", "#E2B274"),
        "pack_olive": toon_mat("pack_olive", "#3E4B32", "#687852", "#90A470"),
        "jeans": toon_mat("jeans", "#264270", "#4A78B4", "#76A8E2"),
        "boots": toon_mat("boots", "#261E1E", "#483224", "#6E4E3A"),
        "leather": toon_mat("leather", "#241816", "#4C3424", "#704E36"),
        "brass": toon_mat("brass", "#88641E", "#D8AC3C", "#F8DC72"),
        "shirt_grey": toon_mat("shirt_grey", "#3C3836", "#726856", "#A2967C"),
        "shirt_red": toon_mat("shirt_red", "#621E24", "#B23C38", "#E4685E"),
        "shirt_white": toon_mat("shirt_white", "#7E8A96", "#CCD6DE", "#F2F6FA"),
        "suit_dark": toon_mat("suit_dark", "#242228", "#504846", "#766C68"),
        "riot_navy": toon_mat("riot_navy", "#1B2434", "#3B4B64", "#647A9A"),
        "hazmat": toon_mat("hazmat", "#8E6C14", "#D8B22E", "#F8DC60"),
        "parka_orange": toon_mat("parka_orange", "#82381E", "#D86E30", "#F89A54"),
        "apron_brown": toon_mat("apron_brown", "#4A3224", "#8A5E42", "#BA845C"),
        "metal_dark": toon_mat("metal_dark", "#1C222C", "#424A58", "#6E7A90"),
        "metal_mid": toon_mat("metal_mid", "#46505E", "#8492A6", "#C4D0E0"),
        "metal_bright": toon_mat("metal_bright", "#7E8C9E", "#C4D2E2", "#F2F8FF"),
        "wood_dark": toon_mat("wood_dark", "#3E2A1E", "#6E4C32", "#966A46"),
        "wood_mid": toon_mat("wood_mid", "#563822", "#96663C", "#C48E58"),
        "acid_glow": toon_mat("acid_glow", "#4EA822", "#7CE032", "#C4F86E", emissive=True, emit_strength=1.0),
        "lava_glow": toon_mat("lava_glow", "#A82A08", "#E65214", "#FF6A1A", emissive=True, emit_strength=1.0),
        "lava_core": toon_mat("lava_core", "#E68218", "#FFB834", "#FFE064", emissive=True, emit_strength=1.0),
        "cyan_glow": toon_mat("cyan_glow", "#1B7CA8", "#34A8D8", "#48C8F0", emissive=True, emit_strength=1.0),
        "amber_glow": toon_mat("amber_glow", "#B86612", "#EA9224", "#FFCC58", emissive=True, emit_strength=1.0),
        "eye_pale": toon_mat("eye_pale", "#C8C89C", "#EEECC4", "#FFFFE0", emissive=True, emit_strength=1.0),
        "eye_red": toon_mat("eye_red", "#941414", "#D82820", "#FF4A38", emissive=True, emit_strength=1.0),
        "hair_dark": toon_mat("hair_dark", "#1A181E", "#30282C", "#483C3E"),
        "hair_brown": toon_mat("hair_brown", "#2E2018", "#503826", "#745238"),
        "brow_shadow": toon_mat("brow_shadow", "#18201A", "#2C382A", "#42523E"),
        "headband_red": toon_mat("headband_red", "#7A161E", "#CE2A32", "#FF5458"),
        "undershirt": toon_mat("undershirt", "#848A94", "#C8CCD4", "#EDF0F4"),
        "caution_yel": toon_mat("caution_yel", "#9C7212", "#EAB828", "#FFE266"),
        "rebar_steel": toon_mat("rebar_steel", "#34323A", "#68626E", "#A09AA8"),
        "canteen": toon_mat("canteen", "#4A5C66", "#88A0AC", "#BED2DC"),
        "ice_armor": toon_mat("ice_armor", "#385672", "#5A80A4", "#86B0D2"),
        "ice_spike": toon_mat("ice_spike", "#1E6E94", "#369CC8", "#48C8F0", emissive=True, emit_strength=0.95),
        "dog_fur": toon_mat("dog_fur", "#422C1E", "#7C5236", "#AE7A54"),
        "rat_fur": toon_mat("rat_fur", "#3E3C44", "#72707A", "#A2A0AC"),
        "rat_pink": toon_mat("rat_pink", "#7C464E", "#C47882", "#E8A6AE"),
        "moccasin": toon_mat("moccasin", "#1E2A22", "#3A4C38", "#5E7454"),
        "rattler": toon_mat("rattler", "#5E462A", "#9E7848", "#CFA86E"),
        "witch_robe": toon_mat("witch_robe", "#221A2C", "#423254", "#684E82"),
        "witch_glow": toon_mat("witch_glow", "#2CA42E", "#58E452", "#AEFF96", emissive=True, emit_strength=1.0),
        "beetle_shell": toon_mat("beetle_shell", "#281C1E", "#562E28", "#8C4232"),
        "spider_ice": toon_mat("spider_ice", "#386882", "#6EB2D2", "#B2E2F8"),
        "albino_gator": toon_mat("albino_gator", "#969084", "#D8D2C2", "#F4EFE2"),
        "specimen_green": toon_mat("specimen_green", "#225832", "#4AA854", "#8CE27C"),
        "duster_coat": toon_mat("duster_coat", "#2E241E", "#584434", "#82644C"),
        "tnt_red": toon_mat("tnt_red", "#681616", "#C62824", "#F24C44"),
        "bone_antler": toon_mat("bone_antler", "#1E789C", "#54C4E8", "#AEEFFF", emissive=True, emit_strength=0.95),
        "rattle_tan": toon_mat("rattle_tan", "#886E42", "#CCA86C", "#EFE0A8"),
        "eye_dark": toon_mat("eye_dark", "#121216", "#1C1C22", "#282832"),
        "mouth_dark": toon_mat("mouth_dark", "#241418", "#3C1E24", "#582A30"),
        "blood": toon_mat("blood", "#581018", "#9E1E24", "#CC363A"),
        "gator": toon_mat("gator", "#2C3B28", "#506A42", "#7A9664"),
        "scorp": toon_mat("scorp", "#58221A", "#9C422E", "#CE6644"),
        "wolf_fur": toon_mat("wolf_fur", "#7C8C9E", "#CBD4DE", "#EFF4F8"),
        "balloon_red": toon_mat("balloon_red", "#8E1C22", "#E43A3C", "#FF8686"),
        "balloon_yel": toon_mat("balloon_yel", "#926E14", "#F0C432", "#FFEC8A"),
        "balloon_blu": toon_mat("balloon_blu", "#1C4888", "#3884E2", "#88C4FF"),
        "string_light": toon_mat("string_light", "#B8B8C0", "#E4E4EC", "#FFFFFF"),
        "gold": toon_mat("gold", "#8C6818", "#DAA834", "#FCE074"),
        "blue_cargo": toon_mat("blue_cargo", "#223A58", "#3C628E", "#6490C2"),
        "red_cargo": toon_mat("red_cargo", "#5A201E", "#9C3C34", "#CA5E52"),
        "car_rust": toon_mat("car_rust", "#4E3422", "#885E40", "#B4845E"),
        "car_tan": toon_mat("car_tan", "#5E543E", "#9C8E6A", "#C4B48C"),
        "car_grey": toon_mat("car_grey", "#404650", "#767E8C", "#A4AEBC"),
        "glass": toon_mat("glass", "#24303A", "#4A6276", "#88AEC4"),
        "snow": toon_mat("snow", "#96AAC0", "#D6E2EE", "#F4F8FC"),
        "cactus": toon_mat("cactus", "#2C5428", "#4E8842", "#78B262"),
        "moss": toon_mat("moss", "#284224", "#4A723A", "#729E56"),
        "tire": toon_mat("tire", "#141418", "#262830", "#424652"),
        "spec_white": toon_mat("spec_white", "#B8C8DC", "#DCE8F6", "#FFFFFF"),
    }


# ---------------------------------------------------------------------------
# Scene & Render Configuration (Blender 5.0.1 Safe!)
# ---------------------------------------------------------------------------

def reset_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    _MAT_CACHE.clear()
    _EMISSIVE_MAT_NAMES.clear()
    global _HOLDOUT_MAT
    _HOLDOUT_MAT = None

    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            continue

    scene.render.film_transparent = True
    scene.render.filter_size = 0.01  # Hard pixel edges, ZERO AA blur
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 8
        if hasattr(scene.eevee, "use_bloom"):
            scene.eevee.use_bloom = False

    # Fixed top-left directional Sun light
    sun_data = bpy.data.lights.new("PixelSun", type="SUN")
    sun_data.energy = 3.55
    sun_data.color = (1.0, 0.98, 0.92)
    sun = bpy.data.objects.new("PixelSun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(34), math.radians(-18), math.radians(-28))

    cam_data = bpy.data.cameras.new("PixelCam")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.1
    cam_data.clip_end = 100.0
    cam = bpy.data.objects.new("PixelCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene


def aim_camera(
    scene: bpy.types.Scene,
    ortho_scale: float,
    target_z: float = 0.95,
    tilt_deg: float = 26.0,
    yaw_deg: float = 0.0,
) -> None:
    """Positions locked orthographic camera; 24-28 deg for characters, 48-52 deg for props."""
    cam = scene.camera
    cam.data.ortho_scale = ortho_scale
    tilt = math.radians(tilt_deg)
    yaw = math.radians(yaw_deg)
    dist = 14.0
    # Tilt = 90 - elevation from horizontal: in Blender, rotation_euler.x = 90 deg is horizontal front view.
    # For our top-down 3/4 view (where 0 deg was straight down), camera pitch X = (90 - tilt_deg).
    cam.rotation_euler = (math.radians(90.0 - tilt_deg), 0.0, yaw)
    # Place camera along +Z rotated by cam rotation so it looks directly at (0, 0, target_z)
    rx = math.sin(yaw) * math.cos(tilt) * dist
    ry = -math.cos(yaw) * math.cos(tilt) * dist
    rz = target_z + math.sin(tilt) * dist
    cam.location = (rx, ry, rz)


def clear_meshes(scene: bpy.types.Scene) -> None:
    for obj in list(scene.objects):
        if obj.type == "MESH":
            bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)


# ---------------------------------------------------------------------------
# Fast Primitive Builders (facing +X so Pygame right/left flip works cleanly!)
# ---------------------------------------------------------------------------

def _smooth(obj: bpy.types.Object) -> None:
    if obj.type == "MESH" and obj.data is not None:
        for poly in obj.data.polygons:
            poly.use_smooth = True


def _add_box(
    name: str,
    loc: tuple[float, float, float],
    scale: tuple[float, float, float],
    mat: bpy.types.Material,
    rot=(0.0, 0.0, 0.0),
    bevel: float = 0.0,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 1
        bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.materials.append(mat)
    return obj


def _add_sphere(name: str, loc: tuple[float, float, float], scale: tuple[float, float, float], mat: bpy.types.Material, segs: int = 16) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=max(8, segs // 2), radius=0.5, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    _smooth(obj)
    obj.data.materials.append(mat)
    return obj


def _add_cyl(name: str, loc: tuple[float, float, float], radius: float, depth: float, mat: bpy.types.Material, rot=(0.0, 0.0, 0.0), verts: int = 14) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    _smooth(obj)
    obj.data.materials.append(mat)
    return obj


def _add_cone(name: str, loc: tuple[float, float, float], r1: float, depth: float, mat: bpy.types.Material, rot=(0.0, 0.0, 0.0), verts: int = 6) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=0.0, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def _add_segment(name: str, p0: tuple[float, float, float], p1: tuple[float, float, float], radius: float, mat: bpy.types.Material) -> bpy.types.Object:
    """Adds a thin cylinder connecting p0 -> p1 (used for taut balloon strings & handles)."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    if dist < 1e-4:
        return _add_cyl(name, p0, radius, 0.05, mat, verts=6)
    mid = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, (p0[2] + p1[2]) * 0.5)
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=radius, depth=dist, location=mid)
    obj = bpy.context.active_object
    obj.name = name
    from mathutils import Vector
    vec = Vector((dx, dy, dz)).normalized()
    quat = vec.to_track_quat("Z", "Y")
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = quat
    obj.data.materials.append(mat)
    return obj


# ---------------------------------------------------------------------------
# Pure-bpy Horizontal Sprite-Sheet Renderer (+ optional emissive glow strip!)
# ---------------------------------------------------------------------------

_NORMAL_MAT: bpy.types.Material | None = None


def _get_normal_mat() -> bpy.types.Material:
    """View-space normal-map shader (compatible with Godot 4 CanvasTexture & OpenGL 2D lighting)."""
    global _NORMAL_MAT
    if _NORMAL_MAT is not None:
        return _NORMAL_MAT
    mat = bpy.data.materials.new("_DS_ViewNormal")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    vec_xform = nt.nodes.new("ShaderNodeVectorTransform")
    vec_xform.vector_type = "NORMAL"
    vec_xform.convert_from = "WORLD"
    vec_xform.convert_to = "CAMERA"
    map_range = nt.nodes.new("ShaderNodeMapRange")
    map_range.data_type = "FLOAT_VECTOR"
    map_range.inputs["From Min"].default_value = (-1.0, -1.0, -1.0)
    map_range.inputs["From Max"].default_value = (1.0, 1.0, 1.0)
    map_range.inputs["To Min"].default_value = (0.0, 0.0, 0.0)
    map_range.inputs["To Max"].default_value = (1.0, 1.0, 1.0)
    nt.links.new(geom.outputs["Normal"], vec_xform.inputs["Vector"])
    nt.links.new(vec_xform.outputs["Vector"], map_range.inputs["Vector"])
    nt.links.new(map_range.outputs["Vector"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    _NORMAL_MAT = mat
    return mat


def _pack_strip(paths: list[Path], out_path: Path, name: str, w: int, h: int) -> None:
    imgs = [bpy.data.images.load(str(fp)) for fp in paths]
    strip_w = w * len(imgs)
    strip = bpy.data.images.new(name, width=strip_w, height=h, alpha=True)
    buf = [0.0] * (strip_w * h * 4)
    for idx, img in enumerate(imgs):
        px = list(img.pixels)
        xo = idx * w
        for y in range(h):
            s0 = y * w * 4
            d0 = (y * strip_w + xo) * 4
            buf[d0 : d0 + w * 4] = px[s0 : s0 + w * 4]
        bpy.data.images.remove(img)
    strip.pixels[:] = buf
    strip.filepath_raw = str(out_path)
    strip.file_format = "PNG"
    strip.save()
    bpy.data.images.remove(strip)


def render_strip(
    scene: bpy.types.Scene,
    name: str,
    w: int,
    h: int,
    frames: int,
    build_frame_fn,
    *,
    emit_glow: bool = False,
    emit_normal: bool = False,
    out_dir: Path = OUT_DIR,
) -> Path:
    """Renders albedo strip `name.png`, optional `*_glow.png`, and optional `*_normal.png`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_dir / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = w
    scene.render.resolution_y = h

    paths: list[Path] = []
    glow_paths: list[Path] = []
    norm_paths: list[Path] = []
    holdout = _get_holdout_mat() if emit_glow else None
    norm_mat = _get_normal_mat() if emit_normal else None

    for f in range(frames):
        clear_meshes(scene)
        build_frame_fn(f)

        # Albedo pass
        fp = tmp_dir / f"{name}_{f}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        paths.append(fp)

        # Emissive-only pass (swap all non-emissive mats to Holdout so glowing parts stay properly occluded!)
        if emit_glow and holdout is not None:
            for obj in scene.objects:
                if obj.type != "MESH" or not obj.data.materials:
                    continue
                for slot in obj.material_slots:
                    if slot.material is not None and slot.material.name not in _EMISSIVE_MAT_NAMES:
                        slot.material = holdout
            gp = tmp_dir / f"{name}_glow_{f}.png"
            scene.render.filepath = str(gp)
            bpy.ops.render.render(write_still=True)
            glow_paths.append(gp)

        # Camera-space normal-map pass (replaces all slots cleanly after albedo/glow!)
        if emit_normal and norm_mat is not None:
            for obj in scene.objects:
                if obj.type != "MESH" or not obj.data.materials:
                    continue
                for slot in obj.material_slots:
                    if slot.material is not None:
                        slot.material = norm_mat
            np_fp = tmp_dir / f"{name}_norm_{f}.png"
            scene.render.filepath = str(np_fp)
            bpy.ops.render.render(write_still=True)
            norm_paths.append(np_fp)

    out_path = out_dir / f"{name}.png"
    _pack_strip(paths, out_path, name, w, h)

    if emit_glow and glow_paths:
        glow_base = name[:-6] if name.endswith("_strip") else name
        glow_path = out_dir / f"{glow_base}_glow.png"
        _pack_strip(glow_paths, glow_path, f"{glow_base}_glow", w, h)
        print(f"  [GLOW] {glow_path.name} ({w * len(glow_paths)}x{h}, {frames}f)")

    if emit_normal and norm_paths:
        norm_base = name[:-6] if name.endswith("_strip") else name
        norm_path = out_dir / f"{norm_base}_normal.png"
        _pack_strip(norm_paths, norm_path, f"{norm_base}_normal", w, h)
        print(f"  [NORM] {norm_path.name} ({w * len(norm_paths)}x{h}, {frames}f)")

    for fp in paths + glow_paths + norm_paths:
        try:
            fp.unlink()
        except OSError:
            pass
    try:
        tmp_dir.rmdir()
    except OSError:
        pass
    print(f"  [OK] {out_path.name} ({w * len(paths)}x{h}, {frames}f)")
    return out_path


# ---------------------------------------------------------------------------
# 3D Character Builders (Distinct poses, faces, angular armor & silhouettes!)
# ---------------------------------------------------------------------------

def _build_humanoid(
    P: dict[str, bpy.types.Material],
    frame: int,
    *,
    skin: str,
    shirt: str,
    pants: str,
    boots: str = "boots",
    eye: str = "eye_pale",
    bulky: float = 1.0,
    torso_w: float = 1.0,
    torso_d: float = 1.0,
    tall: float = 1.0,
    lean: float = 0.0,
    hunch: float = 0.0,
    arm_mode: str = "shamble",  # "shamble", "sprint", "idle", "raised_r", "heavy_hold", "hero_stride", "wrecker"
    angular_torso: bool = False,
    shoulder_pads: str | None = None,
    mouth: str | None = "mouth_dark",
    stilts: bool = False,
    frames: int = 6,
    extras=None,
) -> None:
    if frames >= 6:
        # Expressive 6-frame stride: contact, down, passing x2 with foot lift, torso twist & head follow-through
        phase = (frame % frames) * (math.tau / frames)
        sin_p = math.sin(phase)
        cos_p = math.cos(phase)
        lx_l = 0.34 * sin_p
        lx_r = -0.34 * sin_p
        lift_l = max(0.0, cos_p) * 0.14
        lift_r = max(0.0, -cos_p) * 0.14
        bob = abs(cos_p) * 0.11
        twist = sin_p * 0.17
        head_bob = math.sin(phase * 2.0 - 0.5) * 0.04
        swing = sin_p * 0.44
        leg_rot_l = -sin_p * 0.36
        leg_rot_r = sin_p * 0.36
    else:
        strides = ((-0.30, 0.30), (0.0, 0.0), (0.30, -0.30), (0.0, 0.0))
        bob = (0.0, 0.09, 0.0, 0.09)[frame % 4]
        lx_l, lx_r = strides[frame % 4]
        lift_l = lift_r = 0.0
        twist = 0.0
        head_bob = 0.0
        swing = (0.28, 0.0, -0.28, 0.0)[frame % 4]
        leg_rot_l = -lx_l * 0.65
        leg_rot_r = -lx_r * 0.65
    z_off = 0.72 if stilts else 0.0

    # Stilts (Boss Ringmaster)
    if stilts:
        _add_cyl("stilt_l", (lx_l * 0.7, 0.24, 0.44), 0.075, 0.90, P["wood_mid"])
        _add_cyl("stilt_r", (lx_r * 0.7, -0.24, 0.44), 0.075, 0.90, P["wood_mid"])

    # Legs, pelvis & chunky boots (pelvis bridges torso bob so legs never detach on passing frames!)
    leg_h = 0.70 * tall
    _add_box("pelvis", (0.0, 0.0, z_off + leg_h - 0.04 + bob * 0.45), (0.52 * bulky * torso_d, 0.72 * bulky * torso_w, 0.24), P[pants], rot=(0, 0, twist * 0.5), bevel=0.04)
    _add_box("leg_l", (lx_l, 0.25 * bulky, z_off + leg_h * 0.5 + lift_l * 0.45), (0.30 * bulky, 0.26 * bulky, leg_h), P[pants], rot=(0, leg_rot_l, 0), bevel=0.05)
    _add_box("leg_r", (lx_r, -0.25 * bulky, z_off + leg_h * 0.5 + lift_r * 0.45), (0.30 * bulky, 0.26 * bulky, leg_h), P[pants], rot=(0, leg_rot_r, 0), bevel=0.05)
    _add_box("boot_l", (lx_l + 0.08, 0.25 * bulky, z_off + 0.12 + lift_l), (0.42 * bulky, 0.30 * bulky, 0.22), P[boots], rot=(0, leg_rot_l * 0.35, 0), bevel=0.04)
    _add_box("boot_r", (lx_r + 0.08, -0.25 * bulky, z_off + 0.12 + lift_r), (0.42 * bulky, 0.30 * bulky, 0.22), P[boots], rot=(0, leg_rot_r * 0.35, 0), bevel=0.04)

    # Torso (angular beveled block for armored/brute types, sculpted oval for others)
    tz = z_off + 0.62 * tall + 0.40 * tall + bob
    tw = 0.68 * bulky * torso_d
    td = 0.88 * bulky * torso_w
    th = 0.82 * tall
    dyn_lean = lean + (0.04 * abs(swing) if frames >= 6 else 0.0)
    if angular_torso:
        _add_box("torso", (dyn_lean * 0.45, 0.0, tz), (tw, td, th), P[shirt], rot=(0, dyn_lean * 0.9, twist), bevel=0.10)
    else:
        _add_box("torso", (dyn_lean * 0.45, 0.0, tz), (tw * 0.96, td * 0.94, th * 0.96), P[shirt], rot=(0, dyn_lean * 0.9, twist), bevel=0.22)

    # Hunched beveled shoulder plates for brutes!
    if shoulder_pads is not None:
        for side in (-1, 1):
            sh_x = dyn_lean * 0.35 - hunch * 0.1 - side * math.sin(twist) * 0.16
            _add_box(
                f"sh_{side}",
                (sh_x, side * (td * 0.56), tz + th * 0.28),
                (0.50 * bulky, 0.38 * bulky, 0.42 * tall),
                P[shoulder_pads],
                rot=(side * 0.22, 0.18, twist),
                bevel=0.08,
            )

    # Head positioned clearly forward/up so faces, eyes, visors, beards pop at 24-26 deg!
    hz = tz + 0.68 * tall - hunch * 0.20 + head_bob
    hx = dyn_lean + hunch * 0.22
    h_sc = max(1.0, bulky * 0.80)
    _add_box("head", (hx, 0.0, hz), (0.76 * h_sc, 0.78 * h_sc, 0.74), P[skin], rot=(0, head_bob * 0.9, twist * 0.35), bevel=0.18)

    # Bold high-contrast eyes + grim mouth facing +X (clearly visible at front 3/4 view!)
    _add_box("eye_l", (hx + 0.37 * h_sc, 0.18 * h_sc, hz + 0.08), (0.10, 0.16, 0.15), P[eye])
    _add_box("eye_r", (hx + 0.37 * h_sc, -0.18 * h_sc, hz + 0.08), (0.10, 0.16, 0.15), P[eye])
    if mouth is not None:
        _add_box("mouth", (hx + 0.36 * h_sc, 0.0, hz - 0.16), (0.10, 0.30 * h_sc, 0.11), P[mouth])

    # Distinct arm poses per archetype!
    if arm_mode == "shamble":
        # Asymmetrical zombie reach with swaying arms & slight lunge pulse
        _add_box("arm_l", (hx + 0.42 + swing * 0.42, td * 0.56, tz + 0.12 + swing * 0.06), (0.62, 0.22 * bulky, 0.22 * bulky), P[shirt], rot=(0, -0.18 - swing * 0.28, twist * 0.5), bevel=0.05)
        _add_box("arm_r", (hx + 0.36 - swing * 0.42, -td * 0.56, tz - 0.06 - swing * 0.06), (0.58, 0.22 * bulky, 0.22 * bulky), P[shirt], rot=(0, 0.24 + swing * 0.28, twist * 0.5), bevel=0.05)
        _add_sphere("hand_l", (hx + 0.75 + swing * 0.44, td * 0.56, tz + 0.16 + swing * 0.08), (0.25, 0.25, 0.25), P[skin], segs=10)
        _add_sphere("hand_r", (hx + 0.68 - swing * 0.44, -td * 0.56, tz - 0.12 - swing * 0.08), (0.25, 0.25, 0.25), P[skin], segs=10)
    elif arm_mode == "hero_stride":
        # Natural tactical arms with counter-swing (weapon renders cleanly at front in Pygame)
        _add_box("arm_l", (0.04 + swing * 0.52, td * 0.56, tz - 0.02 + abs(swing) * 0.04), (0.30, 0.24, 0.52), P[shirt], rot=(0, -swing * 0.75, twist * 0.4), bevel=0.06)
        _add_box("arm_r", (0.04 - swing * 0.52, -td * 0.56, tz - 0.02 + abs(swing) * 0.04), (0.30, 0.24, 0.52), P[shirt], rot=(0, swing * 0.75, twist * 0.4), bevel=0.06)
        _add_sphere("hand_l", (0.06 + swing * 0.65, td * 0.56, tz - 0.30 + abs(swing) * 0.08), (0.21, 0.21, 0.21), P[skin], segs=8)
        _add_sphere("hand_r", (0.06 - swing * 0.65, -td * 0.56, tz - 0.30 + abs(swing) * 0.08), (0.21, 0.21, 0.21), P[skin], segs=8)
    elif arm_mode == "wrecker":
        # Left arm braces tower shield forward; right arm swings chained concrete slab with weight!
        _add_box("arm_l", (0.28 + swing * 0.12, td * 0.58, tz + 0.08), (0.58, 0.30 * bulky, 0.28 * bulky), P[shirt], rot=(0, -0.15, twist * 0.4), bevel=0.06)
        _add_box("arm_r", (0.22 - swing * 0.32, -td * 0.62, tz - 0.04 - swing * 0.08), (0.62, 0.30 * bulky, 0.30 * bulky), P[shirt], rot=(0, 0.18 + swing * 0.35, twist * 0.4), bevel=0.06)
    elif arm_mode == "sprint":
        # Dynamic asymmetric pumping sprint arms!
        _add_box("arm_l", (hx + 0.18 + swing * 0.85, td * 0.58, tz + 0.08), (0.54, 0.21, 0.21), P[shirt], rot=(0, -0.55 - swing, 0), bevel=0.04)
        _add_box("arm_r", (hx - 0.05 - swing * 0.85, -td * 0.58, tz + 0.04), (0.54, 0.21, 0.21), P[shirt], rot=(0, 0.55 + swing, 0), bevel=0.04)
        _add_sphere("hand_l", (hx + 0.42 + swing * 0.85, td * 0.58, tz + 0.22), (0.22, 0.22, 0.22), P[skin], segs=8)
        _add_sphere("hand_r", (hx - 0.26 - swing * 0.85, -td * 0.58, tz - 0.08), (0.22, 0.22, 0.22), P[skin], segs=8)
    elif arm_mode == "raised_r":
        # Balloon runner: left arm pumps, right arm raised high holding balloons!
        _add_box("arm_l", (hx + 0.24 + swing * 0.6, td * 0.58, tz + 0.06), (0.50, 0.21, 0.21), P[shirt], rot=(0, -0.42, 0), bevel=0.04)
        _add_box("arm_r", (hx + 0.18, -td * 0.62, tz + 0.44), (0.22, 0.22, 0.64), P[shirt], rot=(0.12, 0.18, 0), bevel=0.04)
        _add_sphere("hand_r", (hx + 0.24, -td * 0.66, tz + 0.78), (0.22, 0.22, 0.22), P[skin], segs=8)
    elif arm_mode == "heavy_hold":
        # Strongman holding barbell high & forward cleanly separated from torso!
        _add_box("arm_l", (hx + 0.34, td * 0.62, tz + 0.20), (0.64, 0.28 * bulky, 0.28 * bulky), P[skin], rot=(0, -0.25, 0), bevel=0.06)
        _add_box("arm_r", (hx + 0.34, -td * 0.62, tz + 0.20), (0.64, 0.28 * bulky, 0.28 * bulky), P[skin], rot=(0, -0.25, 0), bevel=0.06)
    else:
        # Idle / survivor arms at side (weapon rendered separately in Pygame!)
        _add_box("arm_l", (0.04 + swing * 0.6, td * 0.56, tz - 0.02), (0.28, 0.24, 0.52), P[shirt], bevel=0.05)
        _add_box("arm_r", (0.04 - swing * 0.6, -td * 0.56, tz - 0.02), (0.28, 0.24, 0.52), P[shirt], bevel=0.05)

    if extras is not None:
        extras(hx, tz, hz, bob)


def _build_player(P, frame: int) -> None:
    tail_wave = math.sin((frame % 6) * (math.tau / 6.0)) * 0.22
    def acc(hx, tz, hz, bob):
        # Iconic red survivor headband + fluttering bandana tails behind head!
        _add_box("headband", (hx, 0.0, hz + 0.18), (0.82, 0.84, 0.13), P["headband_red"], bevel=0.03)
        _add_box("band_tail1", (hx - 0.48, 0.10, hz + 0.14 + tail_wave * 0.15), (0.34, 0.14, 0.10), P["headband_red"], rot=(0, 0.28 + tail_wave, -0.18))
        _add_box("band_tail2", (hx - 0.68, 0.16, hz + 0.02 + tail_wave * 0.24), (0.28, 0.12, 0.09), P["headband_red"], rot=(0, 0.46 + tail_wave, -0.25))
        # Rugged brown cap & angled brim sitting cleanly above headband
        _add_box("cap", (hx - 0.03, 0.0, hz + 0.34), (0.82, 0.80, 0.34), P["cap_brown"], bevel=0.14)
        _add_box("brim", (hx + 0.38, 0.0, hz + 0.24), (0.50, 0.60, 0.09), P["cap_brown"], bevel=0.03)
        # Determined brow bar over eyes
        _add_box("brow", (hx + 0.38, 0.0, hz + 0.14), (0.10, 0.56, 0.08), P["hair_brown"])
        # Undershirt V-peek + open jacket collar lapels
        _add_box("tee", (0.33, 0.0, tz + 0.10), (0.10, 0.30, 0.60), P["undershirt"])
        _add_box("collar_l", (0.31, 0.24, tz + 0.36), (0.14, 0.22, 0.16), P["cap_brown"], rot=(0.2, 0, 0.2))
        _add_box("collar_r", (0.31, -0.24, tz + 0.36), (0.14, 0.22, 0.16), P["cap_brown"], rot=(-0.2, 0, -0.2))
        # Tactical belt + brass buckle + side utility pouch
        _add_box("belt", (0.04, 0.0, tz - 0.34), (0.70, 0.90, 0.14), P["leather"])
        _add_box("buckle", (0.39, 0.0, tz - 0.34), (0.08, 0.22, 0.16), P["brass"])
        _add_box("pouch", (0.02, -0.49, tz - 0.30), (0.26, 0.16, 0.24), P["pack_olive"], bevel=0.03)
        # Diagonal leather bandolier + 3 gleaming brass shotgun shells
        _add_box("bandolier", (0.36, 0.0, tz + 0.06), (0.12, 0.80, 0.16), P["leather"], rot=(0.62, 0.0, 0.0))
        for sy in (-0.22, 0.0, 0.22):
            _add_cyl(f"shell_{sy}", (0.43, sy, tz + 0.06 + sy * 0.50), 0.075, 0.16, P["brass"], rot=(0, 1.57, 0), verts=8)
        # Olive survival backpack + rolled sleeping mat + silver canteen
        _add_box("pack", (-0.43, 0.0, tz + 0.04), (0.36, 0.62, 0.68), P["pack_olive"], bevel=0.06)
        _add_cyl("bedroll", (-0.44, 0.0, tz + 0.44), 0.14, 0.64, P["cap_brown"], rot=(1.57, 0, 0), verts=8)
        _add_cyl("canteen", (-0.36, -0.38, tz - 0.08), 0.13, 0.24, P["canteen"], verts=8)
    _build_humanoid(
        P, frame,
        skin="skin_human", shirt="jacket_tan", pants="jeans",
        eye="eye_dark", mouth=None, arm_mode="hero_stride", frames=6, extras=acc,
    )


def _build_player_roll(P, frame: int) -> None:
    _add_sphere("roll_body", (0.0, 0.0, 0.64), (1.06, 0.84, 0.84), P["jacket_tan"], segs=14)
    _add_box("roll_cap", (0.30, 0.0, 0.88), (0.62, 0.58, 0.38), P["cap_brown"], bevel=0.12)
    _add_box("roll_legs", (-0.36, 0.0, 0.44), (0.56, 0.72, 0.44), P["jeans"], bevel=0.08)
    _add_box("roll_pack", (-0.30, 0.0, 0.96), (0.36, 0.54, 0.34), P["pack_olive"], bevel=0.05)


def _build_gator(P, frame: int) -> None:
    """Swamp Alligator with tapered snout & tail, high-contrast dorsal ridges, and brow-recessed red eyes."""
    sway = 0.14 if frame == 0 else -0.14
    jaw = 0.0 if frame == 0 else 0.36
    # Tapered multi-segment tail (wide base -> slender whip tip!)
    _add_box("tail1", (-1.02, sway * 0.4, 0.30), (0.76, 0.56, 0.36), P["gator"], rot=(0, 0, sway * 0.35), bevel=0.08)
    _add_box("tail2", (-1.56, sway * 1.0, 0.25), (0.64, 0.36, 0.24), P["gator"], rot=(0, 0, sway * 0.75), bevel=0.06)
    _add_cone("tail_tip", (-2.04, sway * 1.5, 0.20), 0.16, 0.54, P["moss"], rot=(0, -1.57, sway * 1.1), verts=6)
    # Muscular ribbed torso + darker dorsal spine scutes
    _add_box("body", (-0.12, 0.0, 0.38), (1.36, 0.80, 0.48), P["gator"], bevel=0.14)
    _add_box("dorsal", (-0.14, 0.0, 0.58), (1.24, 0.46, 0.14), P["wood_dark"], bevel=0.04)
    for rx in (-0.70, -0.34, 0.02, 0.38, -1.16):
        _add_cone(f"ridge_{rx}", (rx, 0.0, 0.68 if rx > -1.0 else 0.50), 0.13, 0.24, P["tire"], verts=5)
    # Splayed clawed reptile legs
    for lx in (-0.42, 0.32):
        _add_box(f"legl_{lx}", (lx, 0.48, 0.18), (0.30, 0.32, 0.22), P["gator"], rot=(0, 0, -0.3), bevel=0.04)
        _add_box(f"legr_{lx}", (lx, -0.48, 0.18), (0.30, 0.32, 0.22), P["gator"], rot=(0, 0, 0.3), bevel=0.04)
    # Tapered skull & narrow snout (no blunt rectangle!)
    _add_box("skull", (0.62, 0.0, 0.46), (0.58, 0.66, 0.32), P["gator"], bevel=0.08)
    _add_box("snout_mid", (1.10, 0.0, 0.42 + jaw * 0.14), (0.60, 0.44, 0.20), P["gator"], rot=(0, -jaw * 0.7, 0), bevel=0.05)
    _add_box("snout_tip", (1.50, 0.0, 0.39 + jaw * 0.22), (0.34, 0.30, 0.16), P["moss"], rot=(0, -jaw * 0.7, 0), bevel=0.04)
    _add_box("lower_jaw", (1.06, 0.0, 0.23), (0.94, 0.36, 0.14), P["wood_dark"], bevel=0.04)
    for tx in (0.86, 1.12, 1.38):
        _add_cone(f"tooth_{tx}", (tx, 0.16, 0.34), 0.06, 0.14, P["spec_white"], rot=(math.pi, 0, 0), verts=5)
        _add_cone(f"toothr_{tx}", (tx, -0.16, 0.34), 0.06, 0.14, P["spec_white"], rot=(math.pi, 0, 0), verts=5)
    # Heavy overhanging dark brow ridges tucking recessed crimson eyes underneath (no + dots!)
    for side in (-1, 1):
        _add_box(f"brow_{side}", (0.68, side * 0.24, 0.63), (0.30, 0.18, 0.10), P["tire"], bevel=0.02)
        _add_box(f"eye_{side}", (0.76, side * 0.22, 0.56), (0.14, 0.12, 0.10), P["eye_red"])


def _build_scorpion(P, frame: int) -> None:
    sk = 0.14 if frame == 0 else -0.14
    _add_box("body", (0.0, 0.0, 0.36), (1.24, 0.78, 0.48), P["scorp"], bevel=0.14)
    _add_sphere("t1", (-0.68, 0.0, 0.56), (0.46, 0.36, 0.36), P["scorp"], segs=10)
    _add_sphere("t2", (-0.88, 0.0, 0.94), (0.40, 0.32, 0.32), P["scorp"], segs=10)
    _add_sphere("t3", (-0.62, 0.0, 1.28), (0.36, 0.30, 0.30), P["scorp"], segs=10)
    _add_cone("stinger", (-0.26, 0.0, 1.34), 0.14, 0.38, P["acid_glow"], rot=(0, 1.75, 0), verts=6)
    for side in (-1, 1):
        _add_box(f"arm_{side}", (0.72, side * 0.44, 0.38), (0.62, 0.22, 0.20), P["scorp"], rot=(0, 0, -side * 0.35), bevel=0.04)
        _add_box(f"claw_{side}", (1.06, side * 0.56, 0.38), (0.46, 0.34, 0.26), P["scorp"], bevel=0.07)
        for lx in (-0.30, 0.0, 0.30):
            _add_box(f"leg_{side}_{lx}", (lx + sk * side, side * 0.56, 0.22), (0.14, 0.52, 0.12), P["scorp"])


def _build_wolf(P, frame: int) -> None:
    """Infected White Sled Wolf: tall pointed ears, angular snout+jaw, bushy angled tail, separated legs."""
    stride = 0.28 if frame == 0 else -0.28
    # Lean muscular chest + narrower haunches
    _add_box("chest", (0.18, 0.0, 0.62), (0.78, 0.54, 0.50), P["wolf_fur"], bevel=0.14)
    _add_box("haunch", (-0.36, 0.0, 0.56), (0.60, 0.44, 0.42), P["wolf_fur"], bevel=0.12)
    _add_box("harness", (0.16, 0.0, 0.62), (0.16, 0.60, 0.52), P["leather"])
    # Bushy angled wolf tail!
    _add_box("tail1", (-0.78, 0.0, 0.64), (0.48, 0.24, 0.24), P["wolf_fur"], rot=(0, -0.45, 0), bevel=0.06)
    _add_cone("tail_tip", (-1.12, 0.0, 0.80), 0.18, 0.42, P["metal_mid"], rot=(0, -1.08, 0), verts=6)
    # Angular skull, dark brow, elongated muzzle & dark open lower jaw!
    _add_box("head", (0.68, 0.0, 0.82), (0.56, 0.48, 0.44), P["wolf_fur"], bevel=0.09)
    _add_box("muzzle", (1.06, 0.0, 0.78), (0.44, 0.26, 0.20), P["wolf_fur"], bevel=0.04)
    _add_box("nose", (1.28, 0.0, 0.82), (0.10, 0.14, 0.10), P["tire"])
    _add_box("jaw_dark", (1.02, 0.0, 0.65), (0.38, 0.22, 0.10), P["blood"], rot=(0, 0.18, 0))
    # Taller, sharper pointed wolf ears!
    for side in (-1, 1):
        _add_cone(f"ear_{side}", (0.58, side * 0.18, 1.18), 0.14, 0.42, P["wolf_fur"], rot=(side * 0.12, 0.10, 0), verts=5)
        _add_box(f"eye_{side}", (0.90, side * 0.18, 0.90), (0.10, 0.12, 0.09), P["eye_red"])
        # Clearer dark-paw leg separation
        _add_box(f"fl_{side}", (0.40 + stride * side, side * 0.24, 0.26), (0.16, 0.14, 0.50), P["wolf_fur"], rot=(0, -stride * 0.9, 0))
        _add_box(f"bl_{side}", (-0.42 - stride * side, side * 0.22, 0.24), (0.16, 0.14, 0.46), P["wolf_fur"], rot=(0, stride * 0.9, 0))
        _add_box(f"pf_{side}", (0.44 + stride * side, side * 0.24, 0.06), (0.20, 0.16, 0.12), P["metal_dark"])
        _add_box(f"pb_{side}", (-0.38 - stride * side, side * 0.22, 0.06), (0.20, 0.16, 0.12), P["metal_dark"])


def _build_street_dog(P, frame: int) -> None:
    stride = 0.26 if frame == 0 else -0.26
    _add_box("body", (0.0, 0.0, 0.50), (1.08, 0.44, 0.40), P["dog_fur"], bevel=0.12)
    _add_box("collar", (0.34, 0.0, 0.56), (0.14, 0.48, 0.42), P["shirt_red"])
    _add_box("tail", (-0.64, 0.0, 0.62), (0.38, 0.14, 0.14), P["dog_fur"], rot=(0, -0.55, 0))
    _add_box("head", (0.58, 0.0, 0.68), (0.46, 0.38, 0.36), P["dog_fur"], bevel=0.09)
    _add_box("snout", (0.90, 0.0, 0.62), (0.34, 0.22, 0.18), P["dog_fur"], bevel=0.04)
    _add_box("jaw", (0.86, 0.0, 0.50), (0.28, 0.18, 0.09), P["blood"], rot=(0, 0.2, 0))
    for side in (-1, 1):
        _add_cone(f"ear_{side}", (0.52, side * 0.16, 0.94), 0.10, 0.28, P["dog_fur"], verts=5)
        _add_box(f"eye_{side}", (0.76, side * 0.15, 0.74), (0.08, 0.10, 0.08), P["eye_red"])
        _add_box(f"fl_{side}", (0.34 + stride * side, side * 0.19, 0.22), (0.14, 0.12, 0.40), P["dog_fur"])
        _add_box(f"bl_{side}", (-0.34 - stride * side, side * 0.19, 0.22), (0.14, 0.12, 0.40), P["dog_fur"])


def _build_rat(P, frame: int, *, mutant: bool = False) -> None:
    sk = 0.14 if frame == 0 else -0.14
    fur = P["rat_fur"] if not mutant else P["skin_drowned"]
    _add_sphere("body", (0.0, 0.0, 0.28), (0.92, 0.50, 0.40), fur, segs=10)
    _add_sphere("head", (0.44, 0.0, 0.32), (0.42, 0.34, 0.28), fur, segs=10)
    _add_box("tail", (-0.70, sk * 0.8, 0.20), (0.78, 0.09, 0.08), P["rat_pink"], rot=(0, 0, sk * 1.4))
    for side in (-1, 1):
        _add_sphere(f"ear_{side}", (0.34, side * 0.18, 0.48), (0.18, 0.08, 0.18), P["rat_pink"], segs=8)
        _add_box(f"eye_{side}", (0.60, side * 0.12, 0.36), (0.08, 0.08, 0.08), P["acid_glow" if mutant else "eye_red"])


def _build_snake(P, frame: int, *, rattle: bool = False) -> None:
    s = 0.24 if frame == 0 else -0.24
    mat = P["rattler"] if rattle else P["moccasin"]
    if rattle:
        # Tight horizontal S-coil viper with thin forked tongue & raised pale-tan rattle tail!
        pts = ((-0.92, s * 0.7), (-0.48, -s * 1.1), (0.0, s * 1.0), (0.48, -s * 0.7))
        for idx, (px, py) in enumerate(pts):
            sc = 0.22 + (idx % 2) * 0.05
            _add_box(f"seg_{idx}", (px, py, 0.16), (0.56, sc * 2.0, 0.22), mat if idx % 2 == 0 else P["wood_dark"], bevel=0.06)
        # Raised pale-tan rattle tail on rear
        _add_cyl("rattle1", (-1.14, s * 0.65, 0.34), 0.085, 0.30, P["rattle_tan"], rot=(0.0, -0.45, 0.0), verts=8)
        _add_sphere("rattle2", (-1.22, s * 0.65, 0.50), (0.14, 0.14, 0.14), P["rattle_tan"], segs=8)
        # Flat triangular viper head + thin forked tongue
        _add_box("head", (0.86, 0.0, 0.20), (0.48, 0.42, 0.18), mat, bevel=0.05)
        _add_box("tongue_m", (1.20, 0.0, 0.18), (0.28, 0.04, 0.03), P["eye_red"])
        _add_box("tongue_l", (1.36, 0.06, 0.18), (0.14, 0.03, 0.03), P["eye_red"], rot=(0, 0, 0.42))
        _add_box("tongue_r", (1.36, -0.06, 0.18), (0.14, 0.03, 0.03), P["eye_red"], rot=(0, 0, -0.42))
        for side in (-1, 1):
            _add_box(f"eye_{side}", (0.96, side * 0.15, 0.27), (0.08, 0.08, 0.07), P["eye_red"])
    else:
        # S-curving swimming water moccasin!
        pts = ((-1.05, -s), (-0.55, s * 0.8), (-0.05, -s * 0.7), (0.45, s * 0.5))
        for idx, (px, py) in enumerate(pts):
            sc = 0.20 + idx * 0.05
            _add_sphere(f"seg_{idx}", (px, py, 0.20), (0.66, sc * 2.0, sc * 1.4), mat if idx % 2 == 0 else P["moss"], segs=8)
        _add_box("head", (0.90, 0.0, 0.26), (0.48, 0.34, 0.22), mat, bevel=0.06)
        _add_box("tongue", (1.24, 0.0, 0.22), (0.24, 0.06, 0.04), P["eye_red"])
        for side in (-1, 1):
            _add_box(f"eye_{side}", (0.98, side * 0.14, 0.32), (0.08, 0.08, 0.07), P["amber_glow"])


def _build_cinder_beetle(P, frame: int) -> None:
    sk = 0.16 if frame == 0 else -0.16
    _add_sphere("shell", (-0.04, 0.0, 0.46), (1.16, 0.92, 0.64), P["beetle_shell"], segs=12)
    _add_box("lava_seam", (-0.06, 0.0, 0.74), (0.92, 0.16, 0.14), P["lava_glow"])
    _add_box("lava_core", (-0.06, 0.0, 0.80), (0.68, 0.09, 0.08), P["lava_core"])
    _add_box("head", (0.58, 0.0, 0.38), (0.44, 0.46, 0.32), P["tire"], bevel=0.08)
    _add_cone("horn", (0.86, 0.0, 0.56), 0.10, 0.46, P["lava_glow"], rot=(0, 1.0, 0), verts=6)
    for side in (-1, 1):
        _add_box(f"crack_{side}", (-0.12, side * 0.38, 0.60), (0.56, 0.12, 0.12), P["lava_glow"], rot=(0, 0, side * 0.3))
        for lx in (-0.34, 0.02, 0.34):
            _add_box(f"leg_{side}_{lx}", (lx + sk * side, side * 0.56, 0.18), (0.12, 0.42, 0.10), P["tire"])


def _build_frost_spider(P, frame: int) -> None:
    """Flat wide top-down Frost Spider with 8 horizontally splayed arachnid legs (scorpion-like stance!)."""
    sk = 0.14 if frame == 0 else -0.14
    # Flattened wide abdomen & cephalothorax hugging the snow
    _add_box("abd", (-0.36, 0.0, 0.24), (0.76, 0.72, 0.30), P["spider_ice"], bevel=0.12)
    _add_box("glow_ab", (-0.40, 0.0, 0.39), (0.40, 0.38, 0.10), P["ice_spike"], bevel=0.04)
    _add_box("ceph", (0.28, 0.0, 0.22), (0.48, 0.50, 0.26), P["ice_armor"], bevel=0.10)
    # Small fangs + glowing cyan eyes
    for side in (-1, 1):
        _add_box(f"eye_{side}", (0.50, side * 0.14, 0.28), (0.10, 0.10, 0.08), P["ice_spike"])
        _add_box(f"fang_{side}", (0.58, side * 0.10, 0.18), (0.16, 0.07, 0.07), P["spec_white"])
        # 4 wide horizontally splayed legs per side (8 total, clearly arachnid!)
        for i, (lx, yaw) in enumerate(((-0.26, -0.68), (-0.02, -0.22), (0.20, 0.24), (0.42, 0.70))):
            w = sk * (1 if i % 2 == 0 else -1)
            _add_box(f"fem_{side}_{i}", (lx, side * 0.62, 0.24), (0.11, 0.74, 0.10), P["ice_armor"], rot=(0, 0, (yaw + w) * side))
            _add_box(f"tib_{side}_{i}", (lx + math.sin(yaw) * 0.36, side * 1.04, 0.16), (0.10, 0.52, 0.09), P["spider_ice"], rot=(0, 0, (yaw * 1.35 + w) * side))


# ---------------------------------------------------------------------------
# 8 Sector Boss Builders!
# ---------------------------------------------------------------------------

def _build_boss_wrecker(P, frame: int) -> None:
    """City Streets Boss: armored SWAT titan carrying a rusted steel car door shield & rebar concrete slab!"""
    sway = math.sin((frame % 6) * (math.tau / 6.0))
    def acc(hx, tz, hz, b):
        # Heavy angled SWAT helmet + side comms antenna + glowing amber visor strip
        _add_box("helm", (hx - 0.02, 0.0, hz + 0.20), (0.98, 1.00, 0.72), P["riot_navy"], bevel=0.12)
        _add_box("helm_crest", (hx - 0.04, 0.0, hz + 0.56), (0.76, 0.24, 0.14), P["metal_dark"], bevel=0.04)
        _add_cyl("antenna", (hx - 0.26, 0.50, hz + 0.58), 0.04, 0.56, P["metal_bright"], verts=6)
        _add_box("visor_frame", (hx + 0.43, 0.0, hz + 0.10), (0.14, 0.82, 0.30), P["tire"], bevel=0.03)
        _add_box("visor", (hx + 0.49, 0.0, hz + 0.10), (0.08, 0.68, 0.18), P["amber_glow"])
        # Armored tactical chest plate + yellow caution stripe
        _add_box("vest", (0.42, 0.0, tz + 0.04), (0.28, 0.98, 0.76), P["metal_dark"], bevel=0.06)
        _add_box("caution_chest", (0.56, 0.0, tz - 0.16), (0.06, 0.88, 0.16), P["caution_yel"])
        _add_box("sh_stripe_l", (0.14, 0.78, tz + 0.30), (0.58, 0.18, 0.13), P["caution_yel"], rot=(0.22, 0.18, 0))
        _add_box("sh_stripe_r", (0.14, -0.78, tz + 0.30), (0.58, 0.18, 0.13), P["caution_yel"], rot=(-0.22, 0.18, 0))
        # Huge rusted steel car door tower shield on LEFT side (angled slightly forward to read clearly!)
        _add_box("door", (0.74 + sway * 0.08, 0.70, tz + 0.10), (0.20, 1.12, 1.62), P["car_rust"], rot=(0, 0, -0.34), bevel=0.05)
        _add_box("door_trim", (0.74 + sway * 0.08, 0.70, tz - 0.18), (0.22, 1.16, 0.16), P["metal_dark"], rot=(0, 0, -0.34))
        _add_box("door_win", (0.80 + sway * 0.08, 0.68, tz + 0.50), (0.14, 0.78, 0.44), P["glass"], rot=(0, 0, -0.34))
        _add_box("door_crack", (0.86 + sway * 0.08, 0.60, tz + 0.52), (0.06, 0.08, 0.34), P["spec_white"], rot=(0.35, 0, -0.34))
        _add_box("door_hdl", (0.86 + sway * 0.08, 0.44, tz - 0.02), (0.08, 0.24, 0.08), P["metal_bright"], rot=(0, 0, -0.34))
        # Heavy chained concrete slab club with protruding rebar spikes on RIGHT arm!
        cx = 0.78 - sway * 0.22
        cz = tz - 0.10 - sway * 0.06
        _add_box("slab", (cx, -0.88, cz), (0.76, 0.56, 0.66), P["metal_mid"], rot=(0, sway * 0.22, 0.12), bevel=0.07)
        _add_box("slab_chip", (cx + 0.22, -0.96, cz + 0.22), (0.36, 0.28, 0.24), P["metal_dark"], rot=(0, 0.2, 0.3))
        for rx_off, ry_off in ((0.38, -0.98), (0.40, -0.78), (0.32, -0.88)):
            _add_cyl(f"rebar_{rx_off}", (cx + rx_off, ry_off, cz + 0.06), 0.045, 0.42, P["rebar_steel"], rot=(0, 1.48, 0.12), verts=6)
        _add_box("chain", (0.48 - sway * 0.10, -0.80, tz + 0.16), (0.38, 0.14, 0.14), P["tire"], rot=(0, sway * 0.25, 0))
    _build_humanoid(
        P, frame, skin="skin_zombie", shirt="riot_navy", pants="tire",
        bulky=1.44, torso_w=1.20, tall=1.22, hunch=0.18, arm_mode="wrecker",
        angular_torso=True, shoulder_pads="metal_dark", eye="amber_glow", frames=6, extras=acc,
    )


def _build_boss_specimen(P, frame: int) -> None:
    """Bio-Lab Boss: towering translucent-green bio-abomination with 3 glowing acid pustule pods!"""
    def acc(hx, tz, hz, b):
        # Torn hazmat shoulder straps
        _add_box("strap_l", (0.0, 0.44, tz + 0.08), (0.94, 0.18, 0.96), P["hazmat"], rot=(0, 0.12, 0))
        _add_box("strap_r", (0.0, -0.44, tz + 0.08), (0.94, 0.18, 0.96), P["hazmat"], rot=(0, -0.12, 0))
        # 3 pulsing yellow-green acid pustule pods across shoulders & spine!
        for k, (px, py, pz, sc) in enumerate((
            (-0.34, 0.62, tz + 0.56, 0.44),
            (-0.38, 0.0, tz + 0.72, 0.52),
            (-0.34, -0.62, tz + 0.56, 0.44),
        )):
            _add_sphere(f"pod_{k}", (px, py, pz), (sc, sc, sc * 1.1), P["acid_glow"], segs=12)
        # Extra mutated secondary mini-head on shoulder!
        _add_sphere("head2", (hx - 0.16, -0.58, hz - 0.08), (0.48, 0.46, 0.48), P["specimen_green"], segs=10)
        _add_box("eye2", (hx + 0.10, -0.58, hz - 0.04), (0.08, 0.16, 0.10), P["acid_glow"])
    _build_humanoid(
        P, frame, skin="specimen_green", shirt="specimen_green", pants="moss",
        bulky=1.48, torso_w=1.24, tall=1.20, hunch=0.22,
        eye="acid_glow", mouth="acid_glow", extras=acc,
    )


def _build_boss_bonejaw(P, frame: int) -> None:
    """Dead Bayou Boss: colossal pale-ivory albino swamp alligator with mossy cypress spikes!"""
    sway = 0.16 if frame == 0 else -0.16
    jaw = 0.0 if frame == 0 else 0.44
    _add_box("tail1", (-1.35, sway * 0.4, 0.36), (1.02, 0.72, 0.44), P["albino_gator"], rot=(0, 0, sway * 0.35), bevel=0.10)
    _add_box("tail2", (-2.12, sway * 1.1, 0.30), (0.86, 0.46, 0.30), P["albino_gator"], rot=(0, 0, sway * 0.75), bevel=0.07)
    _add_cone("tail_tip", (-2.72, sway * 1.6, 0.24), 0.20, 0.68, P["snow"], rot=(0, -1.57, sway * 1.1), verts=6)
    _add_box("body", (-0.12, 0.0, 0.48), (1.82, 1.06, 0.62), P["albino_gator"], bevel=0.16)
    for rx in (-0.88, -0.44, 0.0, 0.44, -1.48):
        _add_cone(f"ridge_{rx}", (rx, 0.0, 0.88 if rx > -1.2 else 0.62), 0.18, 0.38, P["moss"], verts=5)
    for lx in (-0.56, 0.42):
        _add_box(f"legl_{lx}", (lx, 0.64, 0.22), (0.38, 0.40, 0.28), P["albino_gator"], rot=(0, 0, -0.3), bevel=0.05)
        _add_box(f"legr_{lx}", (lx, -0.64, 0.22), (0.38, 0.40, 0.28), P["albino_gator"], rot=(0, 0, 0.3), bevel=0.05)
    _add_box("skull", (0.82, 0.0, 0.56), (0.78, 0.86, 0.40), P["albino_gator"], bevel=0.10)
    _add_box("snout", (1.50, 0.0, 0.52 + jaw * 0.20), (0.98, 0.54, 0.24), P["albino_gator"], rot=(0, -jaw * 0.7, 0), bevel=0.06)
    _add_box("lower_jaw", (1.42, 0.0, 0.26), (1.18, 0.48, 0.18), P["snow"], bevel=0.04)
    for tx in (1.10, 1.44, 1.78):
        _add_cone(f"tl_{tx}", (tx, 0.22, 0.40), 0.08, 0.19, P["spec_white"], rot=(math.pi, 0, 0), verts=5)
        _add_cone(f"tr_{tx}", (tx, -0.22, 0.40), 0.08, 0.19, P["spec_white"], rot=(math.pi, 0, 0), verts=5)
    for side in (-1, 1):
        _add_box(f"brow_{side}", (0.88, side * 0.32, 0.78), (0.36, 0.22, 0.12), P["tire"], bevel=0.02)
        _add_box(f"eye_{side}", (0.98, side * 0.30, 0.69), (0.18, 0.14, 0.12), P["eye_red"])


def _build_boss_forgemaster(P, frame: int) -> None:
    """Smeltery Boss: giant blackened-iron foundry overseer with blazing furnace chest & molten ladle!"""
    def acc(hx, tz, hz, b):
        # Blazing open furnace grate chest
        _add_box("furn", (0.52, 0.0, tz + 0.04), (0.28, 0.74, 0.72), P["lava_glow"], bevel=0.04)
        _add_box("furn_c", (0.58, 0.0, tz + 0.04), (0.18, 0.48, 0.48), P["lava_core"])
        for gy in (-0.22, 0.0, 0.22):
            _add_box(f"grate_{gy}", (0.64, gy, tz + 0.04), (0.08, 0.06, 0.76), P["tire"])
        # Twin smokestacks on back glowing orange at top!
        for sy in (-0.48, 0.48):
            _add_cyl(f"stk_{sy}", (-0.54, sy, tz + 0.78), 0.16, 0.92, P["metal_dark"], verts=10)
            _add_cyl(f"stkg_{sy}", (-0.54, sy, tz + 1.24), 0.14, 0.14, P["lava_glow"], verts=10)
        # Giant molten steel ladle club on right arm!
        _add_cyl("ladle_h", (0.64, -0.84, tz + 0.20), 0.08, 1.56, P["metal_mid"], rot=(0.1, 1.05, 0), verts=8)
        _add_sphere("ladle_cup", (1.22, -0.92, tz + 0.40), (0.48, 0.48, 0.36), P["metal_dark"], segs=12)
        _add_sphere("ladle_lava", (1.22, -0.92, tz + 0.56), (0.36, 0.36, 0.14), P["lava_core"], segs=10)
    _build_humanoid(
        P, frame, skin="skin_magma", shirt="metal_dark", pants="tire",
        bulky=1.50, torso_w=1.28, tall=1.26, hunch=0.18,
        angular_torso=True, shoulder_pads="metal_mid", eye="lava_core", mouth="lava_glow", extras=acc,
    )


def _build_boss_wendigo(P, frame: int) -> None:
    """Frost Base Boss: tall gaunt frost beast with jagged cyan ice antlers & parka scraps!"""
    def acc(hx, tz, hz, b):
        # Towering jagged cyan ice antlers (thickened & rooted into main beam so tips stay solid at 48x54!)
        for side in (-1, 1):
            _add_cone(f"ant_m_{side}", (hx - 0.08, side * 0.42, hz + 0.62), 0.17, 0.94, P["bone_antler"], rot=(side * 0.48, -0.16, 0), verts=6)
            _add_cone(f"ant_t1_{side}", (hx - 0.06, side * 0.66, hz + 0.80), 0.12, 0.56, P["bone_antler"], rot=(side * 0.84, 0.08, 0), verts=5)
            _add_cone(f"ant_t2_{side}", (hx + 0.04, side * 0.50, hz + 0.86), 0.12, 0.50, P["bone_antler"], rot=(side * 0.24, 0.30, 0), verts=5)
        # Tattered orange expedition parka scraps draped across shoulders
        _add_box("scrap_l", (0.04, 0.52, tz + 0.08), (0.58, 0.24, 0.62), P["parka_orange"], rot=(0.2, 0.1, 0))
        _add_box("scrap_r", (0.04, -0.52, tz - 0.04), (0.52, 0.22, 0.54), P["parka_orange"], rot=(-0.2, -0.1, 0))
    _build_humanoid(
        P, frame, skin="skin_ice", shirt="albino_gator", pants="riot_navy",
        bulky=1.18, torso_w=0.92, tall=1.34, lean=0.22, hunch=0.24,
        arm_mode="shamble", eye="bone_antler", mouth="mouth_dark", extras=acc,
    )


def _build_boss_deadeye(P, frame: int) -> None:
    """Dust Canyon Twin #1: lean duster-coat gunslinger with wide-brim hat, amber eyes & dual revolvers."""
    def acc(hx, tz, hz, b):
        _add_cyl("brim", (hx, 0.0, hz + 0.28), 0.76, 0.09, P["duster_coat"], verts=14)
        _add_box("crown", (hx, 0.0, hz + 0.50), (0.54, 0.52, 0.38), P["duster_coat"], bevel=0.08)
        _add_box("coat_tail", (-0.30, 0.0, tz - 0.42), (0.52, 0.78, 0.52), P["duster_coat"], rot=(0, 0.24, 0))
        for side in (-1, 1):
            _add_box(f"rev_{side}", (0.86, side * 0.56, tz + 0.10), (0.56, 0.12, 0.16), P["metal_bright"], bevel=0.02)
            _add_box(f"grp_{side}", (0.64, side * 0.56, tz - 0.02), (0.16, 0.10, 0.22), P["leather"])
    _build_humanoid(
        P, frame, skin="skin_zombie", shirt="duster_coat", pants="tire",
        bulky=1.08, torso_w=0.96, tall=1.14, arm_mode="shamble", eye="amber_glow", mouth="mouth_dark", extras=acc,
    )


def _build_boss_boomer(P, frame: int) -> None:
    """Dust Canyon Twin #2: stocky mine-helmeted prospector wearing bandolier of lit TNT sticks!"""
    def acc(hx, tz, hz, b):
        _add_box("mhelm", (hx, 0.0, hz + 0.28), (0.86, 0.84, 0.38), P["metal_mid"], bevel=0.10)
        _add_box("mlamp", (hx + 0.46, 0.0, hz + 0.30), (0.12, 0.20, 0.18), P["lava_core"])
        # Bandolier of bright red lit TNT sticks!
        for k, sy in enumerate((-0.34, -0.10, 0.14, 0.38)):
            _add_cyl(f"tnt_{k}", (0.48, sy, tz + 0.06 + k * 0.06), 0.10, 0.38, P["tnt_red"], rot=(0.45, 0, 0), verts=8)
            _add_sphere(f"spk_{k}", (0.50, sy, tz + 0.28 + k * 0.06), (0.09, 0.09, 0.09), P["lava_core"], segs=6)
    _build_humanoid(
        P, frame, skin="skin_zombie", shirt="apron_brown", pants="jeans",
        bulky=1.34, torso_w=1.14, tall=1.08, angular_torso=True, shoulder_pads="leather", eye="amber_glow", extras=acc,
    )


def _build_boss_conductor(P, frame: int) -> None:
    """Subway Finale Boss: massive cyber-mutant fused with subway cables, headlamp visor & electric coils!"""
    def acc(hx, tz, hz, b):
        # Conductor peaked cap + glowing cyan headlamp visor
        _add_box("cap", (hx, 0.0, hz + 0.30), (0.88, 0.86, 0.34), P["riot_navy"], bevel=0.06)
        _add_box("visor", (hx + 0.48, 0.0, hz + 0.10), (0.12, 0.64, 0.22), P["bone_antler"])
        # Twin crackling electric coil pylons on shoulders!
        for side in (-1, 1):
            _add_cyl(f"coil_{side}", (-0.18, side * 0.78, tz + 0.62), 0.18, 0.96, P["metal_mid"], verts=10)
            _add_sphere(f"orb_{side}", (-0.18, side * 0.78, tz + 1.12), (0.28, 0.28, 0.28), P["bone_antler"], segs=10)
            _add_box(f"cbl_{side}", (-0.34, side * 0.46, tz + 0.16), (0.18, 0.38, 0.66), P["tire"], rot=(side * 0.3, 0.1, 0))
        # Chest high-voltage core
        _add_box("core", (0.50, 0.0, tz + 0.08), (0.18, 0.46, 0.46), P["bone_antler"])
    _build_humanoid(
        P, frame, skin="skin_electro", shirt="riot_navy", pants="tire",
        bulky=1.46, torso_w=1.22, tall=1.24, hunch=0.18,
        angular_torso=True, shoulder_pads="metal_dark", eye="bone_antler", mouth="bone_antler", extras=acc,
    )


def _build_circus_cannon(P) -> None:
    # Chunky iron circus cannon on spoked red/gold wooden carriage!
    _add_box("base", (0.0, 0.0, 0.26), (1.36, 0.92, 0.32), P["shirt_red"], bevel=0.05)
    _add_cyl("barrel", (0.18, 0.0, 0.72), 0.36, 1.88, P["metal_dark"], rot=(0, 1.38, 0), verts=14)
    _add_cyl("ring1", (-0.36, 0.0, 0.62), 0.40, 0.14, P["gold"], rot=(0, 1.38, 0), verts=14)
    _add_cyl("ring2", (0.88, 0.0, 0.86), 0.42, 0.14, P["gold"], rot=(0, 1.38, 0), verts=14)
    _add_cyl("bore", (1.06, 0.0, 0.90), 0.26, 0.12, P["tire"], rot=(0, 1.38, 0), verts=12)
    for wy in (-0.54, 0.54):
        _add_cyl(f"wheel_{wy}", (-0.12, wy, 0.34), 0.36, 0.14, P["wood_mid"], rot=(1.57, 0, 0), verts=12)
        _add_cyl(f"hub_{wy}", (-0.12, wy + (0.06 if wy > 0 else -0.06), 0.34), 0.12, 0.10, P["gold"], rot=(1.57, 0, 0), verts=8)


# ---------------------------------------------------------------------------
# 3D Hero Prop Builders (kept at 48-52 deg top-down!)
# ---------------------------------------------------------------------------

def _build_car(P, mat_key: str, flipped: bool = False) -> None:
    if flipped:
        _add_box("chassis", (0.0, 0.0, 0.36), (2.75, 1.38, 0.50), P["metal_dark"], bevel=0.05)
        _add_cyl("axle1", (-0.82, 0.0, 0.62), 0.08, 1.48, P["metal_mid"], rot=(1.57, 0, 0), verts=8)
        _add_cyl("axle2", (0.82, 0.0, 0.62), 0.08, 1.48, P["metal_mid"], rot=(1.57, 0, 0), verts=8)
        _add_cyl("shaft", (0.0, 0.0, 0.62), 0.07, 1.65, P["metal_mid"], rot=(0, 1.57, 0), verts=8)
        _add_box("muffler", (-0.28, 0.26, 0.64), (0.52, 0.24, 0.18), P["apron_brown"])
        for wx in (-0.82, 0.82):
            for wy in (-0.72, 0.72):
                _add_cyl(f"w_{wx}_{wy}", (wx, wy, 0.62), 0.28, 0.22, P["tire"], rot=(1.57, 0, 0), verts=10)
        return
    # 3/4 car body with side doors, door handles, window pillars, rust & wheel wells
    body = P[mat_key]
    _add_box("lower", (0.0, 0.0, 0.44), (2.92, 1.48, 0.58), body, bevel=0.07)
    _add_box("hood_slope", (0.98, 0.0, 0.56), (0.86, 1.38, 0.36), body, bevel=0.06)
    _add_box("cab", (-0.12, 0.0, 0.90), (1.42, 1.28, 0.58), P["glass"], bevel=0.05)
    _add_box("roof", (-0.14, 0.0, 1.18), (1.02, 1.32, 0.15), body, bevel=0.04)
    # Side window pillars & door seams/handles clearly visible at 38 deg!
    for py in (-0.65, 0.65):
        _add_box(f"pillar_{py}", (-0.12, py, 0.92), (0.14, 0.08, 0.50), body)
        _add_box(f"seam_{py}", (-0.12, py + (0.09 if py > 0 else -0.09), 0.46), (0.06, 0.04, 0.48), P["tire"])
        _add_box(f"hdl1_{py}", (0.12, py + (0.10 if py > 0 else -0.10), 0.56), (0.18, 0.05, 0.06), P["metal_bright"])
        _add_box(f"hdl2_{py}", (-0.42, py + (0.10 if py > 0 else -0.10), 0.56), (0.18, 0.05, 0.06), P["metal_bright"])
    # Rust patches along hood & fender
    _add_box("rust1", (0.76, -0.44, 0.68), (0.48, 0.40, 0.12), P["apron_brown"])
    _add_box("rust2", (-0.84, 0.34, 0.72), (0.44, 0.36, 0.12), P["apron_brown"])
    _add_box("bump_f", (1.48, 0.0, 0.26), (0.16, 1.50, 0.20), P["metal_mid"], bevel=0.03)
    _add_box("bump_b", (-1.48, 0.0, 0.26), (0.16, 1.50, 0.20), P["metal_mid"], bevel=0.03)
    _add_box("grille", (1.46, 0.0, 0.46), (0.08, 0.74, 0.22), P["tire"])
    for wy in (-0.48, 0.48):
        _add_box(f"hl_{wy}", (1.45, wy, 0.48), (0.08, 0.26, 0.16), P["amber_glow"])
        _add_box(f"tl_{wy}", (-1.45, wy, 0.48), (0.08, 0.26, 0.16), P["eye_red"])
    for wx in (-0.88, 0.88):
        for wy in (-0.72, 0.72):
            _add_cyl(f"w_{wx}_{wy}", (wx, wy, 0.28), 0.30, 0.22, P["tire"], rot=(1.57, 0, 0), verts=12)
            _add_cyl(f"hub_{wx}_{wy}", (wx, wy + (0.09 if wy > 0 else -0.09), 0.28), 0.13, 0.08, P["metal_mid"], rot=(1.57, 0, 0), verts=8)


def _build_pickup(P) -> None:
    b = P["car_rust"]
    _add_box("bed", (-0.70, 0.0, 0.48), (1.48, 1.42, 0.58), b, bevel=0.05)
    _add_box("bed_in", (-0.70, 0.0, 0.70), (1.28, 1.16, 0.24), P["leather"])
    _add_box("hood", (0.86, 0.0, 0.52), (1.10, 1.34, 0.62), b, bevel=0.05)
    _add_box("cab", (0.18, 0.0, 0.96), (0.96, 1.30, 0.72), P["glass"], bevel=0.04)
    _add_box("roof", (0.16, 0.0, 1.32), (0.92, 1.36, 0.16), b, bevel=0.03)
    _add_box("grille", (1.42, 0.0, 0.44), (0.12, 1.10, 0.34), P["metal_mid"])
    for wx in (-0.82, 0.92):
        for wy in (-0.72, 0.72):
            _add_cyl(f"w_{wx}_{wy}", (wx, wy, 0.30), 0.32, 0.24, P["tire"], rot=(1.57, 0, 0), verts=10)


def _build_barrel(P, mat_key: str, tipped: bool = False, flame_band: bool = False) -> None:
    rot = (0.0, 1.57, 0.15) if tipped else (0.0, 0.0, 0.0)
    loc = (0.0, 0.0, 0.46) if tipped else (0.0, 0.0, 0.62)
    _add_cyl("barrel", loc, 0.44, 1.18, P[mat_key], rot=rot, verts=14)
    for off in (-0.28, 0.28):
        rl = (off, 0.0, 0.46) if tipped else (0.0, 0.0, 0.62 + off)
        _add_cyl(f"rib_{off}", rl, 0.465, 0.08, P["gold" if flame_band else "metal_dark"], rot=rot, verts=14)
    if flame_band:
        _add_cyl("valve", (0.0, 0.0, 1.28), 0.14, 0.18, P["metal_mid"], verts=10)


def _build_crate(P) -> None:
    _add_box("crate", (0.0, 0.0, 0.50), (1.02, 1.02, 1.00), P["wood_mid"], bevel=0.04)
    _add_box("trim_t", (0.0, 0.0, 0.98), (1.08, 1.08, 0.10), P["wood_dark"])
    _add_box("brace", (0.0, -0.52, 0.50), (1.28, 0.08, 0.14), P["wood_dark"], rot=(0.0, 0.78, 0.0))


def _build_cargo(P, mat_key: str) -> None:
    _add_box("box", (0.0, 0.0, 0.72), (2.55, 1.32, 1.36), P[mat_key], bevel=0.04)
    for rx in (-0.95, -0.55, -0.15, 0.25, 0.65, 1.05):
        _add_box(f"rib_{rx}", (rx, 0.0, 0.72), (0.14, 1.38, 1.32), P[mat_key])
    _add_box("snow_cap", (0.0, 0.0, 1.44), (2.58, 1.34, 0.18), P["snow"], bevel=0.04)


def _build_furnace(P) -> None:
    _add_cyl("body", (0.0, 0.0, 0.90), 0.88, 1.72, P["metal_dark"], verts=12)
    _add_cyl("rim", (0.0, 0.0, 1.56), 0.96, 0.24, P["metal_mid"], verts=12)
    _add_sphere("mouth", (0.0, -0.78, 0.62), (0.96, 0.42, 0.76), P["lava_glow"], segs=12)


def _build_radar(P) -> None:
    _add_cyl("mast", (0.0, 0.0, 0.52), 0.22, 1.04, P["metal_dark"], verts=10)
    _add_cyl("dish", (0.0, 0.0, 1.18), 0.92, 0.24, P["metal_mid"], rot=(-0.62, 0.0, 0.0), verts=16)
    _add_cyl("feed", (0.0, -0.45, 1.55), 0.10, 0.78, P["metal_dark"], rot=(0.62, 0.0, 0.0), verts=8)


def _build_cypress(P) -> None:
    _add_cyl("trunk", (0.0, 0.0, 0.72), 0.34, 1.44, P["wood_dark"], verts=10)
    _add_sphere("c1", (0.0, 0.0, 1.60), (1.85, 1.55, 0.98), P["moss"], segs=14)
    _add_sphere("c2", (-0.42, 0.26, 1.88), (1.15, 1.02, 0.74), P["cactus"], segs=12)
    _add_sphere("c3", (0.48, -0.22, 1.82), (1.10, 0.98, 0.70), P["moss"], segs=12)


def _build_rowboat(P) -> None:
    _add_sphere("hull", (0.0, 0.0, 0.28), (2.25, 0.98, 0.50), P["wood_mid"], segs=14)
    _add_sphere("in", (0.0, 0.0, 0.44), (1.82, 0.72, 0.32), P["wood_dark"], segs=12)
    for bx in (-0.36, 0.38):
        _add_box(f"seat_{bx}", (bx, 0.0, 0.48), (0.20, 0.80, 0.10), P["jacket_tan"])


def _build_booth(P) -> None:
    _add_box("base", (0.0, 0.0, 0.76), (1.28, 1.18, 1.52), P["wood_mid"])
    _add_box("win", (0.0, -0.58, 0.98), (0.86, 0.10, 0.66), P["tire"])
    _add_box("sign", (0.0, -0.60, 1.38), (0.98, 0.10, 0.24), P["gold"])
    _add_cone("roof", (0.0, 0.0, 1.82), 1.02, 0.62, P["shirt_red"], verts=4, rot=(0, 0, 0.785))


def _build_popcorn(P) -> None:
    _add_box("base", (0.0, 0.0, 0.44), (0.98, 0.82, 0.68), P["shirt_red"])
    _add_box("glass", (0.0, 0.0, 0.98), (0.92, 0.78, 0.56), P["eye_pale"])
    _add_box("roof", (0.0, 0.0, 1.32), (1.06, 0.90, 0.16), P["gold"])
    for wx in (-0.52, 0.52):
        _add_cyl(f"w_{wx}", (wx, 0.0, 0.24), 0.26, 0.14, P["tire"], rot=(1.57, 0, 0), verts=10)


# ---------------------------------------------------------------------------
# Full Batch Export
# ---------------------------------------------------------------------------

def _build_shambler(P, frame: int) -> None:
    """Shambler zombie with jagged hair tuft, deep brows, open roaring jaw, swaying red tie & bloodstain."""
    tie_sway = math.sin((frame % 6) * (math.tau / 6.0)) * 0.22
    def acc(hx, tz, hz, b):
        # Asymmetric matted brown hair tuft
        _add_box("hair", (hx - 0.10, 0.0, hz + 0.31), (0.68, 0.76, 0.22), P["hair_brown"], bevel=0.06)
        _add_box("hair_tuft", (hx - 0.18, 0.24, hz + 0.42), (0.34, 0.28, 0.16), P["hair_dark"], rot=(0.15, -0.2, 0.3))
        # Deep shadowed brow + open roaring jaw + blood drip
        _add_box("brow", (hx + 0.32, 0.0, hz + 0.20), (0.18, 0.64, 0.10), P["brow_shadow"])
        _add_box("jaw_cut", (hx + 0.32, 0.0, hz - 0.20), (0.20, 0.42, 0.18), P["mouth_dark"])
        _add_box("blood_chin", (hx + 0.37, 0.06, hz - 0.32), (0.08, 0.14, 0.16), P["blood"])
        # Tattered crimson office tie swaying as it shambles + bloodied chest
        _add_box("collar", (0.32, 0.0, tz + 0.34), (0.14, 0.56, 0.14), P["undershirt"])
        _add_box("tie", (0.38, 0.0, tz + 0.08), (0.10, 0.18, 0.52), P["headband_red"], rot=(tie_sway, -0.06, 0))
        _add_box("blood_stain", (0.34, 0.18, tz - 0.06), (0.10, 0.36, 0.32), P["blood"])
    _build_humanoid(
        P, frame, skin="skin_zombie", shirt="shirt_grey", pants="jeans",
        lean=0.14, hunch=0.10, arm_mode="shamble", eye="acid_glow", frames=6, extras=acc,
    )


def main() -> None:
    # Optional `--only player,shambler,boss_wrecker` flag for fast targeted test upgrades!
    only_set: set[str] | None = None
    if "--" in sys.argv:
        extra_args = sys.argv[sys.argv.index("--") + 1 :]
        if "--only" in extra_args:
            idx = extra_args.index("--only")
            if idx + 1 < len(extra_args):
                only_set = {x.strip().lower() for x in extra_args[idx + 1].split(",") if x.strip()}

    print(f"[DEAD SECTOR] Blender {bpy.app.version_string} — rendering 3/4 pixel-art assets to {OUT_DIR}" + (f" (only={sorted(only_set)})" if only_set else ""))
    scene = reset_scene()
    P = _init_palette()

    # Check for --chars / --creatures
    chars_only = False
    creatures_only = False
    if "--" in sys.argv:
        extra_args = sys.argv[sys.argv.index("--") + 1 :]
        if "--chars" in extra_args:
            chars_only = True
        if "--creatures" in extra_args:
            creatures_only = True

    if creatures_only:
        aim_camera(scene, ortho_scale=3.60, target_z=0.48, tilt_deg=38.0, yaw_deg=18.0)
        render_strip(scene, "gator_strip", 48, 26, 4, lambda f: _build_gator(P, f % 2), emit_glow=True, emit_normal=True)
        aim_camera(scene, ortho_scale=2.80, target_z=0.60, tilt_deg=36.0, yaw_deg=22.0)
        render_strip(scene, "scorpion_strip", 38, 26, 4, lambda f: _build_scorpion(P, f % 2), emit_glow=True, emit_normal=True)
        render_strip(scene, "wolf_strip", 36, 24, 4, lambda f: _build_wolf(P, f % 2), emit_normal=True)
        aim_camera(scene, ortho_scale=2.70, target_z=0.52, tilt_deg=34.0, yaw_deg=24.0)
        render_strip(scene, "street_dog_strip", 32, 24, 4, lambda f: _build_street_dog(P, f % 2), emit_normal=True)
        aim_camera(scene, ortho_scale=2.05, target_z=0.30, tilt_deg=38.0, yaw_deg=20.0)
        render_strip(scene, "lab_rat_strip", 20, 16, 4, lambda f: _build_rat(P, f % 2, mutant=True), emit_glow=True, emit_normal=True)
        render_strip(scene, "sewer_rat_strip", 20, 16, 4, lambda f: _build_rat(P, f % 2, mutant=False), emit_normal=True)
        aim_camera(scene, ortho_scale=2.95, target_z=0.32, tilt_deg=42.0, yaw_deg=18.0)
        render_strip(scene, "moccasin_strip", 34, 18, 4, lambda f: _build_snake(P, f % 2, rattle=False), emit_normal=True)
        aim_camera(scene, ortho_scale=2.85, target_z=0.28, tilt_deg=42.0, yaw_deg=18.0)
        render_strip(scene, "rattlesnake_strip", 30, 22, 4, lambda f: _build_snake(P, f % 2, rattle=True), emit_glow=True, emit_normal=True)
        aim_camera(scene, ortho_scale=2.45, target_z=0.46, tilt_deg=38.0, yaw_deg=22.0)
        render_strip(scene, "cinder_beetle_strip", 28, 22, 4, lambda f: _build_cinder_beetle(P, f % 2), emit_glow=True, emit_normal=True)
        aim_camera(scene, ortho_scale=3.05, target_z=0.28, tilt_deg=46.0, yaw_deg=18.0)
        render_strip(scene, "frost_spider_strip", 30, 24, 4, lambda f: _build_frost_spider(P, f % 2), emit_glow=True, emit_normal=True)
        print("[DEAD SECTOR] Finished exporting ALL 10 upgraded 3/4 creatures, glows & normal maps!")
        return

    if only_set is not None:
        if "player" in only_set:
            aim_camera(scene, ortho_scale=2.85, target_z=1.08, tilt_deg=24.0, yaw_deg=38.0)
            render_strip(scene, "player_strip", 32, 36, 6, lambda f: _build_player(P, f), emit_normal=True)
            aim_camera(scene, ortho_scale=2.85, target_z=1.08, tilt_deg=24.0, yaw_deg=-38.0)
            render_strip(scene, "player_back_strip", 32, 36, 6, lambda f: _build_player(P, f), emit_normal=True)
            aim_camera(scene, ortho_scale=2.85, target_z=1.08, tilt_deg=24.0, yaw_deg=38.0)
            render_strip(scene, "player_roll", 32, 36, 1, lambda f: _build_player_roll(P, f), emit_normal=True)
        if "shambler" in only_set:
            aim_camera(scene, ortho_scale=2.95, target_z=1.08, tilt_deg=24.0, yaw_deg=38.0)
            render_strip(scene, "shambler_strip", 32, 36, 6, lambda f: _build_shambler(P, f), emit_normal=True)
        if "boss_wrecker" in only_set:
            aim_camera(scene, ortho_scale=3.65, target_z=1.32, tilt_deg=24.0, yaw_deg=34.0)
            render_strip(scene, "boss_wrecker_strip", 48, 54, 6, lambda f: _build_boss_wrecker(P, f), emit_glow=True, emit_normal=True)
        if "boss_wendigo" in only_set:
            aim_camera(scene, ortho_scale=3.95, target_z=1.54, tilt_deg=24.0, yaw_deg=34.0)
            render_strip(scene, "boss_wendigo_strip", 48, 54, 6, lambda f: _build_boss_wendigo(P, f), emit_glow=True, emit_normal=True)
        print("[DEAD SECTOR] Targeted test upgrade complete!")
        return

    # --- Player (front-3/4 AND dedicated back-3/4 strips + normal maps!) ---
    aim_camera(scene, ortho_scale=2.85, target_z=1.08, tilt_deg=24.0, yaw_deg=38.0)
    render_strip(scene, "player_strip", 32, 36, 6, lambda f: _build_player(P, f), emit_normal=True)
    aim_camera(scene, ortho_scale=2.85, target_z=1.08, tilt_deg=24.0, yaw_deg=-38.0)
    render_strip(scene, "player_back_strip", 32, 36, 6, lambda f: _build_player(P, f), emit_normal=True)
    aim_camera(scene, ortho_scale=2.85, target_z=1.08, tilt_deg=24.0, yaw_deg=38.0)
    render_strip(scene, "player_roll", 32, 36, 1, lambda f: _build_player_roll(P, f), emit_normal=True)

    # --- Standard Humanoids (32x36, front-3/4 yaw=38, tilt=24, 6-frame stride + normal maps!) ---
    aim_camera(scene, ortho_scale=2.95, target_z=1.08, tilt_deg=24.0, yaw_deg=38.0)
    render_strip(scene, "shambler_strip", 32, 36, 6, lambda f: _build_shambler(P, f), emit_normal=True)
    render_strip(scene, "runner_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_zombie", shirt="shirt_red", pants="metal_dark",
        torso_w=0.84, torso_d=0.86, lean=0.30, hunch=0.14, arm_mode="sprint", eye="gold",
        extras=lambda hx, tz, hz, b: (
            _add_box("hair", (hx - 0.08, 0.0, hz + 0.28), (0.66, 0.68, 0.20), P["hair_dark"], bevel=0.05),
            _add_box("brow", (hx + 0.28, 0.0, hz + 0.18), (0.16, 0.56, 0.09), P["brow_shadow"]),
        ),
    ), emit_normal=True)
    render_strip(scene, "hazmat_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="hazmat", shirt="hazmat", pants="hazmat", boots="metal_dark",
        eye="cyan_glow", mouth=None, angular_torso=True, bulky=1.06,
        extras=lambda hx, tz, hz, b: (
            _add_box("hood", (hx - 0.02, 0.0, hz + 0.06), (0.90, 0.90, 0.88), P["hazmat"], bevel=0.18),
            _add_box("vframe", (hx + 0.42, 0.0, hz + 0.06), (0.14, 0.64, 0.40), P["metal_dark"], bevel=0.04),
            _add_box("visor", (hx + 0.47, 0.0, hz + 0.08), (0.08, 0.50, 0.24), P["cyan_glow"]),
            _add_box("spec", (hx + 0.49, -0.14, hz + 0.14), (0.04, 0.18, 0.06), P["spec_white"]),
            _add_cyl("airtank", (-0.42, 0.0, tz + 0.08), 0.22, 0.62, P["metal_mid"], verts=10),
        ),
    ), emit_glow=True, emit_normal=True)
    render_strip(scene, "lab_runner_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_drowned", shirt="shirt_white", pants="riot_navy",
        torso_w=0.82, torso_d=0.84, lean=0.32, hunch=0.16, arm_mode="sprint", eye="eye_red",
        extras=lambda hx, tz, hz, b: (
            _add_box("coat_tail", (-0.28, 0.0, tz - 0.36), (0.48, 0.72, 0.40), P["shirt_white"], rot=(0, 0.28, 0), bevel=0.06),
            _add_box("stain", (0.30, 0.10, tz + 0.04), (0.10, 0.28, 0.26), P["blood"]),
        ),
    ), emit_normal=True)
    render_strip(scene, "drowned_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_drowned", shirt="gator", pants="riot_navy", arm_mode="shamble", hunch=0.10,
        extras=lambda hx, tz, hz, b: (
            _add_box("seaweed_cap", (hx - 0.08, 0.06, hz + 0.29), (0.68, 0.72, 0.22), P["moss"], bevel=0.06),
            _add_box("algae_hang", (hx + 0.16, -0.32, hz + 0.10), (0.20, 0.16, 0.34), P["moss"]),
            _add_box("brow", (hx + 0.30, 0.0, hz + 0.20), (0.18, 0.58, 0.10), P["brow_shadow"]),
            _add_box("jaw_cut", (hx + 0.30, 0.0, hz - 0.22), (0.20, 0.40, 0.16), P["mouth_dark"]),
        ),
    ), emit_normal=True)
    render_strip(scene, "parka_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_ice", shirt="parka_orange", pants="riot_navy", bulky=1.08, mouth=None,
        extras=lambda hx, tz, hz, b: (
            _add_box("hood_shell", (hx - 0.14, 0.0, hz + 0.08), (0.86, 0.94, 0.92), P["parka_orange"], bevel=0.16),
            _add_box("fur_rim", (hx + 0.18, 0.0, hz + 0.06), (0.48, 0.92, 0.84), P["snow"], bevel=0.10),
            _add_box("gframe", (hx + 0.42, 0.0, hz + 0.10), (0.14, 0.58, 0.26), P["metal_dark"]),
            _add_box("goggles", (hx + 0.47, 0.0, hz + 0.10), (0.06, 0.46, 0.15), P["cyan_glow"]),
            _add_box("scarf", (hx + 0.28, 0.0, hz - 0.22), (0.34, 0.64, 0.20), P["riot_navy"], bevel=0.04),
        ),
    ), emit_glow=True, emit_normal=True)
    render_strip(scene, "clown_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_clown", shirt="shirt_white", pants="jeans", boots="shirt_red", eye="eye_red",
        extras=lambda hx, tz, hz, b: (
            _add_sphere("nose", (hx + 0.44, 0.0, hz - 0.02), (0.24, 0.24, 0.24), P["shirt_red"], segs=10),
            _add_sphere("tuft_l", (hx - 0.06, 0.44, hz + 0.18), (0.38, 0.36, 0.36), P["shirt_red"], segs=10),
            _add_sphere("tuft_r", (hx - 0.06, -0.44, hz + 0.18), (0.38, 0.36, 0.36), P["shirt_red"], segs=10),
            _add_box("ruffle", (hx + 0.06, 0.0, tz + 0.34), (0.64, 0.86, 0.16), P["shirt_red"], bevel=0.05),
            _add_sphere("btn1", (hx + 0.34, 0.0, tz + 0.08), (0.14, 0.14, 0.14), P["balloon_blu"], segs=8),
            _add_sphere("btn2", (hx + 0.34, 0.0, tz - 0.14), (0.14, 0.14, 0.14), P["gold"], segs=8),
        ),
    ), emit_normal=True)
    aim_camera(scene, ortho_scale=3.15, target_z=1.12, tilt_deg=24.0, yaw_deg=38.0)
    render_strip(scene, "outlaw_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_zombie", shirt="jacket_tan", pants="jeans",
        extras=lambda hx, tz, hz, b: (
            _add_cyl("brim", (hx, 0.0, hz + 0.26), 0.62, 0.09, P["cap_brown"], verts=14),
            _add_box("crown", (hx, 0.0, hz + 0.48), (0.52, 0.50, 0.36), P["cap_brown"], bevel=0.08),
            _add_box("band", (hx, 0.0, hz + 0.32), (0.55, 0.53, 0.09), P["leather"]),
            _add_box("bandana", (hx + 0.22, 0.0, hz - 0.20), (0.48, 0.64, 0.28), P["shirt_red"], bevel=0.05),
        ),
    ), emit_normal=True)
    aim_camera(scene, ortho_scale=2.95, target_z=1.08, tilt_deg=24.0, yaw_deg=38.0)
    render_strip(scene, "commuter_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_drowned", shirt="suit_dark", pants="metal_dark",
        extras=lambda hx, tz, hz, b: (
            _add_box("hair", (hx - 0.08, 0.0, hz + 0.28), (0.70, 0.72, 0.20), P["hair_dark"], bevel=0.05),
            _add_box("part", (hx - 0.04, 0.16, hz + 0.34), (0.48, 0.14, 0.08), P["hair_brown"]),
            _add_box("brow", (hx + 0.30, 0.0, hz + 0.20), (0.16, 0.58, 0.09), P["brow_shadow"]),
            _add_box("jaw_cut", (hx + 0.30, 0.0, hz - 0.20), (0.18, 0.36, 0.14), P["mouth_dark"]),
            _add_box("collar_v", (0.32, 0.0, tz + 0.20), (0.12, 0.34, 0.30), P["shirt_white"]),
            _add_box("tie", (0.37, 0.0, tz + 0.00), (0.10, 0.15, 0.54), P["shirt_red"]),
            _add_box("case", (0.04, -0.62, tz - 0.30), (0.48, 0.18, 0.38), P["leather"], bevel=0.04),
        ),
    ), emit_normal=True)
    render_strip(scene, "sewer_zombie_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_bog", shirt="gator", pants="wood_dark", lean=0.18, hunch=0.16, eye="acid_glow",
    ), emit_glow=True, emit_normal=True)

    # Armored Enemies (sharper geometric helmets & high-contrast specular bands!)
    for masked, suffix in ((True, "_strip"), (False, "_unmasked")):
        def make_welder(f, m=masked):
            def acc(hx, tz, hz, b):
                _add_box("apron", (0.32, 0.0, tz - 0.08), (0.14, 0.62, 0.72), P["leather"])
                if m:
                    _add_box("mask", (hx + 0.12, 0.0, hz + 0.08), (0.76, 0.80, 0.80), P["metal_dark"], bevel=0.05)
                    _add_box("mask_edge", (hx + 0.44, 0.0, hz + 0.36), (0.20, 0.78, 0.14), P["metal_mid"])
                    _add_box("visor", (hx + 0.51, 0.0, hz + 0.08), (0.08, 0.54, 0.18), P["amber_glow"])
                    _add_box("spec", (hx + 0.48, -0.18, hz + 0.30), (0.10, 0.24, 0.08), P["spec_white"])
            _build_humanoid(P, f, skin="skin_zombie", shirt="apron_brown", pants="metal_dark", angular_torso=True, mouth=None if m else "mouth_dark", extras=acc)
        render_strip(scene, f"welder{suffix}", 32, 36, 6 if masked else 1, make_welder, emit_glow=masked, emit_normal=True)

        def make_miner(f, m=masked):
            def acc(hx, tz, hz, b):
                if m:
                    _add_box("hat", (hx, 0.0, hz + 0.28), (0.82, 0.80, 0.36), P["hazmat"], bevel=0.10)
                    _add_box("hat_brim", (hx + 0.10, 0.0, hz + 0.14), (0.98, 0.88, 0.10), P["hazmat"])
                    _add_box("lamp_b", (hx + 0.42, 0.0, hz + 0.30), (0.16, 0.26, 0.22), P["metal_dark"])
                    _add_box("lamp", (hx + 0.50, 0.0, hz + 0.30), (0.06, 0.18, 0.14), P["eye_pale"])
                _add_cyl("pick_h", (0.52, -0.60, tz + 0.05), 0.05, 1.05, P["wood_mid"], rot=(0.2, 0.55, 0), verts=6)
                _add_box("pick_hd", (0.78, -0.62, tz + 0.44), (0.56, 0.14, 0.14), P["metal_bright"], rot=(0, 0.35, 0))
            _build_humanoid(P, f, skin="skin_zombie", shirt="shirt_grey", pants="jeans", extras=acc)
        render_strip(scene, f"miner{suffix}", 32, 36, 6 if masked else 1, make_miner, emit_glow=masked, emit_normal=True)

        def make_riot(f, m=masked):
            def acc(hx, tz, hz, b):
                _add_box("vest", (0.34, 0.0, tz + 0.04), (0.18, 0.78, 0.62), P["metal_dark"], bevel=0.05)
                if m:
                    _add_box("helm", (hx - 0.02, 0.0, hz + 0.14), (0.86, 0.88, 0.72), P["tire"], bevel=0.14)
                    _add_box("helm_lip", (hx + 0.30, 0.0, hz + 0.34), (0.34, 0.80, 0.14), P["metal_dark"], bevel=0.03)
                    _add_box("helm_hi", (hx - 0.02, 0.0, hz + 0.44), (0.52, 0.64, 0.08), P["metal_mid"])
                    _add_box("v_recess", (hx + 0.35, 0.0, hz + 0.08), (0.14, 0.66, 0.28), P["eye_dark"])
                    _add_box("visor", (hx + 0.40, 0.0, hz + 0.08), (0.06, 0.54, 0.18), P["cyan_glow"])
                    _add_box("chin", (hx + 0.30, 0.0, hz - 0.18), (0.28, 0.64, 0.18), P["metal_dark"], bevel=0.04)
            _build_humanoid(P, f, skin="skin_zombie", shirt="riot_navy", pants="metal_dark", angular_torso=True, shoulder_pads="metal_dark", mouth=None if m else "mouth_dark", extras=acc)
        render_strip(scene, f"riot_cop{suffix}", 32, 36, 6 if masked else 1, make_riot, emit_glow=masked, emit_normal=True)

    # Low Scrap Crawler
    aim_camera(scene, ortho_scale=2.85, target_z=0.78, tilt_deg=28.0, yaw_deg=38.0)
    render_strip(scene, "crawler_strip", 32, 26, 6, lambda f: _build_humanoid(
        P, f, skin="skin_zombie", shirt="apron_brown", pants="metal_dark",
        tall=0.64, lean=0.40, hunch=0.22, eye="gold", arm_mode="sprint",
    ), emit_normal=True)

    # Bog & Bloated Toxic Brutes
    aim_camera(scene, ortho_scale=3.20, target_z=1.14, tilt_deg=24.0, yaw_deg=36.0)
    render_strip(scene, "bog_strip", 34, 38, 6, lambda f: _build_humanoid(
        P, f, skin="skin_bog", shirt="moss", pants="wood_dark", bulky=1.22, shoulder_pads="moss", eye="gold",
    ), emit_normal=True)
    aim_camera(scene, ortho_scale=3.30, target_z=1.14, tilt_deg=24.0, yaw_deg=36.0)
    render_strip(scene, "bloated_strip", 38, 40, 6, lambda f: _build_humanoid(
        P, f, skin="skin_toxic", shirt="skin_toxic", pants="metal_dark", bulky=1.36, torso_w=1.16, torso_d=1.22, tall=1.06, eye="acid_glow",
        extras=lambda hx, tz, hz, b: [
            _add_sphere(f"boil_{k}", (0.58, (k - 1) * 0.40, tz + (0.14 if k == 1 else -0.06)), (0.38, 0.34, 0.34), P["acid_glow"], segs=10)
            for k in range(3)
        ],
    ), emit_glow=True, emit_normal=True)

    # Balloon Runner: 2x BIGGER balloons floated HIGH above head with visible taut strings!
    aim_camera(scene, ortho_scale=4.35, target_z=1.74, tilt_deg=24.0, yaw_deg=36.0)
    render_strip(scene, "balloon_runner_strip", 34, 50, 6, lambda f: _build_humanoid(
        P, f, skin="skin_zombie", shirt="jacket_tan", pants="metal_dark",
        torso_w=0.84, torso_d=0.86, lean=0.28, arm_mode="raised_r",
        extras=lambda hx, tz, hz, b: (
            _add_segment("str1", (hx + 0.24, -0.58, tz + 0.78), (-0.28, 0.42, hz + 1.56), 0.032, P["string_light"]),
            _add_segment("str2", (hx + 0.24, -0.58, tz + 0.78), (0.34, -0.18, hz + 1.72), 0.032, P["string_light"]),
            _add_segment("str3", (hx + 0.24, -0.58, tz + 0.78), (-0.02, -0.68, hz + 1.48), 0.032, P["string_light"]),
            _add_sphere("b1", (-0.30, 0.44, hz + 1.78), (0.86, 0.86, 0.96), P["balloon_red"], segs=14),
            _add_sphere("b2", (0.36, -0.18, hz + 1.94), (0.84, 0.84, 0.94), P["balloon_yel"], segs=14),
            _add_sphere("b3", (-0.02, -0.72, hz + 1.66), (0.78, 0.78, 0.88), P["balloon_blu"], segs=14),
        ),
    ), emit_normal=True)

    # Juggernaut: dark volcanic charcoal + bold glowing magma fissures across back, shoulders, forearms & chest!
    aim_camera(scene, ortho_scale=3.75, target_z=1.24, tilt_deg=24.0, yaw_deg=35.0)
    render_strip(scene, "juggernaut_strip", 42, 44, 6, lambda f: _build_humanoid(
        P, f, skin="skin_magma", shirt="skin_magma", pants="tire",
        bulky=1.42, torso_w=1.18, tall=1.18, hunch=0.22,
        angular_torso=True, shoulder_pads="metal_dark", eye="lava_core", mouth="lava_glow",
        extras=lambda hx, tz, hz, b: (
            _add_box("fis1", (0.54, -0.18, tz + 0.18), (0.14, 0.14, 0.52), P["lava_glow"], rot=(0.68, 0.08, 0)),
            _add_box("fis1c", (0.57, -0.18, tz + 0.18), (0.09, 0.08, 0.36), P["lava_core"], rot=(0.68, 0.08, 0)),
            _add_box("fis2", (0.54, 0.22, tz - 0.10), (0.14, 0.14, 0.48), P["lava_glow"], rot=(-0.72, 0.08, 0)),
            _add_box("fis2c", (0.57, 0.22, tz - 0.10), (0.09, 0.08, 0.30), P["lava_core"], rot=(-0.72, 0.08, 0)),
            _add_box("bk_m1", (-0.54, -0.16, tz + 0.22), (0.16, 0.18, 0.62), P["lava_glow"], rot=(0.58, -0.12, 0)),
            _add_box("bk_c1", (-0.58, -0.16, tz + 0.22), (0.10, 0.09, 0.44), P["lava_core"], rot=(0.58, -0.12, 0)),
            _add_box("bk_m2", (-0.54, 0.18, tz + 0.08), (0.16, 0.18, 0.58), P["lava_glow"], rot=(-0.62, -0.12, 0)),
            _add_box("bk_c2", (-0.58, 0.18, tz + 0.08), (0.10, 0.09, 0.40), P["lava_core"], rot=(-0.62, -0.12, 0)),
            _add_box("sh_crk_l", (0.06, 0.78, tz + 0.34), (0.44, 0.24, 0.14), P["lava_glow"], rot=(0.24, 0.38, 0.16)),
            _add_box("sh_core_l", (0.06, 0.84, tz + 0.38), (0.28, 0.14, 0.08), P["lava_core"], rot=(0.24, 0.38, 0.16)),
            _add_box("sh_crk_r", (0.06, -0.78, tz + 0.34), (0.44, 0.24, 0.14), P["lava_glow"], rot=(-0.24, 0.38, -0.16)),
            _add_box("sh_core_r", (0.06, -0.84, tz + 0.38), (0.28, 0.14, 0.08), P["lava_core"], rot=(-0.24, 0.38, -0.16)),
            _add_box("spine_v", (-0.36, 0.0, tz + 0.50), (0.34, 0.26, 0.16), P["lava_glow"]),
            _add_box("spine_vc", (-0.36, 0.0, tz + 0.56), (0.22, 0.14, 0.08), P["lava_core"]),
            _add_box("fa_l", (0.64, 0.82, tz - 0.02), (0.32, 0.16, 0.14), P["lava_glow"], rot=(0, -0.22, 0)),
            _add_box("fa_lc", (0.72, 0.86, tz + 0.00), (0.18, 0.10, 0.08), P["lava_core"], rot=(0, -0.22, 0)),
            _add_box("fa_r", (0.64, -0.82, tz - 0.10), (0.32, 0.16, 0.14), P["lava_glow"], rot=(0, 0.22, 0)),
            _add_box("fa_rc", (0.72, -0.86, tz - 0.08), (0.18, 0.10, 0.08), P["lava_core"], rot=(0, 0.22, 0)),
        ),
    ), emit_glow=True, emit_normal=True)

    # Ice Brute: slate frost shoulders + 4 distinct angled polygonal back crystal spikes!
    render_strip(scene, "ice_brute_strip", 42, 44, 6, lambda f: _build_humanoid(
        P, f, skin="skin_ice", shirt="skin_ice", pants="riot_navy",
        bulky=1.36, torso_w=1.14, tall=1.14, hunch=0.18,
        angular_torso=True, shoulder_pads="ice_armor", eye="ice_spike",
        extras=lambda hx, tz, hz, b: (
            _add_cone("cry_0", (-0.30, -0.58, tz + 0.74), 0.15, 0.70, P["ice_spike"], rot=(0.44, -0.42, 0), verts=5),
            _add_cone("cry_1", (-0.34, -0.18, tz + 0.90), 0.16, 0.88, P["ice_spike"], rot=(0.14, -0.34, 0), verts=5),
            _add_cone("cry_2", (-0.34, 0.22, tz + 0.86), 0.15, 0.80, P["ice_spike"], rot=(-0.18, -0.36, 0), verts=5),
            _add_cone("cry_3", (-0.30, 0.60, tz + 0.70), 0.14, 0.66, P["ice_spike"], rot=(-0.48, -0.42, 0), verts=5),
            _add_box("cry_gap1", (-0.30, -0.38, tz + 0.48), (0.20, 0.14, 0.24), P["riot_navy"]),
            _add_box("cry_gap2", (-0.30, 0.02, tz + 0.50), (0.20, 0.14, 0.24), P["riot_navy"]),
            _add_box("cry_gap3", (-0.30, 0.40, tz + 0.48), (0.20, 0.14, 0.24), P["riot_navy"]),
        ),
    ), emit_glow=True, emit_normal=True)

    render_strip(scene, "prospector_strip", 42, 44, 6, lambda f: _build_humanoid(
        P, f, skin="skin_zombie", shirt="shirt_white", pants="jeans",
        bulky=1.32, tall=1.14, angular_torso=True, shoulder_pads="apron_brown", eye="gold",
        extras=lambda hx, tz, hz, b: (
            _add_cyl("hat", (hx, 0.0, hz + 0.28), 0.64, 0.10, P["cap_brown"], verts=14),
            _add_box("crown", (hx, 0.0, hz + 0.48), (0.58, 0.56, 0.32), P["cap_brown"], bevel=0.06),
            _add_box("beard", (hx + 0.30, 0.0, hz - 0.18), (0.36, 0.62, 0.40), P["wood_dark"], bevel=0.06),
            _add_cyl("shov", (0.54, -0.68, tz - 0.02), 0.065, 1.85, P["wood_mid"], rot=(0.18, 0.16, 0), verts=6),
            _add_box("blade", (0.68, -0.82, tz - 0.84), (0.48, 0.16, 0.52), P["metal_bright"], bevel=0.03),
        ),
    ), emit_normal=True)

    render_strip(scene, "electro_brute_strip", 42, 44, 6, lambda f: _build_humanoid(
        P, f, skin="skin_electro", shirt="skin_electro", pants="metal_dark",
        bulky=1.40, torso_w=1.16, tall=1.16, hunch=0.20,
        angular_torso=True, shoulder_pads="metal_dark", eye="cyan_glow", mouth="cyan_glow",
        extras=lambda hx, tz, hz, b: [
            _add_cone(f"arc_{k}", (0.14, (-0.64 if k == 0 else 0.64), tz + 0.60), 0.18, 0.78, P["cyan_glow"], rot=(0.45 if k == 0 else -0.45, 0, 0), verts=5)
            for k in range(2)
        ],
    ), emit_glow=True, emit_normal=True)

    # Strongman: THICK metallic barbell + bright weight-plate highlights cleanly framed at yaw=28!
    aim_camera(scene, ortho_scale=4.20, target_z=1.16, tilt_deg=24.0, yaw_deg=28.0)
    render_strip(scene, "strongman_strip", 48, 40, 6, lambda f: _build_humanoid(
        P, f, skin="skin_zombie", shirt="shirt_white", pants="shirt_red",
        bulky=1.28, tall=1.06, arm_mode="heavy_hold", eye="gold",
        extras=lambda hx, tz, hz, b: (
            _add_box("stripe1", (0.36, -0.22, tz + 0.02), (0.12, 0.12, 0.74), P["shirt_red"]),
            _add_box("stripe2", (0.36, 0.22, tz + 0.02), (0.12, 0.12, 0.74), P["shirt_red"]),
            _add_cyl("bar", (0.78, 0.0, tz + 0.28), 0.095, 2.72, P["metal_bright"], rot=(1.57, 0, 0), verts=10),
            _add_cyl("pl_l", (0.78, 1.24, tz + 0.28), 0.44, 0.24, P["metal_dark"], rot=(1.57, 0, 0), verts=12),
            _add_cyl("pl_l_hi", (0.78, 1.30, tz + 0.28), 0.28, 0.16, P["metal_bright"], rot=(1.57, 0, 0), verts=10),
            _add_cyl("pl_r", (0.78, -1.24, tz + 0.28), 0.44, 0.24, P["metal_dark"], rot=(1.57, 0, 0), verts=12),
            _add_cyl("pl_r_hi", (0.78, -1.30, tz + 0.28), 0.28, 0.16, P["metal_bright"], rot=(1.57, 0, 0), verts=10),
        ),
    ), emit_normal=True)

    # Tall Stilt-Walker Ringmaster Boss (+ glowing amber cane + glow strip + normal map!)
    aim_camera(scene, ortho_scale=4.05, target_z=1.54, tilt_deg=24.0, yaw_deg=34.0)
    render_strip(scene, "ringmaster_strip", 40, 56, 6, lambda f: _build_humanoid(
        P, f, skin="skin_zombie", shirt="shirt_red", pants="metal_dark", tall=1.10, stilts=True, eye="gold",
        extras=lambda hx, tz, hz, b: (
            _add_box("vest", (0.34, 0.0, tz + 0.02), (0.14, 0.56, 0.66), P["gold"]),
            _add_cyl("tbrim", (hx, 0.0, hz + 0.26), 0.56, 0.09, P["tire"], verts=14),
            _add_cyl("that", (hx, 0.0, hz + 0.60), 0.36, 0.66, P["tire"], verts=14),
            _add_cyl("ribbon", (hx, 0.0, hz + 0.35), 0.375, 0.12, P["shirt_red"], verts=14),
            _add_cyl("cane", (0.56, -0.66, tz + 0.12), 0.055, 1.88, P["amber_glow"], rot=(0.14, 0.32, 0), verts=8),
        ),
    ), emit_glow=True, emit_normal=True)

    # --- ALL 8 Sector Bosses (front-3/4, 6-frame stride, emissive glow strips + normal maps!) ---
    aim_camera(scene, ortho_scale=3.65, target_z=1.32, tilt_deg=24.0, yaw_deg=34.0)
    render_strip(scene, "boss_wrecker_strip", 48, 54, 6, lambda f: _build_boss_wrecker(P, f), emit_glow=True, emit_normal=True)
    aim_camera(scene, ortho_scale=3.85, target_z=1.34, tilt_deg=24.0, yaw_deg=34.0)
    render_strip(scene, "boss_specimen_zero_strip", 48, 54, 6, lambda f: _build_boss_specimen(P, f), emit_glow=True, emit_normal=True)
    aim_camera(scene, ortho_scale=3.85, target_z=1.38, tilt_deg=24.0, yaw_deg=32.0)
    render_strip(scene, "boss_forgemaster_strip", 48, 54, 6, lambda f: _build_boss_forgemaster(P, f), emit_glow=True, emit_normal=True)
    aim_camera(scene, ortho_scale=3.85, target_z=1.38, tilt_deg=24.0, yaw_deg=34.0)
    render_strip(scene, "boss_conductor_strip", 48, 54, 6, lambda f: _build_boss_conductor(P, f), emit_glow=True, emit_normal=True)
    aim_camera(scene, ortho_scale=3.95, target_z=1.54, tilt_deg=24.0, yaw_deg=34.0)
    render_strip(scene, "boss_wendigo_strip", 48, 54, 6, lambda f: _build_boss_wendigo(P, f), emit_glow=True, emit_normal=True)
    aim_camera(scene, ortho_scale=3.35, target_z=1.22, tilt_deg=24.0, yaw_deg=34.0)
    render_strip(scene, "boss_deadeye_strip", 38, 44, 6, lambda f: _build_boss_deadeye(P, f), emit_glow=True, emit_normal=True)
    render_strip(scene, "boss_boomer_strip", 38, 44, 6, lambda f: _build_boss_boomer(P, f), emit_glow=True, emit_normal=True)
    aim_camera(scene, ortho_scale=4.55, target_z=0.58, tilt_deg=38.0, yaw_deg=18.0)
    render_strip(scene, "boss_bonejaw_strip", 68, 36, 2, lambda f: _build_boss_bonejaw(P, f), emit_glow=True, emit_normal=True)

    # Swamp Witch (front-3/4, 6-frame stride, pointed hat, glowing green aura staff!)
    aim_camera(scene, ortho_scale=3.20, target_z=1.22, tilt_deg=24.0, yaw_deg=36.0)
    render_strip(scene, "swamp_witch_strip", 32, 36, 6, lambda f: _build_humanoid(
        P, f, skin="skin_drowned", shirt="witch_robe", pants="witch_robe", boots="tire",
        arm_mode="idle", eye="witch_glow", mouth=None,
        extras=lambda hx, tz, hz, b: (
            _add_cyl("hat_brim", (hx, 0.0, hz + 0.28), 0.66, 0.08, P["witch_robe"], verts=14),
            _add_cone("hat_top", (hx - 0.06, 0.0, hz + 0.66), 0.36, 0.78, P["witch_robe"], rot=(0, -0.22, 0), verts=10),
            _add_cyl("staff", (0.44, -0.60, tz + 0.14), 0.06, 1.85, P["wood_dark"], rot=(0.08, 0.12, 0), verts=6),
            _add_sphere("orb", (0.54, -0.66, hz + 0.34), (0.26, 0.26, 0.26), P["witch_glow"], segs=10),
        ),
    ), emit_glow=True, emit_normal=True)

    if chars_only:
        print("[DEAD SECTOR] Finished exporting ALL upgraded 3/4 character strips, glows & normal maps!")
        return

    # Elongated Creature Sprites!
    aim_camera(scene, ortho_scale=3.45, target_z=0.48, tilt_deg=44.0)
    render_strip(scene, "gator_strip", 48, 26, 2, lambda f: _build_gator(P, f), emit_glow=True)
    aim_camera(scene, ortho_scale=2.65, target_z=0.62, tilt_deg=42.0)
    render_strip(scene, "scorpion_strip", 38, 26, 2, lambda f: _build_scorpion(P, f), emit_glow=True)
    render_strip(scene, "wolf_strip", 36, 24, 2, lambda f: _build_wolf(P, f))

    # --- City Cars at 38 deg 3/4 view (shows side doors, bumpers & wheel wells!) ---
    aim_camera(scene, ortho_scale=3.20, target_z=0.58, tilt_deg=38.0)
    render_strip(scene, "car_rust", 50, 28, 1, lambda f: _build_car(P, "car_rust"), emit_glow=True)
    render_strip(scene, "car_tan", 50, 28, 1, lambda f: _build_car(P, "car_tan"), emit_glow=True)
    render_strip(scene, "car_grey", 50, 28, 1, lambda f: _build_car(P, "car_grey"), emit_glow=True)
    render_strip(scene, "car_flipped", 50, 28, 1, lambda f: _build_car(P, "car_rust", flipped=True))

    # Swamp Witch (26 deg 3/4 view, pointed hat, glowing green aura staff!)
    aim_camera(scene, ortho_scale=2.95, target_z=1.18, tilt_deg=26.0)
    render_strip(scene, "swamp_witch_strip", 32, 36, 4, lambda f: _build_humanoid(
        P, f, skin="skin_drowned", shirt="witch_robe", pants="witch_robe", boots="tire",
        arm_mode="idle", eye="witch_glow", mouth=None,
        extras=lambda hx, tz, hz, b: (
            _add_cyl("hat_brim", (hx, 0.0, hz + 0.28), 0.66, 0.08, P["witch_robe"], verts=14),
            _add_cone("hat_top", (hx - 0.06, 0.0, hz + 0.66), 0.36, 0.78, P["witch_robe"], rot=(0, -0.22, 0), verts=10),
            _add_cyl("staff", (0.44, -0.60, tz + 0.14), 0.06, 1.85, P["wood_dark"], rot=(0.08, 0.12, 0), verts=6),
            _add_sphere("orb", (0.54, -0.66, hz + 0.34), (0.26, 0.26, 0.26), P["witch_glow"], segs=10),
        ),
    ), emit_glow=True)

    # Signature Non-Humanoid Biome Creatures!
    aim_camera(scene, ortho_scale=2.55, target_z=0.52, tilt_deg=38.0)
    render_strip(scene, "street_dog_strip", 32, 24, 2, lambda f: _build_street_dog(P, f))
    aim_camera(scene, ortho_scale=1.95, target_z=0.30, tilt_deg=42.0)
    render_strip(scene, "lab_rat_strip", 20, 16, 2, lambda f: _build_rat(P, f, mutant=True))
    render_strip(scene, "sewer_rat_strip", 20, 16, 2, lambda f: _build_rat(P, f, mutant=False))
    aim_camera(scene, ortho_scale=2.85, target_z=0.32, tilt_deg=48.0)
    render_strip(scene, "moccasin_strip", 34, 18, 2, lambda f: _build_snake(P, f, rattle=False))
    aim_camera(scene, ortho_scale=2.75, target_z=0.28, tilt_deg=48.0)
    render_strip(scene, "rattlesnake_strip", 30, 22, 2, lambda f: _build_snake(P, f, rattle=True), emit_glow=True)
    aim_camera(scene, ortho_scale=2.35, target_z=0.46, tilt_deg=44.0)
    render_strip(scene, "cinder_beetle_strip", 28, 22, 2, lambda f: _build_cinder_beetle(P, f), emit_glow=True)
    aim_camera(scene, ortho_scale=2.95, target_z=0.28, tilt_deg=52.0)
    render_strip(scene, "frost_spider_strip", 30, 24, 2, lambda f: _build_frost_spider(P, f), emit_glow=True)

    # Midway Circus Cannon Prop (38 deg 3/4 view matching City cars!)
    aim_camera(scene, ortho_scale=2.80, target_z=0.60, tilt_deg=38.0)
    render_strip(scene, "circus_cannon", 36, 28, 1, lambda f: _build_circus_cannon(P))

    # --- Static Biome Props (kept at 50 deg top-down!) ---
    aim_camera(scene, ortho_scale=3.20, target_z=0.58, tilt_deg=50.0)
    render_strip(scene, "cargo_red", 48, 30, 1, lambda f: _build_cargo(P, "red_cargo"))
    render_strip(scene, "cargo_blue", 48, 30, 1, lambda f: _build_cargo(P, "blue_cargo"))

    aim_camera(scene, ortho_scale=2.40, target_z=0.62, tilt_deg=50.0)
    render_strip(scene, "bio_barrel_tip", 24, 20, 1, lambda f: _build_barrel(P, "hazmat", tipped=True))
    render_strip(scene, "wood_crate", 22, 22, 1, lambda f: _build_crate(P))

    aim_camera(scene, ortho_scale=3.20, target_z=0.88, tilt_deg=50.0)
    render_strip(scene, "cypress_tree", 44, 44, 1, lambda f: _build_cypress(P))
    render_strip(scene, "rowboat", 38, 22, 1, lambda f: _build_rowboat(P))

    print("[DEAD SECTOR] Finished exporting ALL upgraded Blender 3D pixel-art assets & glow strips!")


if __name__ == "__main__":
    main()
