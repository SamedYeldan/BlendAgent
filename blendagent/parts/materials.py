"""Material presets built on paint(): wood species, fabrics, metals, glass, ceramic, plastic, stone, plants.

Each takes one object or a list of objects and returns the material. Wood grain / brushed metal follow each
part's long axis automatically.
"""

_WOOD = {"oak": (0.46, 0.3, 0.16), "walnut": (0.24, 0.14, 0.08), "pine": (0.72, 0.54, 0.33),
         "cherry": (0.5, 0.23, 0.13), "birch": (0.8, 0.68, 0.5), "mahogany": (0.36, 0.13, 0.08),
         "teak": (0.52, 0.34, 0.18), "weathered": (0.42, 0.4, 0.36), "dark": (0.16, 0.1, 0.06)}


def mat_wood(objs, species="oak", painted=None):
    """Wood with grain along each part's long axis. species: oak, walnut, pine, cherry, birch, mahogany, teak,
    weathered, dark. painted=(r, g, b) gives painted wood (no grain, satin).
    TAGS: material, wood, timber, oak, walnut, pine, grain, furniture
    OPTIONS: species=oak|walnut|pine|cherry|birch|mahogany|teak|weathered|dark
    EXAMPLE:
        b = box("Plank", (0.6, 0.15, 0.03), (0, 0, 0.015), bevel=0.004)
        mat_wood(b, "walnut")
    """
    if painted:
        return paint(objs, "PaintedWood", painted, 0.45)
    tex = "weathered_brown_planks" if species == "weathered" else "oak_veneer_01"
    return paint(objs, f"Wood_{species}", _WOOD.get(species, _WOOD["oak"]), 0.58, kind="wood", texture=tex,
                 tint=species != "weathered")


def mat_fabric(objs, color=(0.35, 0.38, 0.45), kind="linen"):
    """Upholstery and cloth. kind: linen / wool / cotton (woven bump), velvet (soft sheen), leather (smooth, semi
    glossy).
    TAGS: material, fabric, cloth, linen, velvet, leather, upholstery, cushion, curtain
    OPTIONS: kind=linen|wool|cotton|velvet|leather
    EXAMPLE:
        c = soft_box("Cushion", (0.5, 0.5, 0.12), (0, 0, 0.06))
        mat_fabric(c, (0.55, 0.3, 0.25), "velvet")
    """
    if kind == "leather":
        return paint(objs, f"Leather_{color}", color, 0.42, texture="brown_leather", tint=True)
    tex = {"velvet": "velour_velvet", "wool": "poly_wool_herringbone"}.get(kind, "rough_linen")
    mat = paint(objs, f"Fabric_{kind}_{color}", color, 0.95 if kind == "velvet" else 0.88, kind="fabric", texture=tex,
                tint=True)
    if mat and kind == "velvet":
        b = mat.node_tree.nodes.get("Principled BSDF")       # (also on the textured version)
        for key in ("Sheen Weight", "Sheen"):
            if key in b.inputs:
                b.inputs[key].default_value = 0.8
    return mat


_METAL = {"steel": ((0.78, 0.78, 0.8), 0.32), "chrome": ((0.92, 0.92, 0.94), 0.06),
          "brass": ((0.86, 0.66, 0.32), 0.28), "copper": ((0.85, 0.48, 0.3), 0.3), "gold": ((1.0, 0.77, 0.34), 0.2),
          "iron": ((0.3, 0.3, 0.31), 0.62), "aluminium": ((0.86, 0.87, 0.89), 0.38),
          "black": ((0.05, 0.05, 0.055), 0.4), "rusty": ((0.42, 0.22, 0.12), 0.8)}


def mat_metal(objs, kind="steel"):
    """Metal with brushed streaks. kind: steel, chrome, brass, copper, gold, iron (cast, dark), aluminium,
    black (powder coated), rusty.
    TAGS: material, metal, steel, chrome, brass, copper, iron, gold, aluminium
    OPTIONS: kind=steel|chrome|brass|copper|gold|iron|aluminium|black|rusty
    EXAMPLE:
        s = make_turned_solid("Knob", outline=[[0, 1], [0.6, 0.9], [1, 0.3]], height=0.05, max_radius=0.03)
        mat_metal(s, "brass")
    """
    color, rough = _METAL.get(kind, _METAL["steel"])
    return paint(objs, f"Metal_{kind}", color, rough, metallic=0.0 if kind == "black" else 1.0, kind="metal",
                 texture="rusty_metal_02" if kind == "rusty" else None)


def mat_glass(objs, tint=(0.95, 0.97, 1.0), frosted=False):
    """Clear glass (transmission). tint: colour, e.g. green bottle (0.25, 0.45, 0.25), amber (0.75, 0.45, 0.15).
    frosted=True: matte, blurry glass.
    TAGS: material, glass, clear, transparent, crystal, bottle, window
    EXAMPLE:
        g = make_vessel("Cup", height=0.09, max_radius=0.035)
        mat_glass(g)
    """
    mat = paint(objs, f"Glass_{tint}_{frosted}", tint, glass=True)
    if mat and frosted:
        mat.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.35
    return mat


def mat_ceramic(objs, color=(0.93, 0.91, 0.87), glazed=True):
    """Ceramic / porcelain (glazed: glossy) or terracotta / clay (glazed=False: matte).
    TAGS: material, ceramic, porcelain, pottery, clay, terracotta, glaze, tableware
    EXAMPLE:
        b = make_bowl("Bowl")
        mat_ceramic(b, (0.7, 0.35, 0.2), glazed=False)
    """
    return paint(objs, f"Ceramic_{color}_{glazed}", color, 0.12 if glazed else 0.75)


def mat_plastic(objs, color=(0.9, 0.2, 0.15), glossy=True):
    """Plastic or rubber (glossy=False: matte rubber, tyres, grips).
    TAGS: material, plastic, rubber, glossy, matte, toy, tyre
    EXAMPLE:
        b = box("Case", (0.2, 0.1, 0.06), (0, 0, 0.03), bevel=0.01)
        mat_plastic(b, (0.1, 0.4, 0.8))
    """
    return paint(objs, f"Plastic_{color}_{glossy}", color, 0.25 if glossy else 0.85)


_STONE = {"granite": (0.5, 0.48, 0.46), "marble": (0.9, 0.89, 0.86), "concrete": (0.6, 0.59, 0.56),
          "sandstone": (0.78, 0.66, 0.48), "slate": (0.25, 0.27, 0.3), "brick": (0.55, 0.25, 0.17),
          "mossy": (0.38, 0.42, 0.3)}


def mat_stone(objs, kind="granite"):
    """Rough stone surface with small bumps. kind: granite, marble (polished), concrete, sandstone, slate, brick,
    mossy.
    TAGS: material, stone, rock, granite, marble, concrete, brick, slate
    OPTIONS: kind=granite|marble|concrete|sandstone|slate|brick|mossy
    EXAMPLE:
        r = make_rock("Rock")
        mat_stone(r, "sandstone")
    """
    tex = {"granite": "rock_face_03", "marble": "marble_01", "concrete": "concrete_floor_02",
           "brick": "red_brick_03"}.get(kind)
    return paint(objs, f"Stone_{kind}", _STONE.get(kind, _STONE["granite"]), 0.3 if kind == "marble" else 0.85,
                 kind="stone", texture=tex)


def mat_plant(objs, kind="leaf", color=None):
    """Plant materials. kind: leaf (green, slightly glossy), dry_leaf, bark (dark streaked wood), petal (pass color),
    moss, grass.
    TAGS: material, plant, leaf, bark, petal, flower, moss, grass, foliage
    OPTIONS: kind=leaf|dry_leaf|bark|petal|moss|grass
    EXAMPLE:
        l = make_leaf_cluster("Leaves", radius=0.3, location=(0, 0, 0.22), count=60, leaf_size=0.07, ground=True)
        mat_plant(l, "leaf")
    """
    presets = {"leaf": ((0.12, 0.35, 0.1), 0.45, None), "dry_leaf": ((0.55, 0.38, 0.12), 0.7, None),
               "bark": ((0.22, 0.15, 0.1), 0.9, "wood"), "petal": ((0.9, 0.35, 0.5), 0.5, None),
               "moss": ((0.2, 0.32, 0.1), 0.95, "fabric"), "grass": ((0.2, 0.45, 0.12), 0.6, None)}
    c, rough, k = presets.get(kind, presets["leaf"])
    return paint(objs, f"Plant_{kind}_{color}", color or c, rough, kind=k,
                 texture="bark_brown_02" if kind == "bark" else None)


def mat_light(objs, color=(1.0, 0.86, 0.62), strength=8.0):
    """Glowing material (emission): light bulbs, lamp panels, screens, LEDs, lanterns, candle flames, neon.
    TAGS: material, light, emission, glow, bulb, lamp, screen, led, neon
    RANGES: strength 0.5-50
    EXAMPLE:
        b = make_turned_solid("Bulb", outline=[[0, 0.4], [0.5, 1], [1, 0.3]], height=0.1, max_radius=0.03)
        mat_light(b)
    """
    mat = paint(objs, f"Light_{color}_{strength}", color, 0.4)
    if mat:
        b = mat.node_tree.nodes.get("Principled BSDF")
        for key in ("Emission Color", "Emission"):
            if key in b.inputs:
                b.inputs[key].default_value = (*color[:3], 1.0)
                break
        if "Emission Strength" in b.inputs:
            b.inputs["Emission Strength"].default_value = strength
    return mat
