"""Helper functions that are predefined inside every script run by execute_script.

blender_side.py exec()s this file into the script's globals before the generated code runs, so
LLM-written code can call box(), lathe() and tube() directly. They wrap the bpy recipes that the
20B model most often gets wrong (exact sizes, revolve profiles, bent pipes).

This file runs inside Blender's Python: only bpy / mathutils / math.
"""

import math

import bpy
from mathutils import Vector


def _link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _activate(obj):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def box(name, size, center, bevel=0.0, rotation=(0.0, 0.0, 0.0)):
    """Box with EXACT size (x, y, z) in metres centred at `center`; optional rounded edges (bevel width)."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        m = obj.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 3, "ANGLE"
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    return obj


def smooth_profile(profile, per_segment=8):
    """Catmull-Rom curve through the profile points: a few control points become a smooth outline (no facets).
    Points on the axis (radius 0) and the flat base row stay exact; nothing leaves the lowest..highest point range."""
    pts = [(float(r), float(z)) for r, z in profile]
    if len(pts) < 3:
        return pts
    zmin, zmax = min(z for _, z in pts), max(z for _, z in pts)
    out = []
    ext = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        flat = abs(p1[1] - p2[1]) < 1e-6 and (p1[0] < 1e-6 or p2[0] < 1e-6)   # flat base / cap: keep straight
        for k in range(per_segment):
            t = k / per_segment
            if flat:
                r = p1[0] + (p2[0] - p1[0]) * t
                z = p1[1]
            else:
                t2, t3 = t * t, t * t * t
                r = 0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                           + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                z = 0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                           + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((max(r, 0.0), min(max(z, zmin), zmax)))
    out.append(pts[-1])
    return out


def lathe(name, profile, location=(0.0, 0.0, 0.0), thickness=0.0, steps=64, smooth=True):
    """Revolve a profile around the vertical axis (like a potter's wheel).

    profile: list of (radius, z) points, radius = distance from the axis, z = height (added to location z).
      - SOLID shape (vase body, bottle, lamp base): start AND end on the axis (radius 0), e.g.
        [(0, 0), (0.08, 0), (0.1, 0.15), (0.05, 0.3), (0, 0.3)].
      - OPEN hollow vessel (cup, bowl, vase with an opening): give only the outer wall line, starting on
        the axis at the bottom and ending at the rim, and set thickness (wall, metres), e.g.
        [(0, 0), (0.05, 0), (0.06, 0.12)] with thickness=0.004.
    location: (x, y, z) of the axis bottom.
    Use 6-12 points along curved parts of the outline (e.g. a belly or a neck): with smooth=True (default) a
    smooth curve is drawn through them, so the result has no facets.
    """
    profile = [(float(r), float(z)) for r, z in profile]
    if smooth:
        profile = smooth_profile(profile)
    if thickness:
        # An open vessel must not be closed at the top: drop trailing points that return to the axis.
        while len(profile) > 2 and profile[-1][0] < 1e-6:
            profile.pop()
    verts = [(r, 0.0, z) for r, z in profile]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [(i, i + 1) for i in range(len(verts) - 1)], [])
    obj = _link(bpy.data.objects.new(name, mesh))
    m = obj.modifiers.new("Lathe", "SCREW")
    m.axis, m.angle, m.steps, m.render_steps = "Z", math.radians(360), steps, steps
    m.use_merge_vertices, m.merge_threshold = True, 0.0001
    m.use_normal_calculate = True
    if thickness:
        obj.modifiers.new("Wall", "SOLIDIFY").thickness = -abs(thickness)     # wall grows inwards
    _activate(obj)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    obj.location = location
    return obj


def tube(name, points, radius):
    """Round pipe through 3D `points` (world coordinates) on a smooth curve: handles, pipes, bent stems,
    arms, rails, hoses. radius: one number, or one value per point for a tapered tube."""
    radii = list(radius) if isinstance(radius, (list, tuple)) else [radius] * len(points)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", 1.0, 4, True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, co, r in zip(sp.bezier_points, points, radii):
        bp.co, bp.radius = Vector(co), r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    obj = _link(bpy.data.objects.new(name, cu))
    _activate(obj)
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.shade_smooth()
    return bpy.context.active_object


HELPER_NAMES = ("box", "lathe", "tube", "soft_box", "taper", "paint", "smooth_profile", "uv_world")


def soft_box(name, size, center, roundness=0.25, rotation=(0.0, 0.0, 0.0)):
    """Puffy rounded box (cushions, mattresses, padded armrests, upholstered seats): bevel + subdivision,
    keeps roughly the given size. roundness 0.1 (firm) .. 0.4 (very puffy)."""
    obj = box(name, size, center, bevel=max(min(size) * roundness, 0.002), rotation=rotation)
    m = obj.modifiers.new("Soft", "SUBSURF")
    m.levels = 2
    _activate(obj)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    return obj


def taper(name, bottom_radius, top_radius, height, location, vertices=32):
    """Round tapered post standing on `location` (x, y, bottom z): table/chair/sofa legs, lamp stems,
    pedestals. Bevelled ends so it does not look like a raw cylinder."""
    x, y, z = location
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=bottom_radius, radius2=top_radius, depth=height,
                                    location=(x, y, z + height / 2))
    obj = bpy.context.active_object
    obj.name = name
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments, m.limit_method = min(bottom_radius, top_radius) * 0.3, 2, "ANGLE"
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    return obj


def _surface(mat, kind, color, axis=2):
    """Procedural detail so flat colours read as real materials: wood grain (streaks along `axis`, the part's
    long axis), fabric weave, brushed metal."""
    nt = mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    if kind == "wood":
        scale = [9.0, 9.0, 9.0]
        scale[axis] = 0.35                                     # stretched noise = long grain streaks
        mp.inputs["Scale"].default_value = scale
        noise.inputs["Scale"].default_value = 6.0
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Distortion"].default_value = 1.5
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.75
        ramp.color_ramp.elements[0].color = (*(c * 0.6 for c in color[:3]), 1)
        ramp.color_ramp.elements[1].color = (*color[:3], 1)
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        bump.inputs["Strength"].default_value = 0.06
    else:
        noise.inputs["Scale"].default_value = {"fabric": 400.0, "metal": 60.0}.get(kind, 120.0)
        noise.inputs["Detail"].default_value = 8.0
        if kind == "metal":
            sc = [1.0, 1.0, 1.0]
            sc[axis] = 0.03                                    # brushed streaks
            mp.inputs["Scale"].default_value = sc
        bump.inputs["Strength"].default_value = {"fabric": 0.35, "metal": 0.05}.get(kind, 0.1)
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])


_GRAIN_ON_U = ("weathered_brown_planks",)     # texture sets whose grain runs left-right in the image


def _texture_files(set_id):
    """{diff, nor, rough} paths of a downloaded CC0 texture set, or None (then paint() stays procedural)."""
    base = globals().get("TEXTURE_DIR")
    if not base or not set_id:
        return None
    import os
    d = os.path.join(base, set_id)
    files = {k: os.path.join(d, f"{k}.jpg") for k in ("diff", "nor", "rough")}
    if not all(os.path.exists(f) for f in files.values()):
        return None
    tint = os.path.join(d, "tint.jpg")
    files["tint"] = tint if os.path.exists(tint) else None
    try:          # real size of one texture repeat (metres), from Poly Haven's metadata
        with open(os.path.join(d, "tile.txt"), encoding="utf-8") as f:
            files["tile"] = float(f.read().strip())
    except (OSError, ValueError):
        files["tile"] = None
    return files


def uv_world(obj, tile=1.0, grain_axis=None, grain_on_u=False):
    """Real-world-scale UVs (box projection: each face takes the two world axes it faces most, 1 UV unit =
    `tile` metres), so textures have the same scale on every part and survive GLB export. grain_axis (0/1/2):
    that world axis goes along V (wood grain along the part's length), or along U with grain_on_u=True."""
    if obj.type != "MESH":
        return obj
    me = obj.data
    layer = (me.uv_layers.active or me.uv_layers[0]) if me.uv_layers else me.uv_layers.new(name="UVMap")
    me.uv_layers.active = layer
    uv = layer.data
    mw = obj.matrix_world
    rot = mw.to_3x3()
    verts = [mw @ v.co for v in me.vertices]
    for poly in me.polygons:
        n = rot @ poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        if grain_axis is not None and grain_axis == (b if grain_on_u else a):
            a, b = b, a
        for li in poly.loop_indices:
            co = verts[me.loops[li].vertex_index]
            uv[li].uv = (co[a] / tile, co[b] / tile)
    return obj


def _image_node(nt, path, non_color=False):
    img = bpy.data.images.load(path, check_existing=True)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = img
    return node


def _mean_color(img):
    """Average LINEAR colour of an image (img.pixels of an 8-bit sRGB image are sRGB values)."""
    px = list(img.pixels[:])
    n = len(px) // 4
    step = max(1, n // 4000) * 4

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return [sum(lin(v) for v in px[ch::step]) / max(len(px[ch::step]), 1) for ch in range(3)]


def _textured(mat, files, color, tint, roughness):
    """Image based PBR material: colour (optionally tinted to `color`), roughness and normal maps on the UVs."""
    nt = mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    diff = _image_node(nt, files["tint"] if tint and files.get("tint") else files["diff"])
    if tint:      # Multiply by a constant colour (the glTF exporter turns this into baseColorFactor)
        mean = _mean_color(diff.image)
        # requested colours are read as screen (sRGB-like) colours, the way people and LLMs pick them: walnut
        # (0.24, 0.14, 0.08) is a dark brown, not the pale tan the same numbers give as linear values
        target = [max(c, 0.0) ** 2.0 for c in color[:3]]
        fac = [min(1.0, max(0.01, target[i] / max(mean[i], 1e-3))) for i in range(3)]
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(diff.outputs["Color"], mix.inputs[6])
        mix.inputs[7].default_value = (*fac, 1.0)
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    else:
        nt.links.new(diff.outputs["Color"], b.inputs["Base Color"])
    rough = _image_node(nt, files["rough"], non_color=True)
    nt.links.new(rough.outputs["Color"], b.inputs["Roughness"])
    nrm = _image_node(nt, files["nor"], non_color=True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.8
    nt.links.new(nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])


def paint(objs, name, color, roughness=0.5, metallic=0.0, glass=False, kind=None, texture=None, tint=False,
          tile=1.0):
    """Give one or more objects a simple realistic material (Principled BSDF). color: (r, g, b) 0..1.
    glass=True makes it clear glass (transmission). kind="wood" | "fabric" | "metal" adds grain / weave /
    brushed detail (wood grain follows each part's long axis). Reuses materials with the same name.
    Typical: wood (0.45, 0.28, 0.15) rough 0.6 kind="wood"; fabric (0.35, 0.38, 0.45) rough 0.9 kind="fabric";
    metal (0.8, 0.8, 0.82) rough 0.3 metallic 1 kind="metal"; ceramic (0.9, 0.88, 0.84) rough 0.25;
    glass color (0.95, 0.97, 1.0) glass=True.
    texture = id of a downloaded CC0 PBR set (assets/textures/<id>): image colour / roughness / normal maps on
    real-world UVs (tile = metres per texture repeat); tint=True recolours it to `color`. Without the files the
    procedural look is used."""
    files = None if glass else _texture_files(texture)
    if files:
        mname = f"{name}_tex"
        mat = bpy.data.materials.get(mname)
        if mat is None:
            mat = bpy.data.materials.new(mname)
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            bsdf.inputs["Metallic"].default_value = metallic
            _textured(mat, files, color, tint, roughness)
            mat.diffuse_color = (*color[:3], 1.0)
        for o in objs if isinstance(objs, (list, tuple)) else [objs]:
            if getattr(o, "data", None) is None or not hasattr(o.data, "materials"):
                continue
            d = o.dimensions
            uv_world(o, files["tile"] or tile, max(range(3), key=lambda i: d[i]) if kind == "wood" else None,
                     grain_on_u=texture in _GRAIN_ON_U)
            o.data.materials.clear()
            o.data.materials.append(mat)
        return mat

    def material(axis):
        mname = f"{name}_{'XYZ'[axis]}" if kind in ("wood", "metal") and not glass else name
        mat = bpy.data.materials.get(mname)
        if mat is not None:
            return mat
        mat = bpy.data.materials.new(mname)
        mat.use_nodes = True
        b = mat.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*color[:3], 1.0)
        b.inputs["Roughness"].default_value = 0.04 if glass else roughness
        b.inputs["Metallic"].default_value = metallic
        if glass:
            for key in ("Transmission Weight", "Transmission"):
                if key in b.inputs:
                    b.inputs[key].default_value = 1.0
            b.inputs["IOR"].default_value = 1.45
            for attr, val in (("use_raytrace_refraction", True), ("surface_render_method", "DITHERED")):
                if hasattr(mat, attr):
                    setattr(mat, attr, val)
        elif kind:
            _surface(mat, kind, color, axis)
        mat.diffuse_color = (*color[:3], 0.35 if glass else 1.0)   # Workbench/viewport colour
        return mat

    last = None
    for o in objs if isinstance(objs, (list, tuple)) else [objs]:
        if getattr(o, "data", None) is None or not hasattr(o.data, "materials"):
            continue
        d = o.dimensions
        axis = max(range(3), key=lambda i: d[i])
        last = material(axis)
        o.data.materials.clear()
        o.data.materials.append(last)
    return last
