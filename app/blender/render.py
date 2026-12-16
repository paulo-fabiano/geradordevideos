"""Roda no Python do Blender (/opt/blender): lê a cena animada exportada do Three.js e renderiza no Cycles.

uso: render.py cena.jsonl pasta_saida largura altura amostras passo
"""
import json
import os
import sys

import bpy  # precisa vir antes do bmesh
import bmesh  # noqa: I001
from mathutils import Matrix

src, out_dir, W, H, samples, step = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:7])
Y_UP = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def mat4(e):  # Three.js guarda por coluna
    return Y_UP @ Matrix([[e[c * 4 + r] for c in range(4)] for r in range(4)])


def rgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1]


lines = open(src)
look = json.loads(next(lines))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
cy = sc.cycles
cy.device, cy.samples, cy.use_denoising, cy.denoiser = "CPU", samples, True, "OPENIMAGEDENOISE"
cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transparent_max_bounces = 3, 2, 1, 4
cy.use_adaptive_sampling, cy.caustics_reflective, cy.caustics_refractive = True, False, False
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format, sc.render.image_settings.quality = "JPEG", 95
sc.view_settings.view_transform = "Standard"

# céu em degradê para a câmera; luz ambiente suave para a cena
world = bpy.data.worlds.new("w")
sc.world, world.use_nodes = world, True
n, l = world.node_tree.nodes, world.node_tree.links
n.clear()
ramp, win, sep = n.new("ShaderNodeValToRGB"), n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ")
ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[0].position = rgb(look["bot"]), 0.3
ramp.color_ramp.elements[1].color = rgb(look["top"])
amb, sky, path, mix, wo = n.new("ShaderNodeBackground"), n.new("ShaderNodeBackground"), n.new("ShaderNodeLightPath"), n.new("ShaderNodeMixShader"), n.new("ShaderNodeOutputWorld")
amb.inputs[0].default_value = rgb("#8ea4ff" if look["night"] else "#dcebff")
amb.inputs[1].default_value = 0.55 if look["night"] else 0.75
for a, b in ((win.outputs["Window"], sep.inputs[0]), (sep.outputs[1], ramp.inputs[0]), (ramp.outputs[0], sky.inputs[0]), (path.outputs["Is Camera Ray"], mix.inputs[0]),
             (amb.outputs[0], mix.inputs[1]), (sky.outputs[0], mix.inputs[2]), (mix.outputs[0], wo.inputs[0])):
    l.new(a, b)
sun = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
sun.data.energy, sun.data.angle, sun.data.color = (1.8 if look["night"] else 3.2), 0.06, rgb(look["sun"])[:3]
sun.rotation_euler = (0.72, 0, -0.66)
sc.collection.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.sensor_fit, cam.data.clip_end = "VERTICAL", 300
cam.data.angle = 48 * 3.14159265 / 180
sc.collection.objects.link(cam)
sc.camera = cam

mats = {}


def material(emissive, opacity):
    key = (round(emissive, 2), round(opacity, 2))
    if key in mats:
        return mats[key]
    m = mats[key] = bpy.data.materials.new(str(key))
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p, info, outp = n["Principled BSDF"], n.new("ShaderNodeObjectInfo"), n["Material Output"]
    l.new(info.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.6
    p.inputs["Alpha"].default_value = opacity
    if emissive:
        l.new(info.outputs["Color"], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = emissive * 1.6
    if look["fog"]:  # névoa ao longe, como no original
        cd, mr, fog, mx = n.new("ShaderNodeCameraData"), n.new("ShaderNodeMapRange"), n.new("ShaderNodeEmission"), n.new("ShaderNodeMixShader")
        mr.inputs[1].default_value, mr.inputs[2].default_value = 30, 75
        fog.inputs[0].default_value = rgb(look["bot"])
        for a, b in ((cd.outputs["View Distance"], mr.inputs[0]), (mr.outputs[0], mx.inputs[0]), (p.outputs[0], mx.inputs[1]), (fog.outputs[0], mx.inputs[2]), (mx.outputs[0], outp.inputs[0])):
            l.new(a, b)
    return m


objs = {}


def add(d):
    v = [tuple(d["pos"][i:i + 3]) for i in range(0, len(d["pos"]), 3)]
    me = bpy.data.meshes.new("m")
    me.from_pydata(v, [], [(i, i + 1, i + 2) for i in range(0, len(v), 3)])
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.dissolve_limit(bm, angle_limit=0.02, verts=bm.verts, edges=bm.edges)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("o", me)
    me.materials.append(material(d["emissive"], d["opacity"]))
    size = min(max(o.dimensions), 2)
    if min(o.dimensions) > 0.05 and len(me.polygons) < 40:  # cantos suavizados pegam a luz
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.angle_limit = min(0.035, min(o.dimensions) * 0.15, size * 0.05), 2, 0.6
    o.visible_shadow = d["shadow"]
    sc.collection.objects.link(o)
    objs[d["id"]] = o


for line in lines:
    d = json.loads(line)
    for m in d["meshes"]:
        add(m)
    for i, e, c in d["moves"]:
        objs[i].matrix_world, objs[i].color, objs[i].hide_render = mat4(e), (*c, 1), False
    for i in d["hidden"]:
        objs[i].hide_render = True
    cam.matrix_world = mat4(d["cam"])
    sc.render.filepath = os.path.join(out_dir, "blender_tmp.jpg")
    bpy.ops.render.render(write_still=True)
    final = [os.path.join(out_dir, f"{d['f'] + k:06d}.jpg") for k in range(step)]
    for extra in final[1:]:
        if os.path.exists(extra):
            os.unlink(extra)
        os.link(sc.render.filepath, extra)
    os.rename(sc.render.filepath, final[0])
