"""Reusable Blender 4.5.9 LTS EEVEE Next headless 3D title/stage template."""

import argparse
import math
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--w", type=int, default=1080)
ap.add_argument("--h", type=int, default=1920)
ap.add_argument("--frames", type=int, default=1)
args = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = args.w
scene.render.resolution_y = args.h
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = args.frames

# Dark warm studio world
world = bpy.data.worlds.new("StudioWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.04, 0.025, 0.015, 1.0)

# Sculpted metallic golden emblem torus
bpy.ops.mesh.primitive_torus_add(major_radius=1.15, minor_radius=0.22, major_segments=64, minor_segments=32, location=(0, 0, 0))
obj = bpy.context.active_object
bpy.ops.object.shade_smooth()
mat = bpy.data.materials.new("SaffronGold")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.95, 0.68, 0.14, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.92
    bsdf.inputs["Roughness"].default_value = 0.24
obj.data.materials.append(mat)
obj.rotation_euler = (0.4, 0.0, 0.0)
obj.keyframe_insert(data_path="rotation_euler", frame=1)
obj.rotation_euler = (0.4, math.pi * 0.6, math.pi * 0.5)
obj.keyframe_insert(data_path="rotation_euler", frame=max(2, args.frames))

# Warm key + cool rim lighting
bpy.ops.object.light_add(type="AREA", location=(3.0, -3.5, 3.0))
key = bpy.context.active_object
key.data.energy = 320
key.data.color = (1.0, 0.86, 0.65)
bpy.ops.object.light_add(type="POINT", location=(-3.0, 2.5, 1.8))
rim = bpy.context.active_object
rim.data.energy = 140
rim.data.color = (0.55, 0.78, 1.0)

# Camera
bpy.ops.object.camera_add(location=(0, -6.2, 1.1))
cam = bpy.context.active_object
cam.rotation_euler = (math.radians(80), 0, 0)
scene.camera = cam

if args.frames <= 1:
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = args.out
    bpy.ops.render.render(write_still=True)
else:
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = args.out
    bpy.ops.render.render(animation=True)
