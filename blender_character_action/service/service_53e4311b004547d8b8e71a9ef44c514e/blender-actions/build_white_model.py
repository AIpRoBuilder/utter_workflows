"""Build the shared white mannequin action rig (v6).

Reference: the 2D safe standard full-body mannequin system from
ai-pose-gallery-zh. This script keeps the existing CTRL_* hierarchy and rest
metadata, removes every character appearance object, and rebuilds an uncoloured
woman's proportions mannequin: roughly 7.3 heads tall, slender neck, narrow
waist, female torso/hip volumes, articulated ball joints, small hands/feet and a
neutral head guide cross. No gallery image is copied or embedded.

Run from the source character rig:
  Blender --background --factory-startup characters/char_ec04eb6435/char_ec04eb6435.blend \
    --python blender-actions/build_white_model.py -- <output.blend>
It also works from the previous clean white model.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

WHITE = (0.86, 0.86, 0.86)
GROUND = (0.40, 0.40, 0.40)
BACKDROP = (0.55, 0.55, 0.55)
PLATFORM = (0.49, 0.49, 0.49)
STOOL = (0.82, 0.82, 0.82)


def make_material(name, color, roughness=0.55, metallic=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    mat.diffuse_color = (*color, 1.0)
    return mat


def new_mesh_obj(name, verts, faces, parent, material, *, subsurf=1, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    if parent is not None:
        obj.parent = parent
        obj.matrix_world = Matrix.Identity(4)
    if subsurf:
        mod = obj.modifiers.new("SoftSubdivision", "SUBSURF")
        mod.levels = subsurf
        mod.render_levels = subsurf
    return obj


def loft(rings, segments=32, close_caps=True):
    verts = []
    faces = []
    for center, u, v, rx, ry in rings:
        for j in range(segments):
            angle = 2.0 * math.pi * j / segments
            verts.append(tuple(center + u * (rx * math.cos(angle)) + v * (ry * math.sin(angle))))
    for r in range(len(rings) - 1):
        base = r * segments
        nxt = (r + 1) * segments
        for j in range(segments):
            j2 = (j + 1) % segments
            faces.append((base + j, base + j2, nxt + j2, nxt + j))
    if close_caps:
        bottom_index = len(verts)
        verts.append(tuple(rings[0][0]))
        top_index = len(verts)
        verts.append(tuple(rings[-1][0]))
        for j in range(segments):
            j2 = (j + 1) % segments
            faces.append((bottom_index, j2, j))
            top_base = (len(rings) - 1) * segments
            faces.append((top_index, top_base + j, top_base + j2))
    return verts, faces


def vertical_loft(name, sections, parent, material, *, segments=32, subsurf=1):
    """sections: (z, center_y, rx, ry); x center is zero."""
    rings = []
    x = Vector((1, 0, 0))
    y = Vector((0, 1, 0))
    for z, cy, rx, ry in sections:
        rings.append((Vector((0.0, cy, z)), x, y, rx, ry))
    verts, faces = loft(rings, segments)
    return new_mesh_obj(name, verts, faces, parent, material, subsurf=subsurf)


def axis_frame(axis, hint=None):
    axis = Vector(axis).normalized()
    if hint is None:
        hint = Vector((0, 1, 0))
    if abs(axis.dot(hint)) > 0.9:
        hint = Vector((1, 0, 0))
    u = axis.cross(hint).normalized()
    v = axis.cross(u).normalized()
    return axis, u, v


def limb(name, p0, p1, sections, parent, material, *, segments=24, subsurf=1, hint=None, frame=None):
    """Tapered tube. sections: (t, radius_along_u, radius_along_v, optional offset_u, offset_v)."""
    p0 = Vector(p0)
    p1 = Vector(p1)
    axis = (p1 - p0).normalized()
    if frame is None:
        _, u, v = axis_frame(axis, hint=hint)
    else:
        u, v = frame
    length = (p1 - p0).length
    rings = []
    for item in sections:
        t, ru, rv = item[0], item[1], item[2]
        ou = item[3] if len(item) > 3 else 0.0
        ov = item[4] if len(item) > 4 else 0.0
        center = p0 + axis * (t * length) + u * ou + v * ov
        rings.append((center, u, v, ru, rv))
    verts, faces = loft(rings, segments)
    return new_mesh_obj(name, verts, faces, parent, material, subsurf=subsurf)


def ellipsoid(name, center, radii, parent, material, *, segments=32, rings=16, subsurf=0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0)
    cx, cy, cz = center
    rx, ry, rz = radii
    for vertex in bm.verts:
        vertex.co = Vector((cx + vertex.co.x * rx, cy + vertex.co.y * ry, cz + vertex.co.z * rz))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if parent is not None:
        obj.parent = parent
        obj.matrix_world = Matrix.Identity(4)
    if subsurf:
        mod = obj.modifiers.new("SoftSubdivision", "SUBSURF")
        mod.levels = subsurf
        mod.render_levels = subsurf
    return obj


def face_cross_material():
    mat = bpy.data.materials.get("WM_GuideGray")
    if mat is None:
        mat = make_material("WM_GuideGray", (0.13, 0.13, 0.13), roughness=0.65)
    return mat


def face_surface_y(z, x=0.0, sections=None):
    sections = sections or [
        (1.500, -0.015, 0.040, 0.048), (1.520, -0.012, 0.058, 0.069),
        (1.550, -0.007, 0.071, 0.084), (1.590, -0.002, 0.081, 0.095),
        (1.630, 0.000, 0.086, 0.100), (1.670, 0.002, 0.081, 0.095),
        (1.705, 0.002, 0.068, 0.080), (1.730, 0.002, 0.047, 0.056),
        (1.742, 0.001, 0.018, 0.022),
    ]
    for index in range(len(sections) - 1):
        a = sections[index]
        b = sections[index + 1]
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0]) if b[0] != a[0] else 0.0
            cy = a[1] + (b[1] - a[1]) * t
            rx = a[2] + (b[2] - a[2]) * t
            ry = a[3] + (b[3] - a[3]) * t
            return cy - ry * math.sqrt(max(0.0, 1.0 - (x / rx) ** 2))
    return 0.0


def polyline(name, points, parent, material, *, depth=0.0012):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = depth
    curve.bevel_resolution = 1
    curve.resolution_u = 1
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for index, point in enumerate(points):
        spline.points[index].co = (*point, 1.0)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    obj.parent = parent
    obj.matrix_world = Matrix.Identity(4)
    return obj


def fuse_objects(objs, name, *, voxel=0.006):
    """Join same-parent overlapping forms and voxel-fuse them into one skin."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    for mod in list(obj.modifiers):
        obj.modifiers.remove(mod)
    remesh = obj.modifiers.new("VoxelFuse", "REMESH")
    remesh.mode = "VOXEL"
    remesh.voxel_size = voxel
    remesh.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=remesh.name)
    smooth = obj.modifiers.new("SmoothFuse", "SMOOTH")
    smooth.factor = 0.45
    smooth.iterations = 3
    bpy.ops.object.modifier_apply(modifier=smooth.name)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.data.materials.clear()
    obj.data.materials.append(bpy.data.materials.get("WM_WhiteMannequin") or bpy.data.materials[0])
    return obj


def build_body():
    white = make_material("WM_WhiteMannequin", WHITE, roughness=0.48)
    root = bpy.data.objects["CTRL_root"]
    pelvis = bpy.data.objects["CTRL_pelvis"]
    spine = bpy.data.objects["CTRL_spine"]
    head = bpy.data.objects["CTRL_head"]
    controls = {name: bpy.data.objects[name] for name in (
        "CTRL_upper_arm_R", "CTRL_forearm_R", "CTRL_hand_R",
        "CTRL_upper_arm_L", "CTRL_forearm_L", "CTRL_hand_L",
        "CTRL_thigh_R", "CTRL_shin_R", "CTRL_foot_R",
        "CTRL_thigh_L", "CTRL_shin_L", "CTRL_foot_L",
    )}

    # Head: a calm oval with a small nose and a softer jaw (no eyes/hair/ears).
    vertical_loft("WM_head", [
        (1.500, -0.015, 0.040, 0.048),
        (1.520, -0.012, 0.058, 0.069),
        (1.550, -0.007, 0.071, 0.084),
        (1.590, -0.002, 0.081, 0.095),
        (1.630, 0.000, 0.086, 0.100),
        (1.670, 0.002, 0.081, 0.095),
        (1.705, 0.002, 0.068, 0.080),
        (1.730, 0.002, 0.047, 0.056),
        (1.742, 0.001, 0.018, 0.022),
    ], head, white, segments=40, subsurf=1)

    # Small neutral ears, flush with the head.
    for side, x in (("L", 0.080), ("R", -0.080)):
        ellipsoid(f"WM_ear_{side}", (x, 0.006, 1.626), (0.013, 0.024, 0.034), head, white, segments=20, rings=10)

    # Neck.
    neck = vertical_loft("WM_neck", [
        (1.415, 0.0, 0.056, 0.053),
        (1.455, 0.0, 0.050, 0.049),
        (1.500, 0.0, 0.043, 0.043),
        (1.535, 0.0, 0.041, 0.042),
    ], spine, white, segments=28, subsurf=0)

    # Ribcage/waist. Widths taper to a waist, chest lifts under the bust.
    vertical_loft("WM_torso", [
        (1.000, 0.000, 0.098, 0.083),
        (1.035, 0.002, 0.099, 0.084),
        (1.070, 0.004, 0.105, 0.086),
        (1.105, 0.003, 0.113, 0.090),
        (1.145, 0.002, 0.124, 0.095),
        (1.190, 0.000, 0.145, 0.104),
        (1.235, -0.002, 0.158, 0.113),
        (1.280, -0.004, 0.168, 0.120),
        (1.320, -0.003, 0.171, 0.121),
        (1.355, -0.001, 0.161, 0.115),
        (1.385, 0.000, 0.147, 0.105),
        (1.410, 0.001, 0.124, 0.092),
        (1.430, 0.001, 0.094, 0.075),
        (1.442, 0.000, 0.056, 0.054),
    ], spine, white, segments=48, subsurf=0)

    # Bust (kept soft and modest, like the reference mannequin's volumes).
    bust_objects = []
    for side, x in (("L", 0.086), ("R", -0.086)):
        bust_objects.append(ellipsoid(f"WM_bust_{side}", (x, -0.067, 1.292), (0.074, 0.063, 0.083), spine, white, segments=28, rings=16))

    # Collarbones: two subtle strips below the neck.
    collar_objects = []
    for side, sign in (("L", 1.0), ("R", -1.0)):
        collar_objects.append(limb(f"WM_clavicle_{side}", (sign * 0.018, -0.100, 1.405), (sign * 0.128, -0.071, 1.397),
             [(0.0, 0.007, 0.006), (0.55, 0.008, 0.007), (1.0, 0.006, 0.005)], spine, white,
             segments=12, subsurf=0, hint=Vector((0, 0, 1))))
    # Trapezius slopes from neck to shoulders.
    trap_objects = []
    for side, sign in (("L", 1.0), ("R", -1.0)):
        trap_objects.append(limb(f"WM_trapezius_{side}", (sign * 0.028, 0.002, 1.438), (sign * 0.166, 0.002, 1.386),
             [(0.0, 0.026, 0.024), (0.45, 0.036, 0.033), (1.0, 0.053, 0.046)], spine, white,
             segments=20, subsurf=0, hint=Vector((0, 0, 1))))
    torso_obj = bpy.data.objects["WM_torso"]
    fuse_objects([torso_obj, neck, *bust_objects, *collar_objects, *trap_objects], "WM_torso_fused", voxel=0.006)

    # Reference-style head guidance cross, very thin and neutral gray.
    guide = face_cross_material()
    head_sections = [
        (1.500, -0.015, 0.040, 0.048), (1.520, -0.012, 0.058, 0.069),
        (1.550, -0.007, 0.071, 0.084), (1.590, -0.002, 0.081, 0.095),
        (1.630, 0.000, 0.086, 0.100), (1.670, 0.002, 0.081, 0.095),
        (1.705, 0.002, 0.068, 0.080), (1.730, 0.002, 0.047, 0.056),
        (1.742, 0.001, 0.018, 0.022),
    ]
    vertical_points = []
    for index in range(1, 35):
        z = 1.522 + (1.705 - 1.520) * (index / 34.0)
        vertical_points.append((0.0, face_surface_y(z, 0.0, head_sections) - 0.0015, z))
    polyline("WM_head_cross_vertical", vertical_points, head, guide, depth=0.00135)
    horizontal_points = []
    for index in range(-12, 13):
        x = 0.064 * (index / 12.0)
        y = face_surface_y(1.632, x, head_sections) - 0.0015
        horizontal_points.append((x, y, 1.632))
    polyline("WM_head_cross_horizontal", horizontal_points, head, guide, depth=0.00135)

    # Pelvis/hips and glutes.
    pelvis_obj = vertical_loft("WM_pelvis", [
        (0.885, 0.012, 0.155, 0.112),
        (0.900, 0.010, 0.180, 0.122),
        (0.915, 0.008, 0.193, 0.127),
        (0.945, 0.005, 0.190, 0.126),
        (0.970, 0.003, 0.163, 0.112),
        (0.995, 0.001, 0.118, 0.092),
        (1.020, 0.000, 0.090, 0.076),
    ], pelvis, white, segments=40, subsurf=0)
    glute_objects = []
    for side, x in (("L", 0.074), ("R", -0.074)):
        glute_objects.append(ellipsoid(f"WM_glute_{side}", (x, 0.075, 0.895), (0.084, 0.080, 0.112), pelvis, white, segments=28, rings=16))
    fuse_objects([pelvis_obj, *glute_objects], "WM_pelvis_fused", voxel=0.006)

    # Legs.
    for side, x in (("L", 0.100), ("R", -0.100)):
        thigh = controls[f"CTRL_thigh_{side}"]
        shin = controls[f"CTRL_shin_{side}"]
        foot = controls[f"CTRL_foot_{side}"]
        hip = Vector((x, 0, 0.880))
        knee = Vector((x, 0, 0.480))
        ankle = Vector((x, 0, 0.110))
        ellipsoid(f"WM_hipjoint_{side}", hip, (0.068, 0.078, 0.078), thigh, white, segments=28, rings=16)
        limb(f"WM_thigh_{side}", hip, knee, [
            (0.00, 0.097, 0.099), (0.15, 0.091, 0.095), (0.40, 0.080, 0.084),
            (0.65, 0.068, 0.074), (0.85, 0.059, 0.064), (1.00, 0.053, 0.057),
        ], thigh, white, segments=32, subsurf=1)
        ellipsoid(f"WM_knee_{side}", knee, (0.052, 0.056, 0.056), shin, white, segments=24, rings=14)
        limb(f"WM_shin_{side}", knee, ankle, [
            (0.00, 0.052, 0.056, 0.0, 0.0), (0.12, 0.056, 0.062, 0.0, 0.0),
            (0.30, 0.064, 0.073, 0.0, 0.007), (0.50, 0.055, 0.062, 0.0, 0.005),
            (0.72, 0.041, 0.045, 0.0, 0.0), (0.90, 0.034, 0.038, 0.0, 0.0),
            (1.00, 0.032, 0.035, 0.0, 0.0),
        ], shin, white, segments=28, subsurf=1)
        ellipsoid(f"WM_ankle_{side}", ankle, (0.034, 0.044, 0.034), foot, white, segments=24, rings=14)
        ellipsoid(f"WM_foot_{side}", (x, -0.045, 0.038), (0.053, 0.112, 0.036), foot, white, segments=32, rings=16)
        ellipsoid(f"WM_heel_{side}", (x, 0.042, 0.033), (0.045, 0.045, 0.033), foot, white, segments=24, rings=14)
        side_sign = 1.0 if side == "L" else -1.0
        toes = [
            (-0.034, -0.153, 0.016, 0.038, 0.019),
            (-0.017, -0.160, 0.013, 0.036, 0.017),
            (0.000, -0.158, 0.011, 0.033, 0.015),
            (0.016, -0.150, 0.0095, 0.030, 0.014),
            (0.031, -0.139, 0.008, 0.025, 0.012),
        ]
        for index, (dx, dy, rxx, ryy, rzz) in enumerate(toes):
            ellipsoid(f"WM_toe_{side}_{index}", (x + side_sign * dx, dy, 0.029), (rxx, ryy, rzz), foot, white, segments=18, rings=10)

    # Arms, shoulder caps, elbow/wrist joints and hands.
    for side, sign in (("L", 1.0), ("R", -1.0)):
        upper = controls[f"CTRL_upper_arm_{side}"]
        forearm = controls[f"CTRL_forearm_{side}"]
        hand = controls[f"CTRL_hand_{side}"]
        shoulder = upper.matrix_world.translation.copy()
        elbow = forearm.matrix_world.translation.copy()
        wrist = hand.matrix_world.translation.copy()
        ellipsoid(f"WM_shoulder_{side}", shoulder, (0.055, 0.059, 0.058), upper, white, segments=28, rings=16)
        limb(f"WM_upper_arm_{side}", shoulder, elbow, [
            (0.00, 0.055, 0.057), (0.16, 0.052, 0.054), (0.40, 0.047, 0.049),
            (0.70, 0.041, 0.043), (0.90, 0.036, 0.038), (1.00, 0.034, 0.036),
        ], upper, white, segments=28, subsurf=1)
        ellipsoid(f"WM_elbow_{side}", elbow, (0.035, 0.038, 0.037), forearm, white, segments=24, rings=14)
        limb(f"WM_forearm_{side}", elbow, wrist, [
            (0.00, 0.035, 0.037), (0.22, 0.034, 0.036), (0.55, 0.031, 0.032),
            (0.82, 0.027, 0.028), (1.00, 0.025, 0.026),
        ], forearm, white, segments=28, subsurf=1)
        ellipsoid(f"WM_wrist_{side}", wrist, (0.028, 0.030, 0.028), hand, white, segments=22, rings=12)

        arm_dir = (wrist - elbow).normalized()
        inward = Vector((-sign, 0, 0))
        inward = (inward - arm_dir * arm_dir.dot(inward)).normalized()
        width_axis = arm_dir.cross(inward).normalized()
        palm_start = wrist + arm_dir * 0.014
        palm_end = wrist + arm_dir * 0.108
        palm_rings = []
        for t, rw, rt in ((0.0, 0.018, 0.014), (0.25, 0.029, 0.017), (0.62, 0.037, 0.018), (0.92, 0.034, 0.015)):
            center = palm_start.lerp(palm_end, t)
            palm_rings.append((center, width_axis, inward, rw, rt))
        verts, faces = loft(palm_rings, 20)
        new_mesh_obj(f"WM_palm_{side}", verts, faces, hand, white, subsurf=1)

        # Four fingers, gently curled toward the palm; the thumb sits on the front side.
        front_sign = 1.0 if width_axis.dot(Vector((0, -1, 0))) >= 0 else -1.0
        finger_specs = [
            (-0.026, 0.074, 0.0090), (-0.009, 0.081, 0.0095),
            (0.008, 0.074, 0.0090), (0.025, 0.064, 0.0080),
        ]
        for index, (spread, length, radius) in enumerate(finger_specs):
            base = wrist + arm_dir * 0.102 + width_axis * spread
            direction = (arm_dir + inward * 0.10 + width_axis * (spread * 2.2)).normalized()
            mid = base + direction * (length * 0.58) + inward * 0.004
            tip = base + direction * length + inward * 0.010
            limb(f"WM_finger_{side}_{index}_a", base, mid,
                 [(0.0, radius, radius * 0.92), (0.55, radius * 0.86, radius * 0.80), (1.0, radius * 0.76, radius * 0.72)],
                 hand, white, segments=14, subsurf=1, hint=width_axis)
            dir2 = (tip - mid).normalized()
            limb(f"WM_finger_{side}_{index}_b", mid, tip,
                 [(0.0, radius * 0.76, radius * 0.72), (0.5, radius * 0.64, radius * 0.60), (1.0, radius * 0.52, radius * 0.50)],
                 hand, white, segments=14, subsurf=1, hint=width_axis)
            ellipsoid(f"WM_finger_{side}_{index}_cap", tip, (radius * 0.52, radius * 0.52, radius * 0.52), hand, white, segments=16, rings=8)
        thumb_base = wrist + arm_dir * 0.045 + width_axis * (front_sign * 0.028) + inward * 0.006
        thumb_mid = thumb_base + (arm_dir * 0.55 + width_axis * (front_sign * 0.30) + inward * 0.15).normalized() * 0.036
        thumb_tip = thumb_mid + (arm_dir * 0.75 + inward * 0.30 + width_axis * (front_sign * 0.10)).normalized() * 0.030
        limb(f"WM_thumb_{side}_a", thumb_base, thumb_mid,
             [(0.0, 0.013, 0.012), (1.0, 0.010, 0.009)], hand, white, segments=16, subsurf=1)
        limb(f"WM_thumb_{side}_b", thumb_mid, thumb_tip,
             [(0.0, 0.010, 0.009), (1.0, 0.007, 0.006)], hand, white, segments=16, subsurf=1)

    # Root scale is used by the workflow's framing and by some action offsets.
    root.scale = (1.0, 1.0, 1.0)


def neutralise_stage():
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    white = make_material("WM_WhiteMannequin", WHITE, roughness=0.48)
    floor = make_material("WM_NeutralGround", GROUND, roughness=0.82)
    backdrop = make_material("WM_NeutralBackdrop", BACKDROP, roughness=0.88)
    platform = make_material("WM_NeutralPlatform", PLATFORM, roughness=0.70)
    stool_mat = make_material("WM_WhiteStool", STOOL, roughness=0.60)
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        obj.data.materials.clear()
        if obj.name.startswith("STAGE_ground"):
            mat = floor
        elif obj.name.startswith("STAGE_backdrop"):
            mat = backdrop
        elif obj.name.startswith("STAGE_platform"):
            mat = platform
        elif obj.name.startswith("MESH_stool"):
            mat = stool_mat
        else:
            mat = white
        obj.data.materials.append(mat)
        for poly in obj.data.polygons:
            poly.use_smooth = True
    for light in bpy.data.lights:
        light.color = (1.0, 1.0, 1.0)
        light.energy = {"LIGHT_key": 650.0, "LIGHT_fill": 360.0, "LIGHT_rim": 560.0}.get(light.name, light.energy)
    world = bpy.context.scene.world
    if world and world.use_nodes:
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.36, 0.36, 0.36, 1.0)
            bg.inputs[1].default_value = 0.42
    # Clean new geometry's leftover materials.
    for mat in list(bpy.data.materials):
        if mat.name.startswith("WM_") and mat.users == 0:
            bpy.data.materials.remove(mat)


def frame_camera():
    scene = bpy.context.scene
    camera = scene.camera or bpy.data.objects.get("STAGE_camera")
    height = 1.80
    frame_height = max(2.6, height + 0.8)
    target = Vector((0, 0, height * 0.5 + 0.1))
    direction = Vector((-2.4, -6.0, 0.9)).normalized()
    distance = frame_height * 85.0 / 36.0
    camera.data.lens = 85
    camera.data.sensor_width = 36
    camera.data.sensor_height = 36
    camera.data.sensor_fit = "VERTICAL"
    camera.location = target + direction * distance
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not args:
        raise RuntimeError("Usage: ... -- <output.blend>")
    out = Path(args[0]).expanduser().resolve()

    scene = bpy.context.scene
    # Keep only the stage, stool, controls, camera and lights.
    for obj in list(bpy.data.objects):
        object_name = obj.name
        if object_name.startswith("MESH_") and not object_name.startswith("MESH_stool"):
            bpy.data.objects.remove(obj, do_unlink=True)
        elif object_name.startswith("STAGE_ring"):
            bpy.data.objects.remove(obj, do_unlink=True)
    for obj in bpy.data.objects:
        if obj.animation_data:
            obj.animation_data_clear()
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    for obj in bpy.data.objects:
        if obj.name.startswith("CTRL_"):
            if "utter_rest_location" in obj:
                obj.location = obj["utter_rest_location"]
            if "utter_rest_rotation" in obj:
                obj.rotation_mode = "XYZ"
                obj.rotation_euler = obj["utter_rest_rotation"]
    bpy.context.view_layer.update()
    root = bpy.data.objects.get("CTRL_root")
    if root is None:
        raise RuntimeError("CTRL_root missing")
    root.scale = (1.0, 1.0, 1.0)
    # The source character may be saved with a non-unit scale (here the prior
    # camera rig had 0.933). Make sure all parent matrices are recalculated
    # before the new meshes are parented, otherwise early parts inherit the
    # old inverse scale and the torso/head drift.
    bpy.context.view_layer.update()

    neutralise_stage()
    build_body()
    frame_camera()
    stool = bpy.data.objects.get("PROP_stool")
    if stool is not None:
        for obj in [stool] + list(stool.children_recursive):
            obj.hide_render = True
    scene.frame_set(1)
    scene["utter_white_model"] = True
    scene["utter_mannequin_version"] = "v6"
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out), check_existing=False)
    print("WHITE_MODEL_V6_SAVED", out)
    print("OBJECTS", len(bpy.data.objects))


if __name__ == "__main__":
    main()
