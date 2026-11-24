"""TITLE: Clump of grass made of many thin bent tapering blades
TAGS: grass, grass clump, tuft, lawn, meadow, weeds, blades, vegetation, nature, from_pydata, procedural, seed, game asset
NOTES: Each blade is a thin strip mesh built by hand with mesh.from_pydata: SEGMENTS rows of two
vertices whose width shrinks to a point at the tip, bent with a quadratic curve in a random direction
(tip leans out more than the base). Blades start inside a small circle at z = 0 with random height,
lean and twist, and are all built into ONE mesh (one object, cheap to scatter). A SOLIDIFY gives the
blades a tiny thickness so they render from both sides. Change SEED/COUNT/RADIUS for variety.
"""
import bpy
import math
import random

SEED, COUNT, RADIUS, SEGMENTS = 8, 70, 0.12, 5
random.seed(SEED)

verts, faces = [], []
for b in range(COUNT):
    r = RADIUS * math.sqrt(random.random())
    a = random.uniform(0, 2 * math.pi)
    bx, by = r * math.cos(a), r * math.sin(a)
    h = random.uniform(0.18, 0.4)
    w = random.uniform(0.006, 0.012)
    lean_dir = random.uniform(0, 2 * math.pi)
    lean = random.uniform(0.05, 0.25) * h + r * 0.6            # outer blades lean out more
    twist = random.uniform(0, math.pi)
    start = len(verts)
    for s in range(SEGMENTS + 1):
        t = s / SEGMENTS
        cx = bx + math.cos(lean_dir) * lean * t * t
        cy = by + math.sin(lean_dir) * lean * t * t
        cz = h * t * (1 - 0.15 * t)                             # bend lowers the tip a bit
        half = w * (1 - t) + 0.0005
        dx, dy = math.cos(twist) * half, math.sin(twist) * half
        verts += [(cx - dx, cy - dy, cz), (cx + dx, cy + dy, cz)]
    for s in range(SEGMENTS):
        i = start + 2 * s
        faces.append((i, i + 1, i + 3, i + 2))

me = bpy.data.meshes.new("Grass_Clump")
me.from_pydata(verts, [], faces)
me.update()
grass = bpy.data.objects.new("Grass_Clump", me)
bpy.context.scene.collection.objects.link(grass)
sol = grass.modifiers.new("Thickness", "SOLIDIFY")
sol.thickness = 0.0015
bpy.context.view_layer.objects.active = grass
grass.select_set(True)
bpy.ops.object.modifier_apply(modifier=sol.name)
bpy.ops.object.shade_smooth()
