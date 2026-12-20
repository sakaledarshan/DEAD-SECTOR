"""Ready-to-run Blender (bpy) pixel-art sprite-sheet exporter for DEAD SECTOR.

Run inside Blender:
  1. Scripting tab -> Open this file -> Run Script
OR headless from PowerShell:
  blender --background my_model.blend --python blender_sprite_exporter.py -- --name shambler --size 32 32 --frames 1 4 --ortho 3.0 --out assets

Zero external dependencies (no Pillow, no NumPy): packs rendered RGBA frames
directly into a horizontal Pygame-ready PNG strip (`assets/<name>_strip.png`).
Compatible with Blender 3.6, 4.x, and 5.x (EEVEE / EEVEE_NEXT).
"""

from __future__ import annotations

import math
from pathlib import Path
import sys

try:
    import bpy
except ImportError:
    raise SystemExit("Run this script inside Blender: blender --background --python blender_sprite_exporter.py")


# ---------------------------------------------------------------------------
# 1. Pixel-Art Render Pipeline Setup
# ---------------------------------------------------------------------------

def configure_pixel_art_render(
    width: int = 32,
    height: int = 32,
    samples: int = 16,
) -> bpy.types.Scene:
    """Configures EEVEE for crisp, hard-edged 16-bit pixel art with zero AA blur."""
    scene = bpy.context.scene

    # Shader to RGB requires EEVEE (try both 4.2+ and 3.x/5.x enum names safely)
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue

    # Disable anti-aliasing & keep background alpha transparent
    scene.render.film_transparent = True
    scene.render.filter_size = 0.01  # Critical: hard pixel edges, no smoothing

    # Lock exact palette colors (disable AgX/Filmic desaturation)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0

    # Exact target sprite resolution at 100%
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = 1.0
    scene.render.pixel_aspect_y = 1.0

    # Output format: crisp RGBA PNG
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15

    # Clean EEVEE sampling
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = samples
        if hasattr(scene.eevee, "use_bloom"):
            scene.eevee.use_bloom = False

    return scene


# ---------------------------------------------------------------------------
# 2. Locked Orthographic 3/4 Top-Down Camera & Top-Left Sun Light
# ---------------------------------------------------------------------------

def setup_pixel_camera(
    scene: bpy.types.Scene,
    ortho_scale: float = 3.0,
    tilt_deg: float = 26.0,
    yaw_deg: float = 0.0,
    distance: float = 12.0,
    target: tuple[float, float, float] = (0.0, 0.0, 0.8),
) -> bpy.types.Object:
    """Creates/updates the locked orthographic 3/4 camera.

    `tilt_deg` is elevation above the horizon:
      - 24-28 deg for humanoid characters (shows faces, visors, ties, bandoliers)
      - 48-52 deg for vehicles & static environment props
    """
    cam_obj = bpy.data.objects.get("PixelCam")
    if cam_obj is None:
        cam_data = bpy.data.cameras.new("PixelCam")
        cam_obj = bpy.data.objects.new("PixelCam", cam_data)
        scene.collection.objects.link(cam_obj)

    cam_data = cam_obj.data
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_scale
    cam_data.clip_start = 0.1
    cam_data.clip_end = 100.0

    elev = math.radians(tilt_deg)
    yaw = math.radians(yaw_deg)
    # Place camera looking cleanly at `target` from `elev` degrees above horizontal
    cam_obj.rotation_euler = (math.radians(90.0 - tilt_deg), 0.0, yaw)
    horiz = math.cos(elev) * distance
    cx = target[0] + math.sin(yaw) * horiz
    cy = target[1] - math.cos(yaw) * horiz
    cz = target[2] + math.sin(elev) * distance
    cam_obj.location = (cx, cy, cz)

    scene.camera = cam_obj
    return cam_obj


def setup_top_left_sun(scene: bpy.types.Scene, energy: float = 3.2) -> bpy.types.Object:
    """Creates one fixed directional Sun light from top-left for consistent shading."""
    sun_obj = bpy.data.objects.get("PixelSun")
    if sun_obj is None:
        sun_data = bpy.data.lights.new("PixelSun", type="SUN")
        sun_obj = bpy.data.objects.new("PixelSun", sun_data)
        scene.collection.objects.link(sun_obj)

    sun_obj.data.energy = energy
    sun_obj.data.color = (1.0, 0.97, 0.90)  # Subtle warm highlight bias
    if hasattr(sun_obj.data, "angle"):
        sun_obj.data.angle = math.radians(1.0)
    sun_obj.rotation_euler = (math.radians(42.0), math.radians(-18.0), math.radians(-35.0))
    return sun_obj


# ---------------------------------------------------------------------------
# 3. Stepped Toon Shader Builder (Diffuse BSDF -> Shader to RGB -> Constant ColorRamp)
# ---------------------------------------------------------------------------

def make_toon_material(
    name: str,
    shadow_rgb: tuple[float, float, float],
    mid_rgb: tuple[float, float, float],
    hi_rgb: tuple[float, float, float],
    cut_mid: float = 0.28,
    cut_hi: float = 0.72,
) -> bpy.types.Material:
    """Creates a crisp 3-band stepped toon material using linear 0..1 RGB stops.

    Tip: Shift `shadow_rgb` slightly cool (blue/purple) and `hi_rgb` warm (yellow/cyan).
    """
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (620, 0)

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (300, 0)
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*shadow_rgb, 1.0)
    cr.elements[1].position = cut_mid
    cr.elements[1].color = (*mid_rgb, 1.0)
    hi_stop = cr.elements.new(cut_hi)
    hi_stop.color = (*hi_rgb, 1.0)

    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    s2r.location = (80, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
    bsdf.location = (-160, 0)
    bsdf.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

    nt.links.new(bsdf.outputs["BSDF"], s2r.inputs["Shader"])
    nt.links.new(s2r.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], out.inputs["Surface"])
    return mat


def hex_to_lin(hex_color: str) -> tuple[float, float, float]:
    """Converts sRGB hex (e.g. '#7BA45A') to Blender linear RGB tuple."""
    h = hex_color.lstrip("#")
    srgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


# ---------------------------------------------------------------------------
# 4. GLB / Blockbench Import Helpers (Crisp Pixel-Art Textures + Auto-Framing)
# ---------------------------------------------------------------------------

def clear_mesh_objects(scene: bpy.types.Scene) -> None:
    """Removes mesh/armature objects between batch imports while keeping PixelCam/PixelSun."""
    keep = {"PixelCam", "PixelSun"}
    for obj in list(scene.objects):
        if obj.name not in keep and obj.type in {"MESH", "ARMATURE", "EMPTY"}:
            bpy.data.objects.remove(obj, do_unlink=True)


def force_closest_texture_interpolation() -> int:
    """Sets every Image Texture node in all materials to 'Closest' so Blockbench pixel art never blurs."""
    count = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.node_tree is None:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE":
                node.interpolation = "Closest"
                count += 1
    return count


def compute_bounds_and_frame(
    scene: bpy.types.Scene,
    ortho_override: float | None = None,
    padding: float = 1.18,
) -> tuple[tuple[float, float, float], float]:
    """Centers camera target and orthographic scale around imported mesh bounds."""
    from mathutils import Vector

    meshes = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    if not meshes:
        return (0.0, 0.0, 0.8), (ortho_override or 3.0)

    pts: list[Vector] = []
    for obj in meshes:
        for corner in obj.bound_box:
            pts.append(obj.matrix_world @ Vector(corner))

    min_x = min(p.x for p in pts)
    max_x = max(p.x for p in pts)
    min_y = min(p.y for p in pts)
    max_y = max(p.y for p in pts)
    min_z = min(p.z for p in pts)
    max_z = max(p.z for p in pts)

    center = ((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5)
    span = max(max_x - min_x, max_y - min_y, max_z - min_z, 0.5)
    ortho = ortho_override if (ortho_override is not None and ortho_override > 0.0) else span * padding
    return center, ortho


def import_glb(path: Path, scene: bpy.types.Scene) -> list[bpy.types.Object]:
    """Imports a Blockbench/glTF `.glb` asset and forces razor-sharp Closest texture filtering."""
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    imported = [o for o in scene.objects if o not in before]
    n_tex = force_closest_texture_interpolation()
    print(f"[DEAD SECTOR] Imported {path.name} ({len(imported)} object(s), {n_tex} texture node(s) set to Closest)")
    return imported


def _make_camera_normal_material(cam_obj: bpy.types.Object) -> bpy.types.Material:
    """Creates a view-space normal-map emission shader compatible with Godot 4 CanvasTexture."""
    name = "_DS_ViewNormalMat"
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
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
    return mat


def _pack_frame_paths(name: str, frame_paths: list[Path], out_path: Path) -> Path:
    loaded = [bpy.data.images.load(str(fp)) for fp in frame_paths]
    fw, fh = loaded[0].size[0], loaded[0].size[1]
    strip_w = fw * len(loaded)
    strip = bpy.data.images.new(f"{name}_pack", width=strip_w, height=fh, alpha=True)
    strip_buf = [0.0] * (strip_w * fh * 4)

    for idx, img in enumerate(loaded):
        px = list(img.pixels)
        x_off = idx * fw
        for y in range(fh):
            src_start = y * fw * 4
            dst_start = (y * strip_w + x_off) * 4
            strip_buf[dst_start : dst_start + fw * 4] = px[src_start : src_start + fw * 4]
        bpy.data.images.remove(img)

    strip.pixels[:] = strip_buf
    strip.filepath_raw = str(out_path)
    strip.file_format = "PNG"
    strip.save()
    bpy.data.images.remove(strip)
    return out_path


def render_normal_strip(
    scene: bpy.types.Scene,
    name: str,
    frame_start: int,
    frame_end: int,
    out_dir: Path,
) -> Path:
    """Renders camera-space normal map strip (`<name>_normal.png`) for Godot 4 CanvasTexture."""
    meshes = [o for o in scene.objects if o.type == "MESH"]
    saved_mats: dict[str, list[bpy.types.Material | None]] = {}
    saved_overrides = scene.view_settings.view_transform
    norm_mat = _make_camera_normal_material(scene.camera)
    scene.view_settings.view_transform = "Raw"

    for obj in meshes:
        saved_mats[obj.name] = [slot.material for slot in obj.material_slots]
        if not obj.material_slots:
            obj.data.materials.append(norm_mat)
        else:
            for slot in obj.material_slots:
                slot.material = norm_mat

    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_dir / "_tmp_normals"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    frame_paths: list[Path] = []
    try:
        for frame in range(frame_start, frame_end + 1):
            scene.frame_set(frame)
            fp = tmp_dir / f"{name}_n_{frame:03d}.png"
            scene.render.filepath = str(fp)
            bpy.ops.render.render(write_still=True)
            frame_paths.append(fp)
        out_path = out_dir / f"{name}_normal.png"
        _pack_frame_paths(f"{name}_normal", frame_paths, out_path)
    finally:
        scene.view_settings.view_transform = saved_overrides
        for obj in meshes:
            orig = saved_mats.get(obj.name, [])
            for idx, m in enumerate(orig):
                if idx < len(obj.material_slots):
                    obj.material_slots[idx].material = m
        for fp in frame_paths:
            try:
                fp.unlink()
            except OSError:
                pass
        try:
            tmp_dir.rmdir()
        except OSError:
            pass

    print(f"[DEAD SECTOR] Exported {out_path} ({len(frame_paths)} normal frame(s))")
    return out_path


# ---------------------------------------------------------------------------
# 5. Demo Object (Bio-Hazard Barrel) if Scene Is Empty
# ---------------------------------------------------------------------------

def ensure_demo_barrel_if_empty(scene: bpy.types.Scene) -> None:
    """Builds a simple shaded biohazard barrel so the script renders immediately on an empty scene."""
    if any(obj.type == "MESH" for obj in scene.objects):
        return
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.45, depth=1.25, location=(0.0, 0.0, 0.65))
    barrel = bpy.context.active_object
    barrel.name = "DemoBioBarrel"
    mat_yellow = make_toon_material(
        "ToonBioYellow",
        shadow_rgb=hex_to_lin("#6F541E"),
        mid_rgb=hex_to_lin("#C8A028"),
        hi_rgb=hex_to_lin("#F2D856"),
    )
    barrel.data.materials.append(mat_yellow)
    # Two dark metal barrel ribs
    mat_rib = make_toon_material(
        "ToonMetalRib",
        shadow_rgb=hex_to_lin("#1F232C"),
        mid_rgb=hex_to_lin("#3B4250"),
        hi_rgb=hex_to_lin("#687386"),
    )
    for rz in (0.38, 0.92):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.46, minor_radius=0.055,
            major_segments=12, minor_segments=6,
            location=(0.0, 0.0, rz),
        )
        rib = bpy.context.active_object
        rib.data.materials.append(mat_rib)


# ---------------------------------------------------------------------------
# 5. Pure-bpy Horizontal Sprite-Sheet Packer
# ---------------------------------------------------------------------------

def render_sprite_strip(
    scene: bpy.types.Scene,
    name: str,
    frame_start: int,
    frame_end: int,
    out_dir: Path,
    *,
    toggle_object: str | None = None,
    toggle_visible: bool = True,
) -> Path:
    """Renders frames [frame_start..frame_end] and packs them into `out_dir/<name>_strip.png`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_dir / "_tmp_frames"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    if toggle_object:
        obj = bpy.data.objects.get(toggle_object)
        if obj is not None:
            obj.hide_render = not toggle_visible
            obj.hide_viewport = not toggle_visible

    frame_paths: list[Path] = []
    for frame in range(frame_start, frame_end + 1):
        scene.frame_set(frame)
        fp = tmp_dir / f"{name}_{frame:03d}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        frame_paths.append(fp)

    # Load rendered PNGs and pack horizontally using pure bpy image buffers
    loaded = [bpy.data.images.load(str(fp)) for fp in frame_paths]
    fw, fh = loaded[0].size[0], loaded[0].size[1]
    strip_w = fw * len(loaded)
    strip = bpy.data.images.new(f"{name}_strip", width=strip_w, height=fh, alpha=True)
    strip_buf = [0.0] * (strip_w * fh * 4)

    for idx, img in enumerate(loaded):
        px = list(img.pixels)
        x_off = idx * fw
        for y in range(fh):
            src_start = y * fw * 4
            dst_start = (y * strip_w + x_off) * 4
            strip_buf[dst_start : dst_start + fw * 4] = px[src_start : src_start + fw * 4]
        bpy.data.images.remove(img)

    strip.pixels[:] = strip_buf
    strip_path = out_dir / f"{name}_strip.png"
    strip.filepath_raw = str(strip_path)
    strip.file_format = "PNG"
    strip.save()
    bpy.data.images.remove(strip)

    # Clean up temporary per-frame PNGs
    for fp in frame_paths:
        try:
            fp.unlink()
        except OSError:
            pass
    try:
        tmp_dir.rmdir()
    except OSError:
        pass

    print(f"[DEAD SECTOR] Exported {strip_path} ({strip_w}x{fh}, {len(frame_paths)} frame(s))")
    return strip_path


# ---------------------------------------------------------------------------
# 6. CLI Argument Parser & Entry Point
# ---------------------------------------------------------------------------

def _parse_args() -> dict[str, object]:
    argv = sys.argv
    args = argv[argv.index("--") + 1 :] if "--" in argv else []
    cfg: dict[str, object] = {
        "name": "sprite",
        "width": 32,
        "height": 36,
        "frame_start": 1,
        "frame_end": 1,
        "ortho": None,
        "tilt": None,
        "role": "char",
        "yaw": 0.0,
        "out": Path(__file__).resolve().parent / "assets",
        "toggle_obj": None,
        "toggle_vis": True,
        "glb": None,
        "batch_dir": None,
        "normal_map": False,
    }
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--name" and i + 1 < len(args):
            cfg["name"] = args[i + 1]; i += 2
        elif tok == "--size" and i + 2 < len(args):
            cfg["width"] = int(args[i + 1]); cfg["height"] = int(args[i + 2]); i += 3
        elif tok == "--frames" and i + 2 < len(args):
            cfg["frame_start"] = int(args[i + 1]); cfg["frame_end"] = int(args[i + 2]); i += 3
        elif tok == "--ortho" and i + 1 < len(args):
            cfg["ortho"] = float(args[i + 1]); i += 2
        elif tok == "--tilt" and i + 1 < len(args):
            cfg["tilt"] = float(args[i + 1]); i += 2
        elif tok == "--role" and i + 1 < len(args):
            cfg["role"] = args[i + 1].lower(); i += 2
        elif tok == "--yaw" and i + 1 < len(args):
            cfg["yaw"] = float(args[i + 1]); i += 2
        elif tok == "--out" and i + 1 < len(args):
            cfg["out"] = Path(args[i + 1]); i += 2
        elif tok == "--glb" and i + 1 < len(args):
            cfg["glb"] = Path(args[i + 1]); i += 2
        elif tok == "--batch-dir" and i + 1 < len(args):
            cfg["batch_dir"] = Path(args[i + 1]); i += 2
        elif tok == "--normal-map":
            cfg["normal_map"] = True; i += 1
        elif tok == "--hide" and i + 1 < len(args):
            cfg["toggle_obj"] = args[i + 1]; cfg["toggle_vis"] = False; i += 2
        elif tok == "--show" and i + 1 < len(args):
            cfg["toggle_obj"] = args[i + 1]; cfg["toggle_vis"] = True; i += 2
        else:
            i += 1
    return cfg


_PROP_NAME_HINTS = (
    "car", "pickup", "cargo", "barrel", "canister", "crate", "furnace",
    "radar", "tree", "boat", "booth", "cart", "vending", "lamp", "lantern",
    "desk", "gurney", "pillar", "turnstile", "bench", "pallet", "barricade",
)


def _infer_tilt_and_role(stem: str, explicit_tilt: float | None, explicit_role: str) -> float:
    if explicit_tilt is not None:
        return explicit_tilt
    low = stem.lower()
    if explicit_role == "prop" or any(h in low for h in _PROP_NAME_HINTS):
        return 50.0
    return 26.0


def _export_single_glb(scene: bpy.types.Scene, glb_path: Path, cfg: dict[str, object]) -> None:
    clear_mesh_objects(scene)
    import_glb(glb_path, scene)
    stem = glb_path.stem
    name = str(cfg["name"]) if (cfg["glb"] is not None and cfg["name"] != "sprite") else stem
    tilt = _infer_tilt_and_role(stem, cfg["tilt"], str(cfg["role"]))
    target, ortho = compute_bounds_and_frame(scene, ortho_override=cfg["ortho"])
    setup_pixel_camera(
        scene,
        ortho_scale=ortho,
        tilt_deg=tilt,
        yaw_deg=float(cfg["yaw"]),
        target=target,
    )
    setup_top_left_sun(scene)
    fs, fe = int(cfg["frame_start"]), int(cfg["frame_end"])
    out_dir = Path(cfg["out"])
    render_sprite_strip(
        scene,
        name,
        fs,
        fe,
        out_dir,
        toggle_object=cfg["toggle_obj"],
        toggle_visible=bool(cfg["toggle_vis"]),
    )
    if cfg["normal_map"]:
        render_normal_strip(scene, name, fs, fe, out_dir)


def main() -> None:
    cfg = _parse_args()
    scene = configure_pixel_art_render(int(cfg["width"]), int(cfg["height"]))

    # Batch Blockbench `.glb` export mode: --batch-dir ./models
    if cfg["batch_dir"] is not None:
        bdir = Path(cfg["batch_dir"])
        glbs = sorted(bdir.glob("*.glb"))
        if not glbs:
            print(f"[DEAD SECTOR] No .glb files found in {bdir}")
            return
        for glb_path in glbs:
            _export_single_glb(scene, glb_path, cfg)
        return

    # Single Blockbench `.glb` export mode: --glb ./models/player.glb
    if cfg["glb"] is not None:
        _export_single_glb(scene, Path(cfg["glb"]), cfg)
        return

    # Standard .blend / demo barrel export mode
    force_closest_texture_interpolation()
    tilt = _infer_tilt_and_role(str(cfg["name"]), cfg["tilt"], str(cfg["role"]))
    setup_pixel_camera(
        scene,
        ortho_scale=float(cfg["ortho"] or 3.0),
        tilt_deg=tilt,
        yaw_deg=float(cfg["yaw"]),
    )
    setup_top_left_sun(scene)
    ensure_demo_barrel_if_empty(scene)
    out_dir = Path(cfg["out"])
    fs, fe = int(cfg["frame_start"]), int(cfg["frame_end"])
    render_sprite_strip(
        scene,
        str(cfg["name"]),
        fs,
        fe,
        out_dir,
        toggle_object=cfg["toggle_obj"],
        toggle_visible=bool(cfg["toggle_vis"]),
    )
    if cfg["normal_map"]:
        render_normal_strip(scene, str(cfg["name"]), fs, fe, out_dir)


if __name__ == "__main__":
    main()
