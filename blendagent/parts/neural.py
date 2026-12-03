"""Generated meshes: bring a mesh made by a free image-to-3D model (blendagent/tools/neural.py: TRELLIS /
Hunyuan3D-2 on Hugging Face Spaces) into the scene as a clean asset: one object, real-world size, standing on
z = 0, centred, a moderate polygon count, smooth shading, and a texture (the model's own, or the source image
projected from the front and back when the model gave a bare white mesh).
"""


def _project_image(obj, image_path, base_color=None, front=(0, -1, 0)):
    """UV-map the mesh by projecting it onto the XZ plane (the image was the object's front view) and give it
    the image as colour. The back side gets the same image mirrored; the colour of the cut-out's edge is used
    where the projection hits the transparent background."""
    me = obj.data
    layer = (me.uv_layers.active or me.uv_layers[0]) if me.uv_layers else me.uv_layers.new(name="UVMap")
    me.uv_layers.active = layer
    xs = [v.co.x for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    img = bpy.data.images.load(image_path, check_existing=True)
    w, h = img.size
    # the cut-out's opaque box inside the image (the object fills only part of it)
    px = img.pixels[:]
    bx0, bx1, by0, by1 = w, 0, h, 0
    for y in range(0, h, 4):
        row = y * w * 4
        for x in range(0, w, 4):
            if px[row + x * 4 + 3] > 0.5:
                bx0, bx1, by0, by1 = min(bx0, x), max(bx1, x), min(by0, y), max(by1, y)
    if bx1 <= bx0:
        bx0, bx1, by0, by1 = 0, w, 0, h
    u0, u1, v0, v1 = bx0 / w, bx1 / w, by0 / h, by1 / h
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            u = (co.x - x0) / max(x1 - x0, 1e-6)
            v = (co.z - z0) / max(z1 - z0, 1e-6)
            layer.data[li].uv = (u0 + u * (u1 - u0), v0 + v * (v1 - v0))
    mat = bpy.data.materials.new(f"{obj.name}_Projected")
    mat.use_nodes = True
    nt = mat.node_tree
    b = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "EXTEND"
    if base_color:      # the picture only shows the front: faces turned away get the object's average colour
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
        rng = nt.nodes.new("ShaderNodeMapRange")
        rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = -0.15, -0.65
        nt.links.new(sep.outputs["Y"], rng.inputs["Value"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(rng.outputs["Result"], mix.inputs["Factor"])
        mix.inputs[6].default_value = (*base_color[:3], 1.0)
        nt.links.new(tex.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    else:
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    mat.diffuse_color = (0.6, 0.6, 0.6, 1)
    me.materials.clear()
    me.materials.append(mat)
    return mat


def _drop_debris(obj, keep=0.02):
    """Delete loose bits (disconnected pieces with under `keep` of the vertices): generated meshes often carry
    small floating fragments, which also spoil the size and the texture projection."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # textured meshes are split along UV seams: weld coincident vertices first (UVs live on the loops, they stay)
    span = max(max(v.co[i] for v in bm.verts) - min(v.co[i] for v in bm.verts) for i in range(3)) if bm.verts else 1
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=span * 1e-5)
    bm.verts.ensure_lookup_table()
    seen, parts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            comp.append(x)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        parts.append(comp)
    total = len(bm.verts)
    drop = [v for comp in parts if len(comp) < keep * total for v in comp]
    if drop and len(drop) < total:
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()
    return obj


def import_generated(name, path, size=(0.0, 0.0, 0.0), location=(0, 0, 0), image=None, faces=60000, up="Y",
                     facing=0.0, base_color=None):
    """A mesh made by an image-to-3D model (.glb / .obj file) as a finished asset. size = real (x, y, z) in metres:
    the mesh is scaled uniformly so its HEIGHT matches size z (or its longest side matches the largest value when
    z is 0); it then stands on z = 0 at `location`, centred. faces = target polygon count (decimate). image = the
    source picture: projected as the colour texture when the mesh has none (base_color = linear colour for the faces
    the picture does not show). facing = degrees to turn it around Z
    (its front should face -Y). Returns the object.
    TAGS: generated, neural, image to 3d, scan, organic, sculpture, animal, character, food, mesh, import
    RANGES: faces 2000-200000, facing -180-180
    EXAMPLE:
        b = make_blob_body("Stand_In", ((0, 0, 0.2, 0.2),))
        mat_plastic(b, (0.8, 0.5, 0.2))
    """
    before = set(bpy.data.objects)
    if str(path).lower().endswith((".glb", ".gltf")):
        bpy.ops.import_scene.gltf(filepath=str(path))
    else:
        bpy.ops.wm.obj_import(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"no mesh in {path}")
    for o in meshes:                                  # bake parents / empties into the mesh, drop the rest
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    obj = join(meshes, name)
    _bake(obj, Matrix.Identity(4))
    _drop_debris(obj)
    if up == "Y":                                     # glTF from these models is Y-up after import: already Z-up
        pass
    if facing:
        _bake(obj, Matrix.Rotation(math.radians(facing), 4, "Z"))
    # scale to the real size
    vs = [v.co for v in obj.data.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    dims = hi - lo
    sx, sy, sz = (float(s) for s in size)
    if sz > 0:
        k = sz / max(dims.z, 1e-6)
    elif max(sx, sy) > 0:
        k = max(sx, sy) / max(max(dims.x, dims.y), 1e-6)
    else:
        k = 1.0
    c = (lo + hi) / 2
    obj.data.transform(Matrix.Scale(k, 4) @ Matrix.Translation((-c.x, -c.y, -lo.z)))
    obj.data.update()
    # moderate polygon count
    n = len(obj.data.polygons)
    if faces and n > faces:
        m = obj.modifiers.new("Decimate", "DECIMATE")
        m.ratio = faces / n
        _apply_mods(obj)
    _sel(obj)
    bpy.ops.object.shade_smooth()
    obj.location = location
    if image and not any(s.material for s in obj.material_slots if s.material and s.material.node_tree and
                         any(nd.type == "TEX_IMAGE" for nd in s.material.node_tree.nodes)):
        _project_image(obj, image, base_color)
    for slot in obj.material_slots:      # generated textures must render solid (no alpha see-through)
        m = slot.material
        b = m.node_tree.nodes.get("Principled BSDF") if m and m.node_tree else None
        if b is not None and "Alpha" in b.inputs:
            for link in list(b.inputs["Alpha"].links):
                m.node_tree.links.remove(link)
            b.inputs["Alpha"].default_value = 1.0
        if m is not None and hasattr(m, "surface_render_method"):
            m.surface_render_method = "DITHERED"
    obj["generated_from"] = str(path)
    return obj
