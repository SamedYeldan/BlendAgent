"""Plan compiler: turns a Planner part plan straight into a bpy script - no LLM involved.

Every part type in the plan maps to one deterministic call (box / lathe / tube helpers, or a bpy
primitive with exact sizes). The Coder LLM is then only needed when this first script fails a check
(it gets the compiled script + the feedback and repairs it). This removes a whole class of mistakes
(the 20B Coder "re-interpreting" exact plan values) and saves most of the Coder's tokens.
"""

from __future__ import annotations


def _f(x) -> str:
    return f"{float(x):.4f}".rstrip("0").rstrip(".") if isinstance(x, (int, float)) else repr(x)


def _vec(v) -> str:
    return "(" + ", ".join(_f(c) for c in v) + ")"


def part_code(p: dict) -> list[str]:
    name, prim = p["name"], p.get("primitive", "cube")
    d, loc = p.get("dimensions", [0.1, 0.1, 0.1]), p.get("location", [0, 0, 0])
    n = repr(name)
    if prim == "lathe":
        bx, by = (p.get("base_xy") or [0, 0])[:2]
        prof = "[" + ", ".join(f"({_f(r)}, {_f(z)})" for r, z in p["profile"]) + "]"
        # A profile that ends back on the axis is a closed SOLID (seat disc, knob): a wall thickness would
        # open its top and grow it outwards (wrong size), so thickness only applies to open vessels.
        thick = 0 if float(p["profile"][-1][0]) < 1e-6 else (p.get("thickness", 0) or 0)
        return [f"lathe({n}, {prof}, location=({_f(bx)}, {_f(by)}, 0), thickness={_f(thick)})"]
    if prim == "curve":
        pts = "[" + ", ".join(_vec(q) for q in p["points"]) + "]"
        r = p.get("radius", 0.01)
        rad = "[" + ", ".join(_f(x) for x in r) + "]" if isinstance(r, (list, tuple)) else _f(r)
        return [f"tube({n}, {pts}, {rad})"]
    if prim == "cushion":
        return [f"soft_box({n}, {_vec(d)}, {_vec(loc)}, roundness={_f(p.get('roundness', 0.25) or 0.25)})"]
    if prim == "taper":
        r = float(d[0]) / 2
        ratio = float(p.get("top_ratio", 0.65) or 0.65)
        bottom = float(loc[2]) - float(d[2]) / 2
        return [f"taper({n}, {_f(r)}, {_f(r * ratio)}, {_f(d[2])}, ({_f(loc[0])}, {_f(loc[1])}, {_f(bottom)}))"]
    if prim == "cylinder":
        return [f"bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1, depth=1, location={_vec(loc)})",
                f"o = bpy.context.active_object; o.name = {n}; o.dimensions = {_vec(d)}",
                "bpy.ops.object.shade_smooth_by_angle()"]
    if prim == "cone":
        return [f"bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=1, radius2=0, depth=1, location={_vec(loc)})",
                f"o = bpy.context.active_object; o.name = {n}; o.dimensions = {_vec(d)}",
                "bpy.ops.object.shade_smooth_by_angle()"]
    if prim == "sphere":
        return [f"bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location={_vec(loc)})",
                f"o = bpy.context.active_object; o.name = {n}; o.dimensions = {_vec(d)}",
                "bpy.ops.object.shade_smooth()"]
    if prim == "torus":
        minor = max(float(d[2]) / 2, 0.001)
        major = max(float(d[0]) / 2 - minor, minor * 1.5)
        return [f"bpy.ops.mesh.primitive_torus_add(major_radius={_f(major)}, minor_radius={_f(minor)}, "
                f"location={_vec(loc)})",
                f"o = bpy.context.active_object; o.name = {n}",
                "bpy.ops.object.shade_smooth()"]
    return [f"box({n}, {_vec(d)}, {_vec(loc)}, bevel={_f(min(float(x) for x in d) * 0.08)})"]


def compile_plan(plan: dict) -> str:
    """Return a complete bpy script for the plan (uses the predefined box/lathe/tube helpers)."""
    lines = ["import bpy", "import math", "", f"# Compiled from the part plan for: {plan.get('object')}"]
    for p in plan.get("parts", []):
        lines.append(f"# {p['name']} ({p.get('primitive', 'cube')}): {p.get('notes', '')}".rstrip(": "))
        lines += part_code(p)
    return "\n".join(lines) + "\n"
