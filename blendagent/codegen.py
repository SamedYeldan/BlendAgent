"""Prompt + code-extraction helpers shared by the baseline and the agents."""

from __future__ import annotations

import re

SYSTEM_PROMPT = """You are an expert Blender Python (bpy) programmer.
Write ONE complete Python script for Blender 5.x that builds the requested 3D object.
Rules:
- The scene starts empty. Do not add cameras or lights.
- Use only bpy and mathutils (and math). Units are meters; Z is up; the object rests on the floor (z=0).
- Use realistic real-world dimensions.
- Give every object a descriptive name. Keep parts as separate objects (do not join them).
- Common pitfall: primitive_cube_add(size=2) makes a 2 m cube, and primitive_cube_add(size=1) a 1 m cube.
  To get an exact size, create the primitive and then set obj.dimensions = (x, y, z) instead of guessing scale.
- A primitive's location is its CENTER: a part of height h standing on surface z0 has center z = z0 + h/2.
- Default orientations: cylinder/cone axis is Z; primitive_torus_add lies flat in the XY plane (hole along Z).
  A mug handle on the +X side must be vertical with its hole along Y: rotation_euler = (math.radians(90), 0, 0).
- Compute every position from your own dimension variables. Do NOT read obj.bound_box or obj.dimensions
  to place things: bound_box is in LOCAL coordinates and values are stale until the scene updates.
- Return only the code in a single ```python block, no explanation."""


HELPERS_PROMPT = """
Predefined helper functions (already defined in the script environment - call them, do NOT redefine or import them):
- box(name, size, center, bevel=0.0, rotation=(0, 0, 0)) -> object. Box with EXACT size (x, y, z) centred at center;
  bevel > 0 rounds the edges (e.g. 0.01).
- lathe(name, profile, location=(0, 0, 0), thickness=0.0) -> object. Revolves a list of (radius, z) points around
  the vertical axis at location (potter's wheel): vases, bottles, cups, bowls, lamp shades, round bodies.
  Solid: profile starts and ends at radius 0. Open hollow vessel: outer wall line only + thickness (e.g. 0.004).
- tube(name, points, radius) -> object. Round pipe along a smooth curve through world points: handles, hooks,
  arms, bent stems, pipes; radius may be a list (one per point) for a taper.
When the part plan says lathe(...) or tube(...) for a part, call exactly that helper with those values and do not
move the returned object: lathe's location is the bottom of the axis (usually z = 0), tube points are world coordinates.
- soft_box(name, size, center, roundness=0.25, rotation=(0, 0, 0)) -> object. Puffy rounded box: cushions,
  mattresses, pillows, padded armrests.
- taper(name, bottom_radius, top_radius, height, location) -> object. Round tapered post standing on location
  (x, y, bottom z): furniture legs, lamp stems, pedestals.
Other primitives: use box() for boxes and bpy.ops.mesh.primitive_*_add for cylinders, spheres, cones, tori.
The tested parts library is predefined too (make_* parts, mat_* materials, array_linear / array_circular /
along_path / scatter / mirror_copy, bevel_edges, carve, inset_panel, join, asset): when a script calls them, keep
using them and fix their arguments instead of rewriting them."""


def extract_code(text: str) -> str:
    # Closing fence is optional: a long reply can be cut off before it.
    m = re.search(r"```(?:python)?[ \t]*\n(.*?)(?:```|\Z)", text, re.DOTALL)
    return (m.group(1) if m else text).strip()
