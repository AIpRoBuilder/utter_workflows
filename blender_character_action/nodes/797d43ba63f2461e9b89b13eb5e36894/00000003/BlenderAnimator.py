from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput
from utter_core.service.media import media_space

_BLENDER_SCRIPT = r'''
import bmesh
import bpy
import json
import math
import os
import sys
import traceback

from mathutils import Vector

DEG = math.pi / 180.0
ROTATION_CONTROLS = (
    "CTRL_root", "CTRL_pelvis", "CTRL_spine", "CTRL_head",
    "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
    "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
    "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
    "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
)
BASE_HEIGHT = 1.80
CAMERA_DIRECTION = (-2.9, -5.4, 1.7)


def srgb(hex_value):
    value = str(hex_value or "#808080").strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) != 6:
        value = "808080"
    try:
        parts = [int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    except ValueError:
        parts = [0.5, 0.5, 0.5]
    return tuple((c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)


def material(name, color, metallic=0.0, roughness=0.55, emission=0.0):
    cached = bpy.data.materials.get(name)
    if cached is not None:
        return cached
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    r, g, b = srgb(color)
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission > 0:
        bsdf.inputs["Emission Color"].default_value = (r, g, b, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    mat.diffuse_color = (r, g, b, 1.0)
    return mat


def empty(name, parent=None, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.04
    obj.parent = parent
    obj.location = location
    return obj


def sphere(name, parent, location, scale, mat, segments=28, rings=18, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1.0, location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.location = location
    obj.rotation_euler = rotation
    obj.scale = scale
    obj.data.materials.append(mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def cylinder(name, parent, location, radius1, radius2, depth, mat, vertices=24, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices, radius1=radius1, radius2=radius2, depth=depth, location=(0, 0, 0)
    )
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.location = location
    obj.rotation_euler = rotation
    obj.data.materials.append(mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def torus(name, parent, location, major_radius, minor_radius, mat, rotation=(0, 0, 0), major_segments=32, minor_segments=10):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_radius,
        minor_radius=minor_radius,
        major_segments=major_segments,
        minor_segments=minor_segments,
        location=(0, 0, 0),
    )
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.location = location
    obj.rotation_euler = rotation
    obj.data.materials.append(mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def rounded_box(name, parent, location, scale, mat, bevel=0.02, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.location = location
    obj.rotation_euler = rotation
    obj.scale = scale
    obj.data.materials.append(mat)
    modifier = obj.modifiers.new("Soft edges", "BEVEL")
    modifier.width = bevel
    modifier.segments = 3
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def hair_cap(name, parent, mat, sx, sy, sz, back_z=-0.05, front_z=0.055):
    mesh = bpy.data.meshes.new(name + "Mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1.0)
    for vert in bm.verts:
        vert.co.x *= sx
        vert.co.y *= sy
        vert.co.z *= sz
    to_delete = []
    for face in bm.faces:
        center = face.calc_center_median()
        keep = center.z > (front_z if center.y < 0.01 else back_z)
        if not keep:
            to_delete.append(face)
    bmesh.ops.delete(bm, geom=to_delete, context="FACES")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = (0, 0, 0.15)
    obj.data.materials.append(mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    solidify = obj.modifiers.new("Hair thickness", "SOLIDIFY")
    solidify.thickness = 0.012
    solidify.offset = 1.0
    return obj


def curve(name, parent, points, radius, mat):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = radius
    data.bevel_resolution = 3
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, coordinate in zip(spline.bezier_points, points):
        point.co = coordinate
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.data.materials.append(mat)
    return obj


def frame_camera(scene, height):
    camera = scene.camera or bpy.data.objects.get("STAGE_camera")
    if camera is None:
        raise RuntimeError("STAGE_camera is missing; this .blend is not a character library scene.")
    frame_height = max(2.6, float(height) + 0.8)
    target_z = float(height) * 0.5 + 0.1
    target = Vector((0, 0, target_z))
    direction = Vector(CAMERA_DIRECTION).normalized()
    distance = frame_height * 85.0 / 36.0
    camera.data.lens = 85
    camera.data.sensor_width = 36
    camera.data.sensor_height = 36
    camera.data.sensor_fit = "VERTICAL"
    camera.location = target + direction * distance
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera


def build_stage(scene_width, scene_height, fps):
    scene = bpy.context.scene
    scene.render.resolution_x = scene_width
    scene.render.resolution_y = scene_height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.render.film_transparent = False
    engines = [item.identifier for item in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    for candidate in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if candidate in engines:
            scene.render.engine = candidate
            break
    scene.view_settings.view_transform = "AgX"
    try:
        scene.eevee.taa_render_samples = 16
    except Exception:
        pass

    world = bpy.data.worlds.get("StudioWorld") or bpy.data.worlds.new("StudioWorld")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs[0].default_value = (*srgb("#16252c"), 1.0)
    background.inputs[1].default_value = 0.4
    scene.world = world

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.06))
    ground = bpy.context.object
    ground.name = "STAGE_ground"
    ground.data.materials.append(material("Ground", "#d7d2c6", roughness=0.72))

    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.22, depth=0.045, location=(0, 0, -0.02))
    platform = bpy.context.object
    platform.name = "STAGE_platform"
    platform.data.materials.append(material("Platform", "#22343d", metallic=0.15, roughness=0.32))

    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 8.5, 4.2), rotation=(math.pi / 2, 0, 0))
    backdrop = bpy.context.object
    backdrop.name = "STAGE_backdrop"
    backdrop.data.materials.append(material("Backdrop", "#1c343e", roughness=0.8))

    bpy.ops.mesh.primitive_torus_add(major_radius=1.48, minor_radius=0.015, major_segments=96, minor_segments=8, location=(0, 0, 0.02))
    ring = bpy.context.object
    ring.name = "STAGE_ring"
    ring.data.materials.append(material("Ring", "#f2c14e", metallic=0.35, roughness=0.25, emission=0.15))

    bpy.ops.object.camera_add(location=(-2.9, -5.4, 2.7))
    camera = bpy.context.object
    camera.name = "STAGE_camera"
    camera.data.lens = 85
    camera.data.sensor_width = 36
    scene.camera = camera

    def area(name, location, energy, color, size):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.color = srgb(color)
        data.shape = "DISK"
        data.size = size
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (Vector((0, 0, 1.1)) - obj.location).to_track_quat("-Z", "Y").to_euler()
        return obj

    area("LIGHT_key", (-3.2, -4.5, 5.0), 650, "#ffe8c8", 4.0)
    area("LIGHT_fill", (4.2, -2.0, 3.2), 320, "#bfdcff", 4.0)
    area("LIGHT_rim", (0.5, 4.0, 4.2), 700, "#ffd8a8", 3.0)
    return scene


def build_character(appearance):
    width_factor = {"slim": 0.9, "average": 1.0, "athletic": 1.07, "heavy": 1.14}.get(
        appearance.get("body_type", "average"), 1.0
    )
    s = float(appearance.get("height_m", 1.70)) / BASE_HEIGHT
    skin = material("Skin", appearance.get("skin_color", "#e7b58f"), roughness=0.5)
    hair = material("Hair", appearance.get("hair_color", "#1f1a17"), roughness=0.42)
    primary = material("OutfitPrimary", appearance.get("outfit_primary", "#2a9d8f"), roughness=0.54)
    secondary = material("OutfitSecondary", appearance.get("outfit_secondary", "#f6f1e7"), roughness=0.6)
    bottom = material("OutfitBottom", appearance.get("outfit_bottom", "#25313c"), roughness=0.65)
    shoe = material("Shoes", appearance.get("shoe_color", "#e8e1d3"), roughness=0.48)
    accent = material("Accent", appearance.get("accent_color", "#f2c14e"), roughness=0.35, metallic=0.2)
    dark = material("Dark", "#1a1d21", roughness=0.4)
    white = material("EyeWhite", "#fbf7f0", roughness=0.2)

    root = empty("CTRL_root")
    root.scale = (s, s, s)
    controls = {"CTRL_root": root}
    controls["CTRL_pelvis"] = empty("CTRL_pelvis", root, (0, 0, 0.90))
    controls["CTRL_spine"] = empty("CTRL_spine", controls["CTRL_pelvis"], (0, 0, 0.10))
    controls["CTRL_head"] = empty("CTRL_head", controls["CTRL_spine"], (0, 0, 0.49))
    for side, suffix in ((-1, "R"), (1, "L")):
        upper = empty(f"CTRL_upper_arm_{suffix}", controls["CTRL_spine"], (side * 0.215 * width_factor, 0, 0.36))
        upper.rotation_euler = (0, -side * 8 * DEG, 0)
        controls[f"CTRL_upper_arm_{suffix}"] = upper
        controls[f"CTRL_forearm_{suffix}"] = empty(f"CTRL_forearm_{suffix}", upper, (0, 0, -0.29))
        controls[f"CTRL_hand_{suffix}"] = empty(f"CTRL_hand_{suffix}", controls[f"CTRL_forearm_{suffix}"], (0, 0, -0.26))
        thigh = empty(f"CTRL_thigh_{suffix}", controls["CTRL_pelvis"], (side * 0.10, 0, -0.02))
        controls[f"CTRL_thigh_{suffix}"] = thigh
        controls[f"CTRL_shin_{suffix}"] = empty(f"CTRL_shin_{suffix}", thigh, (0, 0, -0.40))
        controls[f"CTRL_foot_{suffix}"] = empty(f"CTRL_foot_{suffix}", controls[f"CTRL_shin_{suffix}"], (0, 0, -0.37))

    pelvis = controls["CTRL_pelvis"]
    spine = controls["CTRL_spine"]
    head = controls["CTRL_head"]

    sphere("MESH_pelvis", pelvis, (0, 0, -0.02), (0.19 * width_factor, 0.13, 0.115), bottom)
    sphere("MESH_torso", spine, (0, 0, 0.24), (0.205 * width_factor, 0.125, 0.235), primary)
    cylinder("MESH_neck", spine, (0, 0, 0.50), 0.052, 0.05, 0.105, skin)
    sphere("MESH_head", head, (0, 0, 0.15), (0.152, 0.142, 0.162), skin)
    for side in (-1, 1):
        sphere(f"MESH_ear_{side}", head, (side * 0.151, 0, 0.145), (0.025, 0.035, 0.044), skin)
        sphere(f"MESH_eyewhite_{side}", head, (side * 0.055, -0.132, 0.17), (0.033, 0.016, 0.041), white)
        sphere(f"MESH_pupil_{side}", head, (side * 0.055, -0.146, 0.168), (0.015, 0.011, 0.024), dark)
        sphere(f"MESH_glint_{side}", head, (side * 0.049, -0.156, 0.179), (0.006, 0.004, 0.007), white)
        sphere(f"MESH_brow_{side}", head, (side * 0.057, -0.137, 0.225), (0.037, 0.012, 0.009), hair, rotation=(0, side * 8 * DEG, 0))
    sphere("MESH_nose", head, (0, -0.151, 0.137), (0.019, 0.025, 0.023), skin)
    sphere("MESH_mouth", head, (0, -0.143, 0.092), (0.035, 0.010, 0.011), material("Lips", "#8f3d43", roughness=0.45))

    hair_style = appearance.get("hair_style", "short")
    if hair_style != "bald":
        back_z = {"short": -0.055, "spiky": -0.04, "bob": -0.14, "long": -0.16}.get(hair_style, -0.05)
        hair_cap("MESH_hair_cap", head, hair, 0.17, 0.164, 0.168, back_z=back_z)
        if hair_style == "bob":
            for side in (-1, 1):
                sphere(f"MESH_hair_bob_{side}", head, (side * 0.135, 0.01, -0.02), (0.048, 0.095, 0.135), hair)
        elif hair_style == "long":
            sphere("MESH_hair_back", head, (0, 0.072, -0.16), (0.14, 0.085, 0.29), hair)
            for side in (-1, 1):
                sphere(f"MESH_hair_front_{side}", head, (side * 0.11, -0.07, -0.04), (0.04, 0.06, 0.18), hair)
        elif hair_style == "ponytail":
            sphere("MESH_hair_tail", head, (0, 0.17, 0.0), (0.06, 0.16, 0.055), hair)
            torus("MESH_hair_tie", head, (0, 0.095, 0.04), 0.035, 0.011, accent, rotation=(0, math.pi / 2, 0))
        elif hair_style == "bun":
            sphere("MESH_hair_bun", head, (0, 0.075, 0.28), (0.07, 0.065, 0.065), hair)
        elif hair_style == "spiky":
            for index, x in enumerate((-0.1, -0.05, 0, 0.05, 0.1)):
                cylinder(f"MESH_hair_spike_{index}", head, (x, 0.01, 0.26), 0.045, 0.0, 0.12, hair, vertices=12, rotation=(0, x * 1.0, 0))
        elif hair_style == "braids":
            for side in (-1, 1):
                sphere(f"MESH_braid_{side}", head, (side * 0.15, 0.05, -0.14), (0.04, 0.055, 0.19), hair)
        sphere("MESH_bangs", head, (0, -0.108, 0.245), (0.125, 0.045, 0.045), hair)

    species = appearance.get("species", "human")
    if species == "elf":
        for side in (-1, 1):
            cylinder(f"MESH_elf_ear_{side}", head, (side * 0.17, 0, 0.18), 0.025, 0.0, 0.10, skin, vertices=12, rotation=(0, side * 80 * DEG, 0))
    elif species == "cat":
        for side in (-1, 1):
            cylinder(f"MESH_cat_ear_{side}", head, (side * 0.09, 0.01, 0.29), 0.065, 0.0, 0.12, hair, vertices=16, rotation=(0, side * 18 * DEG, 0))
    elif species == "rabbit":
        for side in (-1, 1):
            sphere(f"MESH_rabbit_ear_{side}", head, (side * 0.06, 0.02, 0.34), (0.035, 0.045, 0.15), hair)
    elif species == "monkey":
        for side in (-1, 1):
            sphere(f"MESH_monkey_ear_{side}", head, (side * 0.155, 0, 0.17), (0.055, 0.04, 0.06), skin)
    elif species == "robot":
        for side in (-1, 1):
            sphere(f"MESH_robot_ear_{side}", head, (side * 0.16, 0, 0.16), (0.025, 0.045, 0.045), accent, segments=16, rings=10)
        cylinder("MESH_antenna", head, (0, 0, 0.34), 0.012, 0.012, 0.12, secondary, vertices=12)
        sphere("MESH_antenna_tip", head, (0, 0, 0.41), (0.035, 0.035, 0.035), accent, segments=16, rings=10)

    outfit = appearance.get("outfit_type", "jacket")
    sphere("MESH_belt", spine, (0, 0, 0.012), (0.195 * width_factor, 0.13, 0.026), dark)
    if outfit in {"suit", "jacket"}:
        rounded_box("MESH_jacket_trim", spine, (0, -0.132, 0.235), (0.018, 0.012, 0.37), secondary, bevel=0.005)
        for z in (0.25, 0.17, 0.09):
            sphere(f"MESH_button_{z}", spine, (0, -0.143, z), (0.014, 0.01, 0.014), accent, segments=12, rings=8)
        if outfit == "suit":
            rounded_box("MESH_tie", spine, (0, -0.141, 0.27), (0.03, 0.012, 0.24), material("Tie", "#8b2d3b", roughness=0.6), bevel=0.008)
    elif outfit == "dress":
        cylinder("MESH_skirt", pelvis, (0, 0, -0.25), 0.32, 0.155, 0.50, primary, vertices=48)
    elif outfit == "robe":
        cylinder("MESH_robe", pelvis, (0, 0, -0.40), 0.36, 0.155, 0.80, primary, vertices=48)
        cylinder("MESH_robe_trim", pelvis, (0, 0, -0.795), 0.365, 0.36, 0.035, secondary, vertices=48)
    elif outfit == "armor":
        sphere("MESH_chestplate", spine, (0, -0.11, 0.27), (0.155, 0.035, 0.15), secondary)
        for side in (-1, 1):
            sphere(f"MESH_pauldron_{side}", spine, (side * 0.21 * width_factor, 0, 0.39), (0.10, 0.11, 0.075), secondary)
    elif outfit == "hoodie":
        sphere("MESH_hood", spine, (0, 0.08, 0.47), (0.145, 0.10, 0.115), primary)
        rounded_box("MESH_pocket", spine, (0, -0.128, 0.14), (0.20, 0.012, 0.11), secondary, bevel=0.03)

    for side, suffix in ((-1, "R"), (1, "L")):
        upper = controls[f"CTRL_upper_arm_{suffix}"]
        forearm = controls[f"CTRL_forearm_{suffix}"]
        hand = controls[f"CTRL_hand_{suffix}"]
        cylinder(f"MESH_upper_arm_{suffix}", upper, (0, 0, -0.145), 0.050, 0.060, 0.29, primary)
        sphere(f"MESH_shoulder_{suffix}", upper, (0, 0, 0), (0.075, 0.075, 0.075), primary)
        cylinder(f"MESH_forearm_{suffix}", forearm, (0, 0, -0.13), 0.042, 0.05, 0.26, primary)
        sphere(f"MESH_elbow_{suffix}", forearm, (0, 0, 0), (0.057, 0.057, 0.057), primary)
        sphere(f"MESH_hand_{suffix}", hand, (0, 0, -0.055), (0.048, 0.037, 0.063), skin)
        thigh = controls[f"CTRL_thigh_{suffix}"]
        shin = controls[f"CTRL_shin_{suffix}"]
        foot = controls[f"CTRL_foot_{suffix}"]
        cylinder(f"MESH_thigh_{suffix}", thigh, (0, 0, -0.20), 0.072, 0.085, 0.40, bottom)
        sphere(f"MESH_hip_{suffix}", thigh, (0, 0, 0), (0.094, 0.094, 0.085), bottom)
        cylinder(f"MESH_shin_{suffix}", shin, (0, 0, -0.185), 0.055, 0.07, 0.37, bottom)
        sphere(f"MESH_knee_{suffix}", shin, (0, 0, 0), (0.073, 0.073, 0.072), bottom)
        sphere(f"MESH_foot_{suffix}", foot, (0, -0.055, -0.085), (0.067, 0.13, 0.045), shoe)

    accessories = set(appearance.get("accessories") or [])
    if "glasses" in accessories:
        for side in (-1, 1):
            torus(f"MESH_glasses_{side}", head, (side * 0.055, -0.155, 0.17), 0.045, 0.005, dark, rotation=(math.pi / 2, 0, 0))
        cylinder("MESH_glasses_bridge", head, (0, -0.155, 0.17), 0.006, 0.006, 0.03, dark, vertices=10, rotation=(0, math.pi / 2, 0))
    if "scarf" in accessories:
        torus("MESH_scarf", spine, (0, 0, 0.46), 0.085, 0.035, accent)
        rounded_box("MESH_scarf_tail", spine, (0.07, -0.11, 0.35), (0.07, 0.035, 0.25), accent, bevel=0.02)
    if "hat" in accessories:
        cylinder("MESH_hat_brim", head, (0, 0, 0.30), 0.24, 0.24, 0.022, primary, vertices=48)
        cylinder("MESH_hat_crown", head, (0, 0, 0.37), 0.145, 0.135, 0.14, primary, vertices=32)
        cylinder("MESH_hat_band", head, (0, 0, 0.315), 0.151, 0.149, 0.038, accent, vertices=32)
    if "cape" in accessories:
        mesh = bpy.data.meshes.new("CapeMesh")
        verts = []
        for row in range(7):
            z = 0.39 - row * 0.14
            width = 0.31 - row * 0.012
            for col in range(5):
                x = -width / 2 + col * width / 4
                y = 0.15 + 0.045 * math.sin(row * 0.9 + col * 0.5)
                verts.append((x, y, z))
        faces = []
        for row in range(6):
            for col in range(4):
                a = row * 5 + col
                faces.append((a, a + 1, a + 6, a + 5))
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        cape = bpy.data.objects.new("MESH_cape", mesh)
        bpy.context.collection.objects.link(cape)
        cape.parent = spine
        cape.data.materials.append(material("Cape", appearance.get("outfit_secondary", "#7f1d1d"), roughness=0.62))
        for polygon in cape.data.polygons:
            polygon.use_smooth = True
        solidify = cape.modifiers.new("Cape thickness", "SOLIDIFY")
        solidify.thickness = 0.012
    if "backpack" in accessories:
        rounded_box("MESH_backpack", spine, (0, 0.20, 0.22), (0.26, 0.14, 0.34), accent, bevel=0.055)
        rounded_box("MESH_backpack_pocket", spine, (0, 0.28, 0.12), (0.18, 0.05, 0.16), secondary, bevel=0.035)
    if "tail" in accessories or species in {"cat", "rabbit", "monkey"}:
        color = appearance.get("outfit_primary", "#8b5e3c") if species == "human" else hair
        points = [(0, 0.10, 0.03), (0.12, 0.27, 0.06), (0.24, 0.34, 0.18), (0.20, 0.38, 0.34)]
        if species == "rabbit":
            points = [(0, 0.10, 0.0), (0.02, 0.19, 0.05), (0.0, 0.24, 0.12)]
        if species == "monkey":
            points = [(0, 0.10, 0.02), (0.15, 0.32, 0.10), (0.30, 0.40, 0.30), (0.20, 0.30, 0.50)]
        curve("MESH_tail", pelvis, points, 0.026 if species != "rabbit" else 0.04, color)
    if "headphones" in accessories:
        cylinder("MESH_headphone_band", head, (0, 0, 0.30), 0.014, 0.014, 0.31, dark, vertices=12, rotation=(0, math.pi / 2, 0))
        for side in (-1, 1):
            sphere(f"MESH_headphone_cup_{side}", head, (side * 0.165, 0, 0.16), (0.035, 0.065, 0.07), dark)
    if "crown" in accessories:
        torus("MESH_crown_band", head, (0, 0, 0.31), 0.105, 0.015, accent)
        for index, x in enumerate((-0.075, -0.025, 0.025, 0.075)):
            cylinder(f"MESH_crown_spike_{index}", head, (x, 0, 0.36), 0.027, 0.0, 0.10, accent, vertices=8)
    if "staff" in accessories:
        hand = controls["CTRL_hand_R"]
        cylinder("MESH_staff", hand, (0, 0, -0.05), 0.017, 0.017, 1.55, material("Staff", "#6b4226", roughness=0.5), vertices=12)
        sphere("MESH_staff_orb", hand, (0, 0, 0.74), (0.055, 0.055, 0.055), accent)
    if "sword" in accessories:
        hand = controls["CTRL_hand_R"]
        cylinder("MESH_sword_grip", hand, (0, 0, 0.0), 0.02, 0.02, 0.16, dark, vertices=12)
        rounded_box("MESH_sword_guard", hand, (0, 0, -0.09), (0.16, 0.035, 0.025), accent, bevel=0.01)
        rounded_box("MESH_sword_blade", hand, (0, 0, -0.55), (0.05, 0.012, 0.85), material("Blade", "#cbd5e1", metallic=0.8, roughness=0.22), bevel=0.008)
    if "mask" in accessories:
        sphere("MESH_mask", head, (0, -0.126, 0.145), (0.115, 0.045, 0.085), dark)

    for control in controls.values():
        control["utter_rest_location"] = list(control.location)
        control["utter_rest_rotation"] = list(control.rotation_euler)
        control.rotation_mode = "XYZ"

    stool = empty("PROP_stool", None, (0, 0.03, 0))
    stool.scale = (s, s, s)
    cylinder("MESH_stool_seat", stool, (0, 0, 0.43), 0.24, 0.24, 0.055, material("Stool", "#874f2b", roughness=0.55), vertices=32)
    for index, (x, y) in enumerate(((-0.16, -0.16), (-0.16, 0.16), (0.16, -0.16), (0.16, 0.16))):
        cylinder(f"MESH_stool_leg_{index}", stool, (x, y, 0.21), 0.025, 0.025, 0.42, material("Stool", "#874f2b", roughness=0.55), vertices=12)
    for obj in list(stool.children_recursive) + [stool]:
        obj.hide_render = True
    return root, controls


def clear_animation():
    for obj in bpy.data.objects:
        if obj.animation_data:
            obj.animation_data_clear()
    for action in list(bpy.data.actions):
        try:
            bpy.data.actions.remove(action)
        except Exception:
            pass


def apply_motion(controls, action, needs_seat):
    raise_if = []
    for name in ROTATION_CONTROLS:
        if name not in controls:
            raise_if.append(name)
    if raise_if:
        raise RuntimeError("Character .blend is missing control bones: " + ", ".join(raise_if))
    clear_animation()
    for name, control in controls.items():
        control.rotation_mode = "XYZ"
        if "utter_rest_rotation" not in control or "utter_rest_location" not in control:
            raise RuntimeError("Character .blend is missing rest-pose metadata for " + name + ".")
    s = float(controls["CTRL_root"].scale.x)
    keyframes = action.get("keyframes")
    if not isinstance(keyframes, list) or not keyframes:
        raise RuntimeError("No animation keyframes were supplied.")
    for frame in keyframes:
        frame_no = int(frame["frame"])
        rotations = frame.get("rotations", {})
        for name, control in controls.items():
            delta = rotations.get(name, [0, 0, 0])
            rest = list(control["utter_rest_rotation"])
            control.rotation_euler = tuple(rest[i] + float(delta[i]) * DEG for i in range(3))
            control.keyframe_insert("rotation_euler", frame=frame_no)
        locations = frame.get("locations", {})
        for name in ("CTRL_root", "CTRL_pelvis"):
            control = controls[name]
            rest_loc = list(control["utter_rest_location"])
            offset = locations.get(name, [0, 0, 0])
            scale = s if name == "CTRL_root" else 1.0
            control.location = tuple(rest_loc[i] + float(offset[i]) * scale for i in range(3))
            control.keyframe_insert("location", frame=frame_no)
    stool = bpy.data.objects.get("PROP_stool")
    if stool is not None:
        stool.scale = (s, s, s)
        for obj in list(stool.children_recursive) + [stool]:
            obj.hide_render = not needs_seat


def configure_output(scene, payload):
    output = payload["output"]
    width = int(output["width"])
    height = int(output["height"])
    fps = int(output["fps"])
    frame_count = int(output["frame_count"])
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.frame_start = 1
    scene.frame_end = frame_count
    scene.render.image_settings.color_mode = "RGB"
    try:
        scene.render.image_settings.media_type = "VIDEO"
    except Exception:
        pass
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.use_file_extension = True


def main():
    try:
        raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        if len(raw) < 2:
            raise RuntimeError("Usage: blender --background --python character_bca.py -- <payload.json> -- <video.mp4>")
        payload_path = raw[0]
        video_target = raw[-1]
        with open(payload_path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        appearance = payload["character"]["appearance"]
        action = payload["action"]
        output = payload["output"]
        blend_target = output["blend_path"]
        mode = payload.get("mode", "create")
        if mode == "reuse":
            source_blend = str(payload.get("source_blend") or "").strip()
            if not source_blend or not os.path.isfile(source_blend):
                raise RuntimeError("Library character .blend was not found: " + source_blend)
            bpy.ops.wm.open_mainfile(filepath=source_blend, load_ui=False)
            scene = bpy.context.scene
            root = bpy.data.objects.get("CTRL_root")
            if root is None:
                raise RuntimeError("Library character .blend is missing CTRL_root.")
            appearance = dict(appearance or {})
            appearance.setdefault("height_m", BASE_HEIGHT * float(root.scale.x))
            controls = {}
            for name in ROTATION_CONTROLS:
                obj = bpy.data.objects.get(name)
                if obj is None:
                    raise RuntimeError("Library character .blend is missing control " + name)
                controls[name] = obj
            clear_animation()
        else:
            for obj in list(bpy.data.objects):
                bpy.data.objects.remove(obj, do_unlink=True)
            scene = build_stage(int(output["width"]), int(output["height"]), int(output["fps"]))
            root, controls = build_character(appearance)
            clear_animation()
        height = BASE_HEIGHT * float(controls["CTRL_root"].scale.x)
        frame_camera(scene, height)
        apply_motion(controls, action, bool(action.get("needs_seat")))
        configure_output(scene, payload)
        scene.frame_set(1)
        scene["utter_character_name"] = str(payload["character"].get("name") or "")
        scene["utter_action_label"] = str(action.get("label") or "")
        scene["utter_character_source"] = "library" if mode == "reuse" else "generated"
        scene["utter_action_preset"] = str(action.get("preset") or action.get("mode") or "")
        scene.render.filepath = video_target
        bpy.ops.wm.save_as_mainfile(filepath=blend_target, check_existing=False)
        bpy.ops.render.render(animation=True)
        if not os.path.isfile(video_target):
            raise RuntimeError("Blender did not produce the requested video file.")
        if not os.path.isfile(blend_target):
            raise RuntimeError("Blender did not produce the requested .blend file.")
        print("UTTER_CHARACTER_DONE", video_target, blend_target)
    except Exception:
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()
'''


def _fps_from_probe(raw: Any) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip()
    try:
        if "/" in text:
            numerator, denominator = text.split("/", 1)
            base = float(denominator)
            return None if base == 0 else float(numerator) / base
        return float(text)
    except (ValueError, ZeroDivisionError):
        return None


def _probe_video(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required to verify the rendered MP4, but it is not on PATH.")
    command = [
        ffprobe,
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_frames,duration:format=duration",
        "-of", "json",
        str(path),
    ]
    started = subprocess.run(command, capture_output=True, text=True, timeout=60, check=False)
    if started.returncode != 0:
        raise RuntimeError(
            "ffprobe could not read the rendered MP4: "
            + ((started.stderr or started.stdout or "unknown error").strip()[-600:])
        )
    try:
        info = json.loads(started.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("ffprobe returned invalid JSON.") from exc
    streams = info.get("streams") or []
    if not streams or not isinstance(streams[0], dict):
        raise RuntimeError("ffprobe found no video stream in the rendered MP4.")
    stream = streams[0]
    raw_duration = stream.get("duration") or (info.get("format") or {}).get("duration")
    try:
        duration = float(raw_duration) if raw_duration not in (None, "", "N/A") else None
    except (TypeError, ValueError):
        duration = None
    raw_frames = stream.get("nb_frames")
    try:
        frames = int(raw_frames) if raw_frames not in (None, "", "N/A") else None
    except (TypeError, ValueError):
        frames = None
    return {
        "codec": str(stream.get("codec_name") or ""),
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "fps": _fps_from_probe(stream.get("r_frame_rate")),
        "frames": frames,
        "duration": duration,
    }


class BlenderAnimator(WorkflowStepNode):
    STEP_ID = "BlenderAnimator"
    TITLE = "在 Blender 中生成角色与动作"
    PROMPT = "no need for ext data"
    DEPENDENCIES = ["CharacterRequest", "CharacterLookup", "ActionPlan"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input
        request = dependency_results.get("CharacterRequest")
        lookup = dependency_results.get("CharacterLookup")
        action = dependency_results.get("ActionPlan")
        if request is None or lookup is None or action is None:
            raise ValueError("BlenderAnimator requires CharacterRequest, CharacterLookup and ActionPlan outputs.")
        request_data = request.derived
        lookup_data = lookup.derived
        action_data = action.derived
        found = bool(lookup_data.get("found"))
        appearance = lookup_data.get("appearance")
        if not isinstance(appearance, dict) or not appearance:
            raise ValueError("CharacterLookup output is missing appearance.")
        keyframes = action_data.get("keyframes")
        if not isinstance(keyframes, list) or not keyframes:
            raise ValueError("ActionPlan output is missing keyframes.")
        try:
            width = int(request_data["width"])
            height = int(request_data["height"])
            fps = int(request_data["fps"])
            duration = float(request_data["duration_seconds"])
            frame_count = int(request_data["frame_count"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("CharacterRequest output is missing valid width/height/fps/duration/frame_count.") from exc
        if not (256 <= width <= 1280 and 256 <= height <= 1280 and width % 2 == 0 and height % 2 == 0):
            raise ValueError(f"Unsupported render dimensions from CharacterRequest: {width}x{height}.")
        character_name = str(lookup_data.get("name") or request_data.get("name") or "").strip()
        source_blend = ""
        if found:
            raw_source = str(lookup_data.get("blend_path") or "").strip()
            if not raw_source:
                raise ValueError("CharacterLookup reports a library match but provides no blend_path.")
            candidate = Path(raw_source)
            if not candidate.is_file() or candidate.suffix.lower() != ".blend":
                raise ValueError(f"Library character .blend is missing or invalid: {candidate}")
            source_blend = str(candidate)
        mode = "reuse" if found else "create"
        action_label = str(action_data.get("action_label") or action_data.get("mode") or "").strip()
        needs_seat = bool(action_data.get("needs_seat"))
        space = media_space(self.STEP_ID, session_state)
        blend_target = space.output_path("character_scene", ".blend")
        payload = {
            "mode": mode,
            "source_blend": source_blend,
            "character": {
                "name": character_name,
                "appearance": appearance,
            },
            "action": {
                "mode": str(action_data.get("mode") or ""),
                "preset": str(action_data.get("preset") or ""),
                "label": action_label,
                "needs_seat": needs_seat,
                "keyframes": keyframes,
            },
            "output": {
                "width": width,
                "height": height,
                "fps": fps,
                "duration_seconds": duration,
                "frame_count": frame_count,
                "blend_path": str(blend_target),
            },
        }
        script_asset = space.save_bytes(
            _BLENDER_SCRIPT.encode("utf-8"),
            stem="character_scene_builder",
            ext=".py",
            kind="file",
            mime="text/x-python",
        )
        payload_asset = space.save_bytes(
            json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"),
            stem="character_scene_payload",
            ext=".json",
            kind="file",
            mime="application/json",
        )
        try:
            video_asset = space.blender_render(
                script_asset.abspath,
                is_python_script=True,
                extra_args=[str(payload_asset.abspath)],
                stem="character_action",
                ext=".mp4",
                timeout=600.0,
            )
        except RuntimeError as exc:
            raise RuntimeError(
                "Blender 渲染失败。请确认已设置 UTTER_ENABLE_BLENDER=1，且 UTTER_BLENDER_BIN 指向可用的 Blender "
                f"5.3（或 blender 在 PATH 中）。{exc}"
            ) from exc
        dry_run = bool(space.dry_run)
        if not dry_run:
            if not blend_target.is_file():
                raise RuntimeError(f"Blender finished without producing the requested .blend file: {blend_target}")
            probed = _probe_video(Path(video_asset.abspath))
            if probed["codec"] != "h264":
                raise RuntimeError(f"Rendered MP4 is not H.264 (codec={probed['codec']}).")
            if (probed["width"], probed["height"]) != (width, height):
                raise RuntimeError(
                    f"Rendered video is {probed['width']}x{probed['height']}, expected {width}x{height}."
                )
            if probed["fps"] is None or abs(probed["fps"] - fps) > 0.05:
                raise RuntimeError(f"Rendered video fps {probed['fps']} does not match {fps}.")
            if probed["frames"] is not None and probed["frames"] != frame_count:
                raise RuntimeError(f"Rendered video has {probed['frames']} frames, expected {frame_count}.")
            if probed["duration"] is None or abs(probed["duration"] - duration) > 0.2:
                raise RuntimeError(f"Rendered video duration {probed['duration']} does not match {duration}.")
            video_width = probed["width"]
            video_height = probed["height"]
            video_duration = probed["duration"]
            video_frames = probed["frames"] if probed["frames"] is not None else frame_count
            blend_bytes = blend_target.stat().st_size
            blend_relpath = blend_target.relative_to(space.workflow_root).as_posix()
            codec = probed["codec"]
        else:
            video_width = int(video_asset.width or width)
            video_height = int(video_asset.height or height)
            video_duration = float(video_asset.duration if video_asset.duration is not None else duration)
            video_frames = frame_count
            blend_bytes = 0
            blend_relpath = ""
            codec = "dry-run"

        poster_path = video_asset.poster_abspath
        if poster_path is None or not Path(poster_path).is_file():
            raise RuntimeError("Blender media helper did not produce the required PNG preview/poster.")
        video_path = Path(video_asset.abspath)
        if not video_path.is_file() or video_path.stat().st_size <= 0:
            raise RuntimeError("Rendered MP4 is missing or empty.")
        blend_path_out = "" if dry_run else str(blend_target)
        summary = (
            f"{character_name} · {action_label or action_data.get('mode')} · "
            f"{duration:g} 秒 / {fps} fps / {width}x{height}"
        )
        card = {
            "kind": "video",
            "label": "角色动画已渲染",
            "summary": summary,
            "media": video_asset.relpath,
            "poster": video_asset.poster_relpath,
            "mime": video_asset.mime,
            "duration": video_duration,
            "width": video_width,
            "height": video_height,
        }
        if blend_relpath:
            card["blend"] = blend_relpath
        derived = {
            "video_path": str(video_path),
            "video_relpath": video_asset.relpath,
            "video_mime": video_asset.mime,
            "video_codec": codec,
            "video_width": video_width,
            "video_height": video_height,
            "video_duration": video_duration,
            "video_frames": video_frames,
            "preview_path": str(poster_path),
            "preview_relpath": video_asset.poster_relpath,
            "blend_path": blend_path_out,
            "blend_relpath": blend_relpath,
            "blend_bytes": blend_bytes,
            "duration_seconds": duration,
            "fps": fps,
            "frame_count": frame_count,
            "width": width,
            "height": height,
            "mode": mode,
            "source_blend": source_blend,
            "character_name": character_name,
            "action_label": action_label,
            "action_mode": str(action_data.get("mode") or ""),
            "preset": str(action_data.get("preset") or ""),
            "needs_seat": needs_seat,
            "dry_run": dry_run,
            "script_relpath": script_asset.relpath,
            "payload_relpath": payload_asset.relpath,
        }
        return StepRunOutput(card=card, derived=derived)
