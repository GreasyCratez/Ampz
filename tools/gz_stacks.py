"""gz_stacks.py - the pictures of the amps, the cabinets and the guitar bodies, modelled and rendered in Blender 5.x.

    blender -b -P tools/gz_stacks.py -- heads|cabs|bodies [--only N] [--draft]

Writes tools/chassis/<kind>_<n>.png (390 px wide); gz_skin.py stacks them into film strips. Everything is modelled here
from boxes and turned parts; the shapes are generic to their kind and carry no maker's name, logo or trade dress text.
"""
import math
import os
import random
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gz_blend import ARGS, DRAFT, OUT, finish, grain, lamp, lathe, material, setup_scene, srgb, cloth, tolex, wood  # noqa: E402

KIND = next(a for a in ARGS if a in ("heads", "cabs", "bodies"))
ONLY = [int(b) for a, b in zip(ARGS, ARGS[1:]) if a == "--only"]
SIZE = {"heads": (390, 150), "cabs": (390, 300), "bodies": (390, 450)}[KIND]
W, H = SIZE[0] / 100.0, SIZE[1] / 100.0
SC = None


# ---- front-view modelling: x to the right, z up, y away from the viewer --------------------------------------------------
def block(x0, z0, x1, z1, y, depth, mat, bevel=0.03, seg=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, y + depth / 2, (z0 + z1) / 2))
    o = bpy.context.object
    o.dimensions = (x1 - x0, depth, z1 - z0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, "Block", mat, bevel, seg)


def turned(x, z, y, profile, mat, hollow=False, **k):
    """A turned part whose axis points at the viewer; the profile's heights grow towards us. hollow: a ring, no lids."""
    o = lathe(SC, "Turned", x, y, z, profile, mat, **k)
    if hollow:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if len(f.verts) > 4], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    o.rotation_euler = (math.pi / 2, 0, 0)
    return o


def upright(x, y, z, profile, mat, **k):
    return lathe(SC, "Upright", x, y, z, profile, mat, **k)


def ball(x, y, z, r, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=r, location=(x, y, z))
    o = bpy.context.object
    o.scale = scale
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


def tube(points, r, mat):
    c = bpy.data.curves.new("Tube", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u = "3D", r, 6, 16
    s = c.splines.new("BEZIER")
    s.bezier_points.add(len(points) - 1)
    for p, q in zip(s.bezier_points, points):
        p.co = q
        p.handle_left_type = p.handle_right_type = "AUTO"
    o = bpy.data.objects.new("Tube", c)
    SC.collection.objects.link(o)
    c.materials.append(mat)
    return o


def plate(outline, y, depth, mat, bevel=0.03, hole=None):
    """A flat shape cut from a closed outline of (x, z), facing the viewer."""
    c = bpy.data.curves.new("Plate", "CURVE")
    c.dimensions, c.fill_mode, c.extrude, c.bevel_depth, c.bevel_resolution = "2D", "BOTH", depth / 2 - bevel, bevel, 4
    loops = [outline]
    if hole:
        hx, hz, hr = hole
        loops.append([(hx + hr * math.cos(a * math.tau / 72), hz + hr * math.sin(a * math.tau / 72)) for a in range(72)])
    for loop in loops:
        s = c.splines.new("POLY")
        s.points.add(len(loop) - 1)
        for p, (x, z) in zip(s.points, loop):
            p.co = (x, z, 0, 1)
        s.use_cyclic_u = True
    o = bpy.data.objects.new("Plate", c)
    o.rotation_euler = (math.pi / 2, 0, 0)
    o.location = (0, y + depth / 2, 0)
    SC.collection.objects.link(o)
    c.materials.append(mat)
    return o


def tweed(name="Tweed"):
    m = cloth(name, (222, 184, 112), (150, 104, 48), 26, 1.0, 0.62, 0.7)
    return grain(m, 300, 0.25)


def speaker(x, z, r, y, cone=(58, 50, 44), dust=(40, 36, 34), metal=(120, 122, 126), torn=False):
    ring = material("Basket", srgb(metal), 1.0, 0.35)
    paper = grain(material("Cone", srgb(cone), 0.0, 0.85), 160, 0.3)
    dark = material("Surround", srgb((22, 21, 21)), 0.0, 0.6)
    cap = material("Dust cap", srgb(dust), 0.0, 0.5, 0.2)
    turned(x, z, y, [(0, r, 0), (.05, r, 0), (.055, .93 * r, 0), (.03, .90 * r, 0)], ring, hollow=True)
    turned(x, z, y - .012, [(.02, .92 * r, 0), (.045, .87 * r, 0), (.02, .81 * r, 0), (.0, .80 * r, 0)], dark, hollow=True)
    # the cone falls away from us: drawn as an open dish
    bm = bmesh.new()
    prev = None
    for k in range(9):
        t = k / 8.0
        rr, dep = r * (.82 - .56 * t), .30 * r * math.sin(t * math.pi / 2)
        loop = [bm.verts.new((x + rr * math.cos(a * math.tau / 96), y - .02 + dep, z + rr * math.sin(a * math.tau / 96))) for a in range(96)]
        if prev:
            for i in range(96):
                if torn and 8 <= i <= 12 and k < 7:
                    continue
                if torn and 50 <= i <= 51 and k < 5:
                    continue
                bm.faces.new((prev[i], prev[(i + 1) % 96], loop[(i + 1) % 96], loop[i]))
        prev = loop
    me = bpy.data.meshes.new("Cone")
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new("Cone", me)
    SC.collection.objects.link(o)
    me.materials.append(paper)
    ball(x, y + .20 * r, z, .27 * r, cap, (1, .55, 1))
    if not torn:
        for q in (.44, .60, .72):
            turned(x, z, y - .02 + .30 * r * math.sin((.82 - q) / .56 * math.pi / 2), [(0, q * r, 0), (.006, (q - .012) * r, 0), (0, (q - .024) * r, 0)], dark, hollow=True, seg=120)


BLACK, CHROME, GOLD, IVORY = (24, 23, 24), (206, 208, 212), (206, 166, 88), (236, 226, 200)
ORANGE = (240, 100, 20)


def metal(c, rough=0.25):
    return material("Metal", srgb(c), 1.0, rough)


def paint(c, rough=0.4, coat=0.2):
    return material("Paint", srgb(c), 0.0, rough, coat, 0.35)


def glow(c, power):
    m = material("Glow", srgb(c), 0.0, 0.5)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (*srgb(c), 1)
    p.inputs["Emission Strength"].default_value = power
    return m


def glassy(c=(230, 240, 238), alpha=0.16, rough=0.05):
    m = material("Glass", srgb(c), 0.0, rough, 0.6, 0.8)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
    return m


def cabinet(w, h, skin, front, layout, trim=None, frame=.13, angled=False, foot=True, cone=(58, 50, 44), corners=None, d=1.0, top=None):
    """A loudspeaker cabinet: a covered box, a baffle set back in it, speakers, cloth, piping, corners."""
    x0, x1 = -w / 2, w / 2
    z0 = .06 if foot else 0
    if foot:
        for x in (x0 + .2, x1 - .2):
            block(x - .09, 0, x + .09, .07, .15, .3, paint(BLACK, .7, 0))
    for q in ((x0, z0, x0 + frame, h), (x1 - frame, z0, x1, h), (x0, z0, x1, z0 + frame), (x0, h - frame, x1, h)):
        block(*q, 0, d, skin, .045, 6)
    block(x0 + .02, z0 + .02, x1 - .02, h - .02, .35, .2, paint((14, 13, 13), .8, 0), 0)
    for sx, sz, r in layout:
        speaker(sx, z0 + (h - z0) * sz, r, .22, cone)
    a, b, c, e = x0 + frame, z0 + frame, x1 - frame, h - frame
    block(a, b, c, e, .10, .012, front, 0)
    if trim:
        t = .022
        for q in ((a, b, a + t, e), (c - t, b, c, e), (a, b, c, b + t), (a, e - t, c, e)):
            block(*q, .06, .05, trim, .008, 3)
    if corners:
        for x in (x0, x1):
            for z in (z0, h):
                sx, sz = (1 if x < 0 else -1), (1 if z < h / 2 else -1)
                block(min(x - sx * .012, x + sx * .17), min(z - sz * .012, z + sz * .17), max(x - sx * .012, x + sx * .17), max(z - sz * .012, z + sz * .17), -.015, .16, corners, .04, 5)


def two(w, r):
    return [(-w, .5, r), (w, .5, r)]


def four(w, a, b, r):
    return [(-w, a, r), (w, a, r), (-w, b, r), (w, b, r)]


# ---- the cabinets, in the order of gz_amp.h -------------------------------------------------------------------------------
def cab(n):
    black = tolex("Black tolex", (30, 29, 31))
    if n == 0:
        cabinet(1.75, 1.7, tolex("Grey", (74, 74, 78)), cloth("C", (58, 58, 60), (30, 30, 32), 40, 0.41), [(0, .5, .58)], metal(CHROME), corners=paint(BLACK, .5, 0))
    elif n == 1:
        cabinet(2.3, 2.15, tweed(), cloth("C", (104, 58, 40), (70, 34, 24), 46, 0.52), [(0, .5, .74)], frame=.24)
    elif n == 2:
        cabinet(2.75, 2.6, tweed(), cloth("C", (108, 60, 42), (74, 36, 26), 46, 0.50), four(.60, .29, .71, .55), frame=.2)
    elif n == 3:
        cabinet(3.3, 2.1, black, cloth("C", (176, 182, 188), (120, 128, 138), 44, 0.56), two(.76, .68), metal(CHROME), corners=metal(CHROME))
    elif n == 4:
        cabinet(3.3, 2.25, black, cloth("C", (112, 74, 44), (62, 36, 24), 10, 0.60, .785), two(.76, .70), metal(GOLD), frame=.15)
    elif n == 5:
        cabinet(2.85, 2.72, tolex("Green", (38, 62, 48)), cloth("C", (150, 146, 124), (94, 96, 78), 40, 0.48), four(.62, .285, .715, .59), paint(IVORY), corners=paint(BLACK, .5, 0), cone=(70, 60, 48))
    elif n == 6:
        cabinet(2.85, 2.72, tolex("Orange", ORANGE), cloth("C", (214, 180, 150), (158, 122, 94), 44, 0.5), four(.62, .285, .715, .59), paint(BLACK, .4, .1), corners=paint(BLACK, .5, 0))
    elif n == 7:
        # the slanted one: its upper half leans back
        cabinet(2.85, 1.42, black, cloth("C", (40, 40, 42), (20, 20, 22), 40, 0.38), two(.62, .57), metal(CHROME, .4))
        before = set(SC.objects)
        cabinet(2.85, 1.36, black, cloth("C", (40, 40, 42), (20, 20, 22), 40, 0.38), two(.62, .57), metal(CHROME, .4), foot=False)
        for o in set(SC.objects) - before:
            o.rotation_mode = "XYZ"
            m = o.matrix_world.copy()
            from mathutils import Matrix
            o.matrix_world = Matrix.Translation((0, 0, 1.40)) @ Matrix.Rotation(math.radians(-14), 4, "X") @ o.matrix_basis
    elif n == 8:
        cabinet(3.25, 2.1, tolex("Slate", (52, 54, 60)), cloth("C", (92, 96, 104), (54, 58, 66), 40, 0.48), two(.76, .70), metal(CHROME), corners=metal(CHROME), cone=(80, 80, 82), frame=.1)
    elif n == 9:
        cabinet(2.7, 2.7, tolex("Cream", (214, 200, 168)), cloth("C", (96, 44, 40), (58, 24, 24), 46, 0.48), [(0, .5, 1.0)], paint((120, 82, 44)), frame=.18)
    elif n == 10:                                                  # a milk crate of records with a speaker screwed to it
        slat = wood("Slat", (92, 60, 32), (150, 106, 62), (190, 144, 92), (.4, 3.0, 6.0), across="Z")
        for k in range(4):
            block(-1.45, .08 + .56 * k, 1.45, .52 + .56 * k, 0, .07, slat, .015)
        for x in (-1.45, 1.27):
            block(x, .02, x + .18, 2.3, -.05, .08, slat, .015)
        block(-1.45, .05, 1.45, .12, 0, 1.2, slat, .01)
        r = random.Random(4)
        for k in range(24):
            c = r.choice([(196, 72, 48), (232, 186, 88), (60, 112, 116), (230, 220, 196), (44, 42, 46), (142, 60, 84), (92, 126, 78)])
            x = -1.28 + .108 * k
            o = block(x, .2, x + .05, 2.45 + .16 * r.random(), .2 + .05 * r.random(), 1.0, paint(c, .5, .1), .004)
            o.rotation_euler = (0, math.radians(r.uniform(-2, 2)), 0)
        turned(0, 1.16, .0, [(0, .80, 0), (.32, .80, 0)], paint((40, 38, 38), .5, .1), hollow=True)
        speaker(0, 1.16, .80, -.32, (70, 58, 46))
    elif n == 11:                                                  # an oil drum on its feet
        rust = grain(paint((44, 92, 112), .5, .1), 9, .35)
        band = paint((36, 76, 94), .45, .1)
        upright(0, 1.0, .02, [(0, 1.12, 0), (.04, 1.15, 0), (2.62, 1.15, 0), (2.68, 1.12, 0), (2.68, 1.02, 0), (2.60, 1.0, 0), (2.60, .01, 0)], rust)
        for z in (.03, .88, 1.78, 2.62):
            upright(0, 1.0, z, [(0, 1.15, 0), (.03, 1.19, 0), (.07, 1.19, 0), (.10, 1.15, 0)], band)
        turned(0, 1.36, -.38, [(0, .84, 0), (.05, .84, 0), (.06, .80, 0)], metal((150, 130, 104), .5), hollow=True)
        turned(0, 1.36, .0, [(0, .80, 0), (.42, .80, 0)], paint((40, 38, 38), .5, .1), hollow=True)
        speaker(0, 1.36, .78, -.42, (56, 46, 38))
        for k in range(8):
            a = k * math.tau / 8
            turned(.80 * math.cos(a), 1.36 + .80 * math.sin(a), -.44, [(0, .035, 0), (.03, .03, 0), (.035, .005, 0)], metal(CHROME), seg=16)
    elif n == 12:                                                  # a horn on its box
        oak = wood("Oak", (70, 40, 22), (124, 76, 42), (166, 110, 64), (.5, 3.0, 5.0), across="Z")
        block(-.85, 0, .85, .12, .1, 1.3, oak, .03)
        block(-.75, .12, .75, .66, .2, 1.1, oak, .03)
        block(-.88, .64, .88, .74, .1, 1.3, oak, .03)
        brass = metal((222, 172, 84), .22)
        prof = [(0, .05, 0), (.25, .07, 0), (.5, .12, 0), (.7, .22, 0), (.85, .38, 0), (.96, .62, 0), (1.02, .92, 0), (1.03, 1.05, 0), (1.05, 1.08, 0)]
        inner = [(z + .012, r - .02, 0) for z, r, _ in prof]
        o = turned(0, 1.78, .75, prof, brass, flutes=10, depth=.0)
        bm = bmesh.new()
        prev = None
        for zf, rf, _ in inner:
            loop = [bm.verts.new((rf * (1 + .035 * math.cos(10 * a * math.tau / 200)) * math.cos(a * math.tau / 200), .75 - zf - .03, 1.78 + rf * (1 + .035 * math.cos(10 * a * math.tau / 200)) * math.sin(a * math.tau / 200))) for a in range(200)]
            if prev:
                for i in range(200):
                    bm.faces.new((prev[i], loop[i], loop[(i + 1) % 200], prev[(i + 1) % 200]))
            prev = loop
        me = bpy.data.meshes.new("Bell"); bm.to_mesh(me); bm.free()
        for f in me.polygons:
            f.use_smooth = True
        bell = bpy.data.objects.new("Bell", me); SC.collection.objects.link(bell); me.materials.append(metal((206, 120, 60), .3))
        o.hide_render = True
        turned(0, 1.78, .0, [(0, .10, 0), (.02, .0999, 0), (.03, .001, 0)], paint((10, 8, 8), .8, 0))
        tube([(0, .8, 1.78), (.0, 1.1, 1.5), (.35, .9, .95), (.5, .7, .74)], .06, brass)
    elif n == 13:                                                  # a pocket radio
        shell = paint((214, 78, 56), .3, .5)
        block(-1.0, .05, 1.0, 2.55, 0, .6, shell, .16, 8)
        block(-.86, .95, .86, 2.38, -.02, .1, paint(IVORY, .4, .3), .06, 6)
        dark = paint((26, 22, 22), .8, 0)
        for i in range(13):
            for j in range(10):
                x, z = -.72 + .12 * i, 1.12 + .122 * j
                if (x / .80) ** 2 + ((z - 1.67) / .68) ** 2 < 1.02:
                    turned(x, z, -.018, [(0, .036, 0), (.004, .035, 0)], dark, seg=20)
        turned(.52, .52, -.0, [(0, .32, 0), (.10, .31, 0), (.12, .28, 0), (.12, .01, 0)], metal(GOLD, .25), flutes=30, depth=.04)
        block(-.80, .36, .05, .68, -.01, .05, paint((30, 26, 26), .3, .4), .03)
        for k in range(8):
            block(-.72 + .1 * k, .46, -.705 + .1 * k, .60 if k % 3 else .64, -.02, .02, paint(IVORY), 0)
        block(-.30, .42, -.28, .66, -.03, .02, glow((255, 90, 50), 1.5), 0)
        tube([(.8, .3, 2.5), (.95, .3, 2.74), (1.35, .3, 2.98)], .022, metal(CHROME))
    elif n == 14:                                                  # a telephone
        bake = paint((26, 25, 28), .16, .8)
        plate([(-1.35, .05), (1.35, .05), (1.30, .35), (.86, 1.28), (.62, 1.62), (-.62, 1.62), (-.86, 1.28), (-1.30, .35)], .1, .9, bake, .10)
        turned(0, .82, .10, [(0, .62, 0), (.06, .62, 0), (.09, .58, 0), (.09, .30, 0)], metal(CHROME, .3))
        turned(0, .82, .03, [(0, .30, 0), (.03, .28, 0), (.03, .01, 0)], paint(IVORY, .4, .3))
        for k in range(10):
            a = math.radians(60 + 30 * k)
            turned(.45 * math.cos(a), .82 + .45 * math.sin(a), .0, [(0, .085, 0), (.012, .083, 0)], paint((16, 15, 16), .7, 0), seg=40)
        for s in (-1, 1):
            turned(s * 1.22, 1.98, .30, [(0, .40, 0), (.25, .42, 0), (.40, .36, 0), (.45, .28, 0), (.45, .01, 0)], bake)
            for k in range(7):
                a = k * math.tau / 6
                rr = 0 if k == 6 else .14
                turned(s * 1.22 + rr * math.cos(a), 1.98 + rr * math.sin(a), -.155, [(0, .034, 0), (.004, .033, 0)], paint((70, 68, 70), .8, 0), seg=20)
        tube([(-1.22, .35, 2.12), (-.6, .4, 2.42), (.6, .4, 2.42), (1.22, .35, 2.12)], .15, bake)
        tube([(-1.5, .5, 1.7), (-1.75, .6, 1.1), (-1.5, .6, .5), (-1.3, .6, .12)], .035, bake)
    elif n == 15:                                                  # a fish tank with a speaker in it
        sand = grain(paint((206, 176, 122), .9, 0), 60, .6)
        block(-1.6, .02, 1.6, .14, 0, 1.3, paint((28, 28, 30), .5, .2), .02)
        block(-1.52, .14, 1.52, .36, .08, 1.15, sand, .04)
        speaker(.28, 1.10, .70, .55, (54, 74, 82), (30, 46, 52))
        for x, z, s, c in ((-.95, 1.55, 1, (244, 122, 44)), (-.62, .92, .8, (248, 196, 74)), (1.12, 1.80, .9, (236, 86, 64))):
            f = paint(c, .3, .5)
            ball(x, .22, z, .17 * s, f, (1.35, .5, .85))
            plate([(x + .18 * s, z), (x + .40 * s, z + .16 * s), (x + .34 * s, z), (x + .40 * s, z - .16 * s)], .20, .05, f, .01)
            ball(x - .13 * s, .13, z + .04 * s, .028 * s, paint((12, 12, 12)))
        weed = paint((62, 138, 74), .5, .1)
        for x in (-1.35, -1.24, 1.32, 1.22, -1.12):
            tube([(x, .4, .3), (x + .08, .4, .8), (x - .06, .4, 1.25), (x + .05, .4, 1.62 + .3 * (x > 0))], .032, weed)
        air = glassy((240, 250, 250), .35)
        for k in range(14):
            ball(-.25 + .14 * math.sin(k * 2.1), .2, .5 + .125 * k, .02 + .012 * (k % 4), air)
        block(-1.50, .30, 1.50, 2.22, .04, 1.2, glassy((92, 172, 188), .22), 0)
        block(-1.57, .12, 1.57, 2.45, 0, 1.3, glassy((220, 240, 240), .06), .01)
        block(-1.6, 2.42, 1.6, 2.52, 0, 1.3, paint((28, 28, 30), .5, .2), .02)
    elif n == 16:                                                  # the wooden cabinet with the turning horn
        nut = wood("Walnut", (60, 34, 20), (110, 66, 38), (154, 100, 60), (.5, 3.0, 5.0), .4, .3, across="Z")
        gap = paint((10, 8, 8), .8, 0)
        block(-1.45, .0, 1.45, 2.72, .06, 1.0, gap, 0)
        for q in ((-1.55, 0, -1.33, 2.8), (1.33, 0, 1.55, 2.8), (-1.55, 0, 1.55, .18), (-1.55, 2.62, 1.55, 2.8), (-1.55, 1.44, 1.55, 1.62), (-1.55, .92, 1.55, 1.02)):
            block(*q, 0, 1.1, nut, .025)
        for z0, z1 in ((.22, .90), (1.66, 2.60)):
            k = z0
            while k < z1 - .05:
                o = block(-1.33, k, 1.33, k + .075, .02, .06, nut, .01)
                k += .16
        horn = paint((206, 196, 170), .5, .1)
        block(-1.33, 1.02, 1.33, 1.44, .20, .05, gap, 0)
        for s in (-1, 1):
            o = turned(s * .62, 1.23, .16, [(0, .19, 0), (.02, .19, 0), (.02, .12, 0), (-.10, .04, 0)], horn)
        block(-.60, 1.19, .60, 1.27, .12, .06, metal(CHROME, .3), .02)
    elif n == 17:                                                  # a bare speaker with a slashed cone
        rough = wood("Ply", (120, 84, 50), (168, 126, 80), (204, 164, 112), (.5, 3.0, 6.0), across="Z")
        plate([(-1.35, .05), (1.35, .05), (1.35, 2.75), (-1.35, 2.75)], .25, .16, rough, .015, (0, 1.40, 1.12))
        block(-1.5, 0, 1.5, .1, .1, .8, rough, .01)
        speaker(0, 1.40, 1.20, .16, (84, 62, 46), (38, 32, 30), torn=True)
        block(-1.1, .3, 1.1, 2.5, .60, .02, paint((8, 7, 7), .9, 0), 0)
        tape = paint((196, 190, 172), .6, 0)
        for a, x, z in ((28, .62, 1.86), (-40, -.62, 1.22), (70, .30, .72)):
            o = block(x - .20, z - .045, x + .20, z + .045, .03, .01, tape, 0)
            o.rotation_euler = (0, math.radians(a), 0)
        for s in (-1, 1):
            for z in (.24, 2.56):
                turned(s * 1.2, z, .25, [(0, .05, 0), (.03, .045, 0), (.035, .005, 0)], metal(CHROME), seg=20)
    elif n == 18:                                                  # a big glass jug
        g = glassy((150, 214, 190), .20)
        prof = [(0, .75, 0), (.05, .98, 0), (.3, 1.10, 0), (1.35, 1.10, 0), (1.70, .92, 0), (1.95, .52, 0), (2.08, .30, 0), (2.42, .26, 0), (2.46, .31, 0), (2.58, .31, 0), (2.60, .27, 0)]
        speaker(0, .98, .66, .45, (72, 60, 50))
        upright(0, 1.0, .02, prof, g)
        upright(0, 1.0, .05, [(0, .7, 0), (.03, .93, 0), (.18, 1.03, 0), (.20, .01, 0)], glassy((120, 190, 170), .35))
        tube([(.32, .75, 2.36), (.66, .7, 2.30), (.72, .7, 1.98), (.60, .7, 1.80)], .055, g)
        ball(0, 1.0, 2.68, .20, wood("Cork", (150, 110, 70), (190, 150, 104), (216, 180, 132)), (1, 1, .8))
        tube([(0, .9, 2.5), (.05, .8, 1.8), (-.1, .7, 1.4), (0, .6, 1.2)], .02, paint((190, 50, 40)))
    elif n == 19:                                                  # a toy robot
        tin, red, eye = paint((116, 160, 172), .28, .6), paint((206, 66, 48), .3, .5), glow((255, 206, 96), 5)
        block(-.80, .62, .80, 1.86, .1, .8, tin, .09, 6)
        block(-.52, 1.96, .52, 2.62, .2, .6, tin, .09, 6)
        block(-.20, 1.84, .20, 1.98, .3, .3, metal(CHROME), .02)
        speaker(0, 1.26, .46, -.06, (60, 52, 50))
        for s in (-1, 1):
            turned(s * .24, 2.34, .2, [(0, .13, 0), (.05, .13, 0), (.06, .10, 0)], metal(CHROME))
            turned(s * .24, 2.34, .16, [(0, .10, 0), (.02, .09, 0), (.03, .01, 0)], eye)
            block(s * .44 - .20, .0, s * .44 + .20, .26, -.05, .8, red, .06, 6)
            block(s * .44 - .13, .24, s * .44 + .13, .66, .25, .4, metal(CHROME, .35), .03)
            tube([(s * .84, .4, 1.64), (s * 1.18, .35, 1.42), (s * 1.24, .2, .98)], .10, metal(CHROME, .35))
            turned(s * 1.24, .86, .28, [(0, .16, 0), (.2, .16, 0), (.22, .10, 0)], red)
            turned(s * .58, 2.36, .5, [(0, .1, 0), (.1, .1, 0)], red)
            for k in range(3):
                turned(s * .66, .84 + .42 * k, .10, [(0, .04, 0), (.03, .035, 0), (.035, .004, 0)], metal(CHROME), seg=20)
        for k in range(5):
            block(-.22 + .09 * k, 2.06, -.18 + .09 * k, 2.16, .18, .03, paint((22, 22, 24)), .005)
        tube([(0, .5, 2.6), (0, .5, 2.84)], .02, metal(CHROME))
        ball(0, .5, 2.88, .07, glow((255, 90, 60), 3))
    else:                                                          # no cabinet: a small steel box and a cable
        block(-.95, .05, .95, 1.05, .1, 1.0, paint((58, 62, 70), .4, .3), .06, 6)
        block(-.82, .16, .82, .94, .08, .03, metal((170, 174, 180), .35), .02)
        for x in (-.5, .5):
            turned(x, .55, .08, [(0, .20, 0), (.03, .20, 0), (.05, .16, 0), (.05, .09, 0)], metal(CHROME, .2), hollow=True)
            turned(x, .55, .02, [(0, .085, 0), (.004, .084, 0)], paint((8, 8, 8), .8, 0))
        turned(0, .72, .06, [(0, .05, 0), (.03, .045, 0), (.04, .01, 0)], glow((255, 110, 60), 4))
        turned(.5, .55, -.55, [(0, .07, 0), (.55, .07, 0)], metal(GOLD, .2))
        turned(.5, .55, -.72, [(0, .14, 0), (.06, .13, 0), (.46, .13, 0), (.5, .1, 0)], paint((20, 20, 22), .4, .3))
        tube([(.5, -.8, .55), (.9, -.7, .12), (1.5, .2, .06), (1.1, 1.2, .06), (-.4, 1.5, .06), (-1.5, 1.0, .06), (-1.7, .0, .06), (-1.95, -.4, .06)], .055, paint((196, 60, 44), .5, .1))


# ---- the amps -----------------------------------------------------------------------------------------------------------
def knobs(xs, z, y, body, r=.055, cap=None):
    for x in xs:
        turned(x, z, y, [(0, r * 1.25, 0), (.02, r * 1.2, 0), (.03, r, 0), (.10, r * .9, 0), (.11, r * .8, 0), (.11, .002, 0)], body, seg=40)
        block(x - .006, z + r * .1, x + .006, z + r * .85, y - .118, .01, cap or paint(IVORY), 0)


def valve(x, y, z, s=1.0, power=4.0):
    upright(x, y, z, [(0, .085 * s, 0), (.07 * s, .085 * s, 0), (.08 * s, .07 * s, 0)], paint((20, 18, 18)), seg=40)
    upright(x, y, z + .1 * s, [(0, .03 * s, 0), (.04 * s, .05 * s, 0), (.26 * s, .05 * s, 0), (.30 * s, .02 * s, 0)], metal((120, 116, 112), .4), seg=40)
    upright(x, y - .062 * s, z + .12 * s, [(0, .012 * s, 0), (.22 * s, .012 * s, 0)], glow((255, 130, 40), power), seg=20)
    upright(x, y, z + .345 * s, [(0, .055 * s, 0), (.02 * s, .055 * s, 0)], glow((255, 110, 30), power * .5), seg=30)
    upright(x, y, z + .07 * s, [(0, .075 * s, 0), (.04 * s, .10 * s, 0), (.30 * s, .10 * s, 0), (.40 * s, .06 * s, 0), (.43 * s, .02 * s, 0)], glassy((255, 226, 196), .20), seg=60)


def head(n):
    top = .10                                                      # the shelf it stands on
    x = 1.55
    row = lambda k, a=-1.15, b=1.15: [a + (b - a) * i / (k - 1) for i in range(k)]
    def shell(w, h, skin, panel_mat, pz, trim=None, front=None, corners=None):
        block(-w / 2, top, w / 2, top + h, 0, 1.0, skin, .06, 6)
        block(-w / 2 + .10, top + pz[0], w / 2 - .10, top + pz[1], -.012, .05, panel_mat, .012, 3)
        if front:
            block(-w / 2 + .10, top + front[0], w / 2 - .10, top + front[1], -.012, .04, front[2], .006, 3)
        if trim:
            for z in trim[1]:
                block(-w / 2 + .10, top + z, w / 2 - .10, top + z + .022, -.026, .03, trim[0], .008, 3)
        if corners:
            for s in (-1, 1):
                for z in (top, top + h - .16):
                    block(min(s * w / 2 - s * .15, s * w / 2 + s * .012), z - .01, max(s * w / 2 - s * .15, s * w / 2 + s * .012), z + .17, -.02, .15, corners, .035, 5)
        tube([(-.32, .4, top + h - .01), (-.28, .4, top + h + .07), (.28, .4, top + h + .07), (.32, .4, top + h - .01)], .03, paint((60, 38, 26) if n == 0 else BLACK, .6, 0))
    lampj = lambda x, z, c=(255, 80, 50): turned(x, z, -.03, [(0, .055, 0), (.03, .05, 0), (.06, .02, 0), (.062, .001, 0)], glow(c, 6), seg=40)
    bk = paint(BLACK, .35, .4)
    if n == 0:
        shell(3.2, 1.02, tweed(), metal(CHROME, .18), (.62, .92), front=(.10, .54, cloth("C", (104, 58, 40), (70, 34, 24), 46, 1)))
        knobs(row(6, -1.1, .7), top + .77, -.02, bk); lampj(1.15, top + .77)
    elif n == 1:
        shell(3.4, 1.05, tolex("Black", (28, 27, 29)), paint((20, 20, 22), .4, .2), (.60, .94), (metal(CHROME), (.60, .92)), (.10, .56, cloth("C", (178, 184, 190), (122, 130, 140), 44, 1)), metal(CHROME))
        knobs(row(8, -1.25, .95), top + .78, -.02, bk, cap=paint((230, 236, 240))); lampj(1.32, top + .78, (90, 150, 255))
    elif n == 2:
        shell(3.3, 1.02, tolex("Black", (26, 25, 27)), paint((92, 38, 34), .4, .2), (.66, .92), (metal(GOLD), (.58, .10)), (.12, .58, cloth("C", (112, 74, 44), (62, 36, 24), 10, 1, .785)))
        knobs(row(7, -1.15, 1.0), top + .79, -.02, bk, cap=paint(IVORY)); lampj(1.32, top + .79)
    elif n == 3:
        shell(3.4, 1.05, tolex("Orange", ORANGE), paint((236, 230, 214), .4, .2), (.14, .46), (paint(BLACK, .4, .1), (.10, .48, .94)), (.52, .92, cloth("C", (214, 180, 150), (158, 122, 94), 44, 1)), paint(BLACK, .4, .1))
        knobs(row(6, -.9, 1.1), top + .30, -.02, bk, .062, paint(IVORY)); lampj(-1.3, top + .30)
    elif n == 4:
        shell(3.4, 1.05, tolex("Black", (26, 25, 27)), metal((196, 160, 92), .35), (.12, .44), (paint((240, 238, 232)), (.08, .48, .93)), (.50, .93, cloth("C", (44, 44, 46), (22, 22, 24), 40, 1)), paint(BLACK, .4, .1))
        knobs(row(7, -1.2, .9), top + .28, -.02, bk, .062, metal(GOLD)); lampj(1.28, top + .28, (255, 60, 40))
    elif n == 5:
        shell(3.4, 1.06, tolex("Black", (24, 23, 25)), metal((150, 154, 160), .4), (.10, .42), front=(.48, .96, metal((186, 190, 196), .3)), corners=metal(CHROME, .3))
        r = random.Random(1)
        for i in range(26):                                        # tread plate
            for j in range(4):
                o = block(-1.50 + .12 * i - .035, top + .56 + .11 * j - .01, -1.50 + .12 * i + .035, top + .56 + .11 * j + .01, -.024, .02, metal(CHROME, .2), .004, 2)
                o.rotation_euler = (0, math.radians(45 if (i + j) % 2 else -45), 0)
        knobs(row(9, -1.2, 1.0), top + .26, -.02, bk, .055); lampj(1.28, top + .26, (255, 40, 40))
    elif n == 6:
        shell(3.5, .92, tolex("Slate", (48, 50, 56)), paint((30, 32, 38), .35, .2), (.50, .82), (metal(CHROME), (.48, .81)), (.08, .46, cloth("C", (92, 96, 104), (54, 58, 66), 40, 1)), metal(CHROME))
        knobs(row(9, -1.3, .8), top + .66, -.02, metal(CHROME, .25), .055, bk); lampj(1.2, top + .66, (255, 60, 40))
        block(.98, top + .60, 1.05, top + .72, -.03, .03, metal(CHROME), .01)
    elif n == 7:
        block(-.95, top, .95, top + .42, 0, .9, paint((168, 52, 42), .3, .5), .04, 6)
        block(-.85, top + .06, .85, top + .36, -.012, .03, metal((222, 214, 196), .3), .015)
        knobs(row(3, -.55, .15), top + .21, -.02, paint(IVORY, .35, .4), .075, bk); lampj(.6, top + .21, (255, 150, 40))
        for q in (-.5, -.12, .26):
            valve(q, .45, top + .42, 1.35)
        block(.44, top + .42, .84, top + .84, .25, .45, paint((30, 30, 32), .4, .2), .03)
    elif n == 8:                                                   # a tired battery and what it still drives
        copper = paint((214, 120, 56), .35, .4)
        block(-1.3, top, -.72, top + 1.0, .2, .4, copper, .05, 6)
        block(-1.302, top + .02, -.718, top + .62, .196, .41, paint((28, 26, 26), .35, .4), .045, 6)
        for s in (-1, 1):
            upright(-1.01 + s * .14, .4, top + 1.0, [(0, .08, 0), (.05, .08, 0), (.07, .06, 0), (.07, .01, 0)], metal(CHROME), seg=30)
        board_ = paint((38, 104, 66), .4, .3)
        block(-.30, top, 1.35, top + .05, .1, .9, board_, .01)
        for px, h, c in ((-.1, .26, (30, 30, 34)), (.18, .34, (40, 70, 130)), (.48, .22, (196, 150, 60))):
            upright(px, .5, top + .05, [(0, .10, 0), (h, .10, 0), (h + .015, .08, 0), (h + .015, .01, 0)], paint(c, .35, .4), seg=40)
        for px, a in ((.74, 1), (.92, 1), (1.10, 1)):
            tube([(px, .3, top + .05), (px, .3, top + .16), (px, .7, top + .16), (px, .7, top + .05)], .012, metal(CHROME))
            ball(px, .5, top + .16, .045, paint((222, 196, 150)), (1, 2.2, 1))
        ball(1.18, .2, top + .16, .06, glow((255, 70, 40), 5), (1, 1, 1.3))
        tube([(-1.15, .4, top + 1.05), (-1.0, .3, top + 1.24), (-.5, .3, top + .9), (-.2, .4, top + .08)], .020, paint((206, 40, 34)))
        tube([(-.87, .4, top + 1.05), (-.6, .4, top + 1.16), (-.42, .5, top + .6), (-.22, .6, top + .08)], .020, paint((22, 22, 24)))
    else:                                                          # everything on ten and nobody watching
        block(-1.45, top, 1.45, top + .44, 0, .9, grain(paint((62, 60, 58), .5, .1), 12, .4), .03)
        block(-1.35, top + .06, 1.35, top + .38, -.012, .03, metal((150, 142, 132), .45), .015)
        knobs(row(5, -.7, .7), top + .22, -.02, paint((214, 66, 40), .35, .4), .08)
        for q in (-1.1, 1.1):
            turned(q, top + .22, -.02, [(0, .13, 0), (.03, .13, 0), (.04, .11, 0), (.04, .01, 0)], paint(IVORY), seg=50)
            block(q - .006, top + .16, q + .006, top + .30, -.07, .01, paint((200, 30, 20)), 0).rotation_euler = (0, math.radians(50), 0)
        for k, q in enumerate((-1.05, -.65, -.25, .15, .55)):
            valve(q, .45, top + .44, 1.35 + .16 * (k % 2), 9)
        block(.85, top + .44, 1.35, top + .92, .2, .5, paint((26, 26, 28), .4, .2), .03)
        tube([(-1.05, .4, top + 1.02), (-.85, .35, top + 1.17), (-.65, .4, top + 1.09)], .012, glow((160, 200, 255), 14))


# ---- the guitar bodies of Acousticz ---------------------------------------------------------------------------------------
def outline(upper, waist, lower, length, z0=.12, n=60):
    """A guitar's outline from its three widths (half) and its length: smooth, symmetrical."""
    ctrl = [(0, 0), (.02, .45 * lower), (.10, .86 * lower), (.27, lower), (.47, .84 * lower), (.60, waist), (.70, .97 * waist), (.82, upper), (.93, .84 * upper), (.985, .46 * upper), (1, .12)]
    pts = []
    for i in range(len(ctrl) - 1):
        p0, p1, p2, p3 = ctrl[max(0, i - 1)], ctrl[i], ctrl[i + 1], ctrl[min(len(ctrl) - 1, i + 2)]
        for k in range(8):
            t = k / 8.0
            f = lambda a, b, c, d: .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
            pts.append((max(0, f(p0[1], p1[1], p2[1], p3[1])), z0 + length * f(p0[0], p1[0], p2[0], p3[0])))
    pts.append((.12, z0 + length))
    return pts + [(-x, z) for x, z in reversed(pts) if x > 0]


def guard(k, c):
    """A tear-shaped scratch plate beside the hole."""
    pts = []
    for i in range(72):
        a = i * math.tau / 72
        r = .40 * (1 + .34 * math.cos(a - 1.9)) * (1 + .10 * math.cos(2 * a))
        x, z = r * math.cos(a) * .82, r * math.sin(a) * 1.12
        pts.append((k * (.56 + x * .74 + z * -.24), 1.78 + k * (z * .74 + x * .24)))
    plate(pts, -.022, .02, paint(c, .45, .1), .006)


def neck(z0, z1, w=.16, frets=9, board=(34, 22, 18), strings=6, y=-.10):
    rose = paint(board, .5, .1)
    block(-w, z0, w, z1, y, .10, rose, .012)
    wire = metal((214, 208, 196), .25)
    for k in range(frets):
        z = z0 + (z1 - z0) * (1 - 2 ** (-(k + 1) / 7.0)) * 1.05
        if z < z1:
            block(-w, z1 - (z - z0) - .006, w, z1 - (z - z0) + .006, y - .012, .02, wire, 0)


def strings_(z0, z1, w=.12, n=6, y=-.15):
    wire = metal((226, 214, 184), .25)
    for k in range(n):
        x = -w + 2 * w * k / (n - 1)
        block(x - .005, z0, x + .005, z1, y, .008, wire, 0)


def bridge(z, w=.42, colour=(34, 22, 18), y=-.06):
    block(-w, z - .06, w, z + .06, y, .08, paint(colour, .45, .15), .025)
    block(-.17, z + .015, .17, z + .035, y - .03, .04, paint(IVORY), .006)


def rosette(z, r, y=0):
    for a, c in ((1.30, (52, 28, 20)), (1.24, (230, 214, 176)), (1.18, (120, 62, 36)), (1.06, (230, 214, 176))):
        turned(0, z, y + .001 * a, [(0, r * a, 0), (.004 + .002 * (1.4 - a), r * a, 0), (.005 + .002 * (1.4 - a), .001, 0)], paint(c, .4, .3), seg=120)
    turned(0, z, y, [(0, r, 0), (.010, r, 0), (.011, .001, 0)], paint((14, 8, 6), .9, 0), seg=120)


def sunburst(name, colours, *bouts):
    """Lacquer that darkens toward the rim: two soft ellipses (centre x, z, radius x, z), one for each bout, melted together."""
    m = material(name, srgb(colours[0]), 0.0, 0.28, 0.5, 0.3)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], xyz.inputs[0])
    def calc(op, a, b=None):
        q = nt.nodes.new("ShaderNodeMath")
        q.operation = op
        for k, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                q.inputs[k].default_value = v
            else:
                nt.links.new(v, q.inputs[k])
        return q.outputs[0]
    far = []
    for cx, cz, rx, rz in bouts:
        u, v = calc("DIVIDE", calc("SUBTRACT", xyz.outputs["X"], cx), rx), calc("DIVIDE", calc("SUBTRACT", xyz.outputs["Z"], cz), rz)
        far.append(calc("SQRT", calc("ADD", calc("MULTIPLY", u, u), calc("MULTIPLY", v, v))))
    low = nt.nodes.new("ShaderNodeMath")
    low.operation = "SMOOTH_MIN"
    nt.links.new(far[0], low.inputs[0]); nt.links.new(far[1], low.inputs[1]); low.inputs[2].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    at = (0.30, 0.55, 0.76, 0.93)
    ramp.color_ramp.elements.new(0.5); ramp.color_ramp.elements.new(0.6)
    for e, x, c in zip(ramp.color_ramp.elements, at, colours):
        e.position, e.color = x, (*srgb(c), 1)
    nt.links.new(low.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], p.inputs["Base Color"])
    return m


def body(n):
    spruce = lambda: wood("Spruce", (206, 158, 92), (232, 190, 126), (246, 214, 158), (7.0, 3.0, .35), .4, .35)
    cedar = lambda: wood("Cedar", (150, 84, 44), (188, 116, 66), (214, 146, 92), (7.0, 3.0, .35), .45, .25)
    dark = paint((66, 32, 22), .35, .5)
    TOP = 4.42
    def flat(shape, wood_, hole, r, bz, side=dark, bw=.42):
        grown = [(x * 1.018, .12 + (z - .12) * 1.0 + (.02 if z > 1 else -.012)) for x, z in shape]
        plate(grown, .05, .5, side, .03)
        plate(shape, -.0, .08, wood_, .012)
        rosette(hole, r, -.004)
        bridge(bz, bw)
        neck(hole + r * .92, TOP, .15)
        strings_(bz, TOP)
    if n == 0 and os.environ.get("GZ_LOOK") != "cherry":           # natural spruce, cream binding, a tortoise teardrop, like the front panel
        shape = outline(1.02, .84, 1.36, 3.25)
        plate([(x * 1.012, .12 + (z - .12) + (.012 if z > 1 else -.008)) for x, z in shape], .02, .10, paint((250, 236, 206), .4, .2), .01)
        flat(shape, wood("Honey", (206, 132, 62), (232, 164, 88), (244, 188, 116), (7.0, 3.0, .35), .35, .4), 2.25, .34, 1.08, paint((40, 20, 15), .35, .5))
        drop = [(.30, 2.50), (.44, 2.52), (.56, 2.42), (.66, 2.24), (.73, 2.02), (.75, 1.80), (.68, 1.66), (.52, 1.62), (.36, 1.66), (.28, 1.80), (.24, 1.96)]
        pts = []
        for q in range(len(drop)):                                 # rounded through the points
            a, b, c, e = (drop[(q + v) % len(drop)] for v in (-1, 0, 1, 2))
            pts += [tuple(.5 * (2 * b[v] + (c[v] - a[v]) * t + (2 * a[v] - 5 * b[v] + 4 * c[v] - e[v]) * t * t + (3 * b[v] - a[v] - 3 * c[v] + e[v]) * t ** 3) for v in (0, 1)) for t in (0, .125, .25, .375, .5, .625, .75, .875)]
        plate(pts, -.012, .014, paint((74, 26, 17), .25, .5), .004)
    elif n == 0:                                                   # cherry sunburst with cream binding, like the front panel
        shape = outline(1.02, .84, 1.36, 3.25)
        plate([(x * 1.012, .12 + (z - .12) + (.012 if z > 1 else -.008)) for x, z in shape], .02, .10, paint((250, 236, 206), .4, .2), .01)
        flat(shape, sunburst("Cherry", ((250, 156, 56), (238, 112, 32), (206, 48, 18), (120, 12, 12)), (0, 1.12, 1.36, 1.10), (0, 2.42, 1.06, .98)), 2.25, .34, 1.08)
        wing = [(.30, 2.42), (.40, 2.62), (.52, 2.70), (.60, 2.56), (.62, 2.36), (.70, 2.20), (.72, 2.02), (.80, 1.86), (.86, 1.66), (.66, 1.74), (.44, 1.76), (.26, 1.84), (.16, 1.96)]
        plate(wing, -.012, .014, paint((40, 16, 12), .25, .5), .004)
        for k, (fx, fz, r) in enumerate(((.52, 2.54, .045), (.56, 2.26, .06), (.62, 2.02, .05), (.40, 1.88, .05), (.72, 1.80, .04), (.28, 1.94, .035))):
            petals = paint(((240, 226, 190), (222, 104, 84))[k % 2], .4, .2)
            for q in range(5):
                aa = q * math.tau / 5 + k
                turned(fx + r * .62 * math.cos(aa), fz + r * .62 * math.sin(aa), -.013, [(0, r * .5, 0), (.004, r * .48, 0), (.005, .001, 0)], petals, seg=20)
            turned(fx, fz, -.017, [(0, r * .28, 0), (.004, r * .25, 0), (.005, .001, 0)], metal(GOLD, .3), seg=20)
    elif n == 1:
        flat(outline(1.18, .86, 1.62, 3.35), spruce(), 2.30, .34, 1.10, paint((186, 118, 60), .3, .5), .5)
        guard(1.12, (112, 34, 20))
    elif n == 2:
        flat(outline(.80, .60, 1.08, 2.95), wood("Mahogany", (92, 40, 24), (130, 64, 40), (164, 92, 60), (7.0, 3.0, .35), .4, .3), 2.12, .29, 1.02, paint((52, 24, 18), .35, .5), .36)
    elif n == 3:
        flat(outline(.98, .78, 1.28, 3.1), cedar(), 2.18, .33, 1.0, paint((78, 36, 24), .3, .5), .52)
    elif n == 4:                                                   # carved top, f-holes, tailpiece
        shape = outline(1.08, .82, 1.48, 3.3)
        burst = wood("Burst", (96, 40, 16), (196, 112, 40), (236, 168, 72), (5.0, 3.0, .5), .25, .7)
        plate([(x * 1.02, z) for x, z in shape], .05, .5, paint((52, 20, 12), .25, .7), .03)
        plate(shape, -.02, .12, burst, .05)
        hole = paint((12, 7, 5), .9, 0)
        for s in (-1, 1):
            tube([(s * .62, -.028, 2.16), (s * .74, -.028, 2.06), (s * .66, -.028, 1.72), (s * .80, -.028, 1.36), (s * .92, -.028, 1.26)], .034, hole)
            for px, pz in ((.60, 2.14), (.94, 1.28)):
                turned(s * px, pz, -.02, [(0, .055, 0), (.02, .055, 0), (.021, .001, 0)], hole, seg=30)
        block(-.34, 1.54, .34, 1.62, -.13, .12, paint((30, 18, 14), .4, .2), .02)
        plate([(-.16, .22), (.16, .22), (.11, 1.06), (-.11, 1.06)], -.12, .05, metal(GOLD, .2), .012)
        neck(2.45, TOP, .15); strings_(1.02, TOP, y=-.17)
    elif n == 5:                                                   # a metal cone under a pierced cover
        shape = outline(1.0, .80, 1.34, 3.2)
        steel = metal((196, 200, 206), .22)
        plate([(x * 1.02, z) for x, z in shape], .05, .5, metal((150, 154, 160), .3), .03)
        plate(shape, -.0, .08, steel, .02)
        turned(0, 1.28, -.0, [(0, .98, 0), (.03, .98, 0), (.05, .93, 0), (.06, .60, 0), (.05, .30, 0), (.05, .001, 0)], metal((222, 224, 228), .15), seg=160)
        hole = paint((16, 16, 18), .9, 0)
        for k in range(8):
            a = k * math.tau / 8
            for rr, q in ((.78, .07), (.62, .055), (.47, .04)):
                turned(rr * math.cos(a), 1.28 + rr * math.sin(a), -.058, [(0, q, 0), (.004, q * .97, 0)], hole, seg=30)
        for s in (-1, 1):
            turned(s * .56, 2.62, -.0, [(0, .20, 0), (.02, .20, 0), (.03, .16, 0)], metal((222, 224, 228), .15), hollow=True)
            turned(s * .56, 2.62, -.02, [(0, .155, 0), (.004, .15, 0)], hole)
        block(-.30, 1.24, .30, 1.32, -.13, .08, paint((60, 34, 22)), .02)
        neck(2.36, TOP, .15); strings_(1.28, TOP, y=-.18)
    elif n == 6:                                                   # a drum with a neck
        skin = paint((240, 234, 218), .6, .1)
        turned(0, 1.50, .1, [(-.3, 1.36, 0), (.10, 1.36, 0), (.12, 1.33, 0)], hollow=True, mat=wood("Rim", (90, 44, 26), (134, 74, 44), (172, 106, 68)), seg=200)
        turned(0, 1.50, .02, [(0, 1.38, 0), (.05, 1.38, 0), (.07, 1.35, 0), (.05, 1.31, 0), (.02, 1.30, 0)], metal(CHROME, .15), hollow=True, seg=200)
        turned(0, 1.50, .01, [(0, 1.31, 0), (.02, 1.30, 0), (.021, .001, 0)], skin, seg=200)
        for k in range(20):
            a = (k + .5) * math.tau / 20
            turned(1.42 * math.cos(a), 1.50 + 1.42 * math.sin(a), .06, [(0, .055, 0), (.12, .055, 0), (.14, .03, 0)], metal(CHROME, .2), seg=16)
        block(-.24, 1.06, .24, 1.13, -.14, .12, wood("Maple", (190, 150, 96), (220, 186, 132), (240, 212, 164)), .015)
        neck(2.40, TOP, .13); strings_(.40, TOP, .09, 5, -.17)
        block(-.12, .12, .12, .44, -.10, .06, metal(CHROME, .2), .02)
    elif n == 7:                                                   # a cigar box
        box_ = wood("Cigar box", (128, 76, 40), (172, 112, 66), (206, 150, 98), (.4, 3.0, 6.0), .5, .2, across="Z")
        block(-1.12, .30, 1.12, 2.70, .0, .6, box_, .03)
        for q in ((-1.14, .28, 1.14, .36), (-1.14, 2.64, 1.14, 2.72), (-1.14, .28, -1.06, 2.72), (1.06, .28, 1.14, 2.72)):
            block(*q, -.012, .06, paint((196, 150, 62), .4, .2), .006)
        for s in (-1, 1):
            turned(s * .68, 2.12, -.0, [(0, .22, 0), (.012, .22, 0), (.02, .18, 0)], metal(GOLD, .25), hollow=True)
            turned(s * .68, 2.12, -.01, [(0, .175, 0), (.004, .17, 0)], paint((14, 9, 7), .9, 0))
        plate([(-.78, .52), (.78, .52), (.78, .84), (-.78, .84)], -.012, .014, paint((172, 46, 34), .5, .1), .003)
        bridge(1.12, .3)
        neck(1.55, TOP, .13); strings_(1.12, TOP, .09, 4)
    elif n == 8:
        flat([(x, z * .84 + .5) for x, z in outline(.74, .58, .98, 2.75)], wood("Koa", (120, 62, 26), (176, 104, 46), (222, 152, 78), (6.0, 3.0, .5), .3, .5), 2.42, .25, 1.36, paint((84, 40, 22), .3, .5), .30)
    elif n == 9:                                                   # blown glass
        shape = outline(.98, .74, 1.32, 3.2)
        inner = [(x * .90, .30 + (z - .12) * .90) for x, z in shape]
        plate(inner, .30, .03, paint((44, 116, 132), .3, .5), .01)
        plate(shape, -.0, .5, glassy((120, 220, 232), .30), .10)
        plate([(x * 1.01, z) for x, z in shape], .26, .05, glassy((200, 250, 255), .45), .02)
        turned(0, 2.20, -.0, [(0, .40, 0), (.03, .40, 0), (.04, .33, 0)], glassy((230, 255, 255), .5), hollow=True)
        turned(0, 2.20, -.0, [(0, .33, 0), (.004, .32, 0)], paint((8, 30, 38), .4, .3))
        for s, z in ((-.7, .9), (.62, 1.2), (.3, .55), (-.4, 1.5), (.5, 2.75), (-.5, 2.65)):
            ball(s, .1, z, .05, glassy((255, 255, 255), .6))
        bridge(1.05, .36, (24, 74, 86)); neck(2.55, TOP, .14, board=(26, 60, 70)); strings_(1.05, TOP)
    elif n == 10:                                                  # half an oil drum
        rust = grain(paint((186, 92, 40), .5, .1), 9, .4)
        block(-1.22, .18, 1.22, 2.86, .0, .6, rust, .12, 8)
        for z in (.18, 1.06, 1.96, 2.76):
            block(-1.26, z, 1.26, z + .10, -.05, .6, paint((150, 70, 32), .5, .1), .04, 6)
        rosette_ = metal((90, 84, 78), .5)
        turned(0, 2.34, -.0, [(0, .36, 0), (.03, .36, 0), (.05, .30, 0)], rosette_, hollow=True)
        turned(0, 2.34, -.02, [(0, .30, 0), (.004, .29, 0)], paint((10, 8, 7), .9, 0))
        turned(.72, .66, -.0, [(0, .16, 0), (.05, .16, 0), (.06, .12, 0), (.06, .001, 0)], metal((120, 112, 104), .5), flutes=8, depth=.12)
        bridge(1.42, .36, (60, 58, 56)); neck(2.70, TOP, .14); strings_(1.42, TOP)
    elif n == 11:                                                  # planks, a brace and a latch
        plank = wood("Barn", (70, 26, 20), (122, 44, 32), (158, 74, 54), (7.0, 3.0, .35), .8, 0)
        for k in range(5):
            block(-1.45 + .58 * k, .12 + .02 * (k % 2), -.89 + .58 * k, 3.0 - .03 * (k % 3), .02, .2, plank, .02)
        grey = wood("Brace", (160, 150, 134), (196, 188, 172), (222, 216, 202), (.4, 3.0, 6.0), .8, 0, across="Z")
        for z in (.34, 2.56):
            block(-1.45, z, 1.45, z + .24, -.06, .08, grey, .012)
        o = block(-1.62, 1.44, 1.62, 1.66, -.055, .07, grey, .012); o.rotation_euler = (0, math.radians(-36), 0)
        turned(0, 1.92, -.09, [(0, .32, 0), (.02, .32, 0), (.03, .28, 0)], metal((70, 66, 62), .5), hollow=True)
        turned(0, 1.92, -.10, [(0, .275, 0), (.014, .27, 0)], paint((10, 7, 6), .9, 0))
        bridge(.98, .34, (52, 44, 38), -.16); neck(2.20, TOP, .15, y=-.20); strings_(.98, TOP, y=-.25)
        for z in (.46, 2.68):
            for x in (-1.2, 1.2):
                turned(x, z, -.06, [(0, .035, 0), (.02, .03, 0), (.025, .002, 0)], metal((60, 58, 56), .5), seg=16)
    elif n == 12:                                                  # a kettle
        cop = metal((222, 128, 78), .16)
        upright(0, .9, .16, [(0, .9, 0), (.05, 1.14, 0), (.35, 1.34, 0), (.85, 1.36, 0), (1.45, 1.16, 0), (1.90, .74, 0), (2.02, .56, 0)], cop)
        upright(0, .9, 2.16, [(0, .58, 0), (.06, .60, 0), (.10, .54, 0), (.24, .24, 0), (.26, .02, 0)], metal((236, 150, 96), .14))
        tube([(1.10, .6, .95), (1.55, .5, 1.25), (1.62, .5, 1.75), (1.82, .5, 2.10)], .14, cop)
        tube([(-1.0, .9, 1.75), (-1.62, .9, 2.0), (-1.62, .9, 1.0), (-1.24, .9, .72)], .08, paint((40, 24, 18), .4, .4))
        bridge(.98, .32, (52, 30, 20), -.62); neck(1.60, TOP, .13, y=-.62); strings_(.98, TOP, y=-.68)
    else:                                                          # an icebox with a neck
        en = paint((226, 236, 238), .25, .7)
        block(-1.18, .16, 1.18, 2.96, .0, .7, en, .16, 8)
        block(-1.05, 1.98, 1.05, 2.84, -.05, .12, en, .10, 8)
        block(-1.05, .28, 1.05, 1.90, -.05, .12, en, .10, 8)
        for z in (2.24, 1.50):
            block(-.92, z, -.82, z + .34, -.15, .10, metal(CHROME, .15), .03, 6)
        ice = glassy((190, 232, 246), .55)
        r = random.Random(3)
        for k in range(13):
            x = -1.05 + .175 * k
            upright(x, -.05, 1.94 - (.16 + .22 * r.random()), [(0, .004, 0), (.12, .022, 0), (.34, .045, 0)], ice, seg=16)
        turned(.28, 2.42, -.05, [(0, .30, 0), (.03, .30, 0), (.04, .26, 0)], metal(CHROME, .15), hollow=True)
        turned(.28, 2.42, -.06, [(0, .255, 0), (.024, .25, 0)], paint((16, 34, 48), .5, .3))
        bridge(.92, .34, (70, 96, 110), -.14); neck(1.62, TOP, .14, board=(40, 62, 76), y=-.20); strings_(.92, TOP, y=-.25)


def render(n):
    global SC
    SC = scene = setup_scene(SIZE[0], SIZE[1], 220, 0.70)
    # a dark stage: the floor fades into the black of the glass
    floor = material("Floor", (0.010, 0.009, 0.010), 0.0, 0.42, 0.0, 0.35)
    wall = material("Wall", (0.006, 0.006, 0.007), 0.0, 0.9, 0.0, 0.05)
    if KIND == "heads":
        shelf = wood("Shelf", (48, 28, 18), (92, 56, 34), (130, 84, 52), (.5, 3.0, 5.0), .5, .2, across="Z")
        block(-2.6, -.06, 2.6, .10, -.25, 1.8, shelf, .02)
    else:
        block(-9, -.2, 9, 0, -9, 14, floor, 0)
    block(-9, -2, 9, 9, 3.2, .1, wall, 0)
    {"heads": head, "cabs": cab, "bodies": body}[KIND](n)
    mid = H / 2 - (.06 if KIND == "heads" else .08)
    lamp("Key", (-3.6, -6, mid + 4.4), 330, (1.0, 0.95, 0.88), 3.2, 3.2, (0, .2, mid))
    lamp("Fill", (4.6, -6, mid + .6), 110, (0.92, 0.96, 1.0), 4, 4, (0, .2, mid))
    lamp("Rim", (1.5, 2.8, mid + 4.2), 190, (1.0, 0.92, 0.80), 5, 1.2, (0, .4, mid))
    lamp("Front", (0, -8, mid), 60, (1.0, 1.0, 1.0), 6, 3, (0, 0, mid))
    tilt = math.radians(7)
    bpy.ops.object.camera_add(location=(0, -20 * math.cos(tilt), mid + 20 * math.sin(tilt)), rotation=(math.pi / 2 - tilt, 0, 0))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(W, H)
    cam.data.clip_end = 200
    scene.camera = cam
    scene.render.filepath = str(OUT / ("%s_%02d.png" % (KIND, n)))
    bpy.ops.render.render(write_still=True)


for n in ONLY or range({"heads": 10, "cabs": 21, "bodies": 14}[KIND]):
    print("Rendering", KIND, n, flush=True)
    render(n)
