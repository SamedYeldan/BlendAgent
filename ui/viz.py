"""Plotly figures shared by the pages: 3D mesh viewer, plan-vs-reality boxes, score gauge, node timeline."""

from __future__ import annotations

import colorsys
import math

import plotly.graph_objects as go
import streamlit as st

from ui.theme import ACCENT, ACCENT_2, CRITICAL, GOOD, GRID, INK, INK_2, MUTED, SERIES, WARN

NODE_LABELS = {"retrieve": "RAG", "plan": "Planner", "edit": "Planner (edit)", "replan": "Replan",
               "write_code": "Compiler/Coder", "execute": "Blender", "validate": "Validator",
               "react": "ReAct Coder", "critic": "Critic"}
NODE_COLORS = {"retrieve": SERIES[6], "plan": SERIES[0], "edit": SERIES[0], "replan": SERIES[0],
               "write_code": SERIES[2], "execute": SERIES[1], "validate": SERIES[5], "react": SERIES[7],
               "critic": SERIES[4]}


@st.cache_data(show_spinner=False, max_entries=64)
def load_mesh(blend_path: str) -> dict | None:
    from blendagent.tools.mesh_export import export_mesh
    return export_mesh(blend_path)


def _part_colors(n: int, clay: bool) -> list[str]:
    if clay:
        return ["#c9cbd6"] * n
    out = []
    for i in range(n):   # evenly spread hues for part identity in a 3D model (not a data series)
        r, g, b = colorsys.hls_to_rgb((0.72 + i / max(n, 1)) % 1, 0.66, 0.55)
        out.append(f"rgb({int(r * 255)},{int(g * 255)},{int(b * 255)})")
    return out


def mesh_figure(mesh: dict, clay: bool = False, wire: bool = False, height: int = 620, spin: bool = True) -> go.Figure:
    objs = [o for o in mesh["objects"] if o["i"]]
    colors = _part_colors(len(objs), clay)
    fig = go.Figure()
    for o, c in zip(objs, colors):
        fig.add_trace(go.Mesh3d(
            x=o["x"], y=o["y"], z=o["z"], i=o["i"], j=o["j"], k=o["k"], name=o["name"], color=c,
            flatshading=False, opacity=1.0, showlegend=True, hovertemplate=f"<b>{o['name']}</b><extra></extra>",
            lighting=dict(ambient=0.42, diffuse=0.85, specular=0.35, roughness=0.45, fresnel=0.25),
            lightposition=dict(x=1800, y=-1200, z=2600)))
        if wire and len(o["i"]) < 9000:
            xs, ys, zs = [], [], []
            for a, b, cc in zip(o["i"], o["j"], o["k"]):
                for p in (a, b, cc, a):
                    xs.append(o["x"][p]); ys.append(o["y"][p]); zs.append(o["z"][p])
                xs.append(None); ys.append(None); zs.append(None)
            fig.add_trace(go.Scatter3d(x=xs, y=ys, z=zs, mode="lines", line=dict(color="rgba(34,211,238,.35)", width=1),
                                       hoverinfo="skip", showlegend=False))
    b = mesh.get("bounds") or {"min": [-1, -1, 0], "max": [1, 1, 1]}
    lo, hi = b["min"], b["max"]
    span = max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], 1e-3)
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    g = 0.75 * max(hi[0] - lo[0], hi[1] - lo[1]) + 0.15 * span
    # floor disc with a soft grid
    n = 10
    for t in range(n + 1):
        v = -g + 2 * g * t / n
        fig.add_trace(go.Scatter3d(x=[cx - g, cx + g], y=[cy + v, cy + v], z=[0, 0], mode="lines",
                                   line=dict(color=GRID, width=1), hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Scatter3d(x=[cx + v, cx + v], y=[cy - g, cy + g], z=[0, 0], mode="lines",
                                   line=dict(color=GRID, width=1), hoverinfo="skip", showlegend=False))
    axis = dict(visible=False, showbackground=False)
    eye = dict(x=1.25, y=-1.25, z=0.85)
    fig.update_layout(
        height=height, margin=dict(l=0, r=0, t=10, b=0), showlegend=not clay,
        legend=dict(orientation="v", x=0.0, y=0.98, font=dict(size=11)),
        scene=dict(xaxis=axis, yaxis=axis, zaxis=axis, aspectmode="data", bgcolor="rgba(0,0,0,0)",
                   camera=dict(eye=eye, up=dict(x=0, y=0, z=1))),
        uirevision="mesh")
    if spin:
        frames = []
        r = math.hypot(eye["x"], eye["y"])
        a0 = math.atan2(eye["y"], eye["x"])
        for i in range(73):
            a = a0 + 2 * math.pi * i / 72
            frames.append(go.Frame(layout=dict(scene_camera=dict(eye=dict(x=r * math.cos(a), y=r * math.sin(a), z=eye["z"])))))
        fig.frames = frames
        fig.update_layout(updatemenus=[dict(
            type="buttons", showactive=False, x=0.99, y=0.02, xanchor="right", yanchor="bottom",
            bgcolor="rgba(17,19,31,.85)", bordercolor="#3a3d58", font=dict(color=INK),
            buttons=[dict(label="⟳ Döndür", method="animate",
                          args=[None, dict(frame=dict(duration=45, redraw=True), transition=dict(duration=0),
                                           fromcurrent=True, mode="immediate")]),
                     dict(label="❚❚", method="animate",
                          args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])])])
    return fig


def _box(lo, hi):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    xs = [x0, x1, x1, x0, x0, x1, x1, x0]
    ys = [y0, y0, y1, y1, y0, y0, y1, y1]
    zs = [z0, z0, z0, z0, z1, z1, z1, z1]
    i = [0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3]
    j = [1, 2, 5, 6, 1, 5, 2, 6, 3, 7, 0, 4]
    k = [2, 3, 6, 7, 5, 4, 6, 5, 7, 6, 4, 7]
    edges = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
    ex, ey, ez = [], [], []
    for a, b in edges:
        ex += [xs[a], xs[b], None]; ey += [ys[a], ys[b], None]; ez += [zs[a], zs[b], None]
    return xs, ys, zs, i, j, k, ex, ey, ez


def plan_vs_actual(plan: dict, objects: list[dict], height: int = 560) -> go.Figure:
    """Planned part boxes (violet, translucent) vs. the real bounding boxes Blender reported (cyan outline)."""
    fig = go.Figure()
    for p in plan.get("parts", []):
        dims, loc = p.get("dimensions"), p.get("location")
        if not dims or not loc:
            continue
        lo = [loc[a] - dims[a] / 2 for a in range(3)]
        hi = [loc[a] + dims[a] / 2 for a in range(3)]
        xs, ys, zs, i, j, k, ex, ey, ez = _box(lo, hi)
        fig.add_trace(go.Mesh3d(x=xs, y=ys, z=zs, i=i, j=j, k=k, color=ACCENT, opacity=0.18, name=p["name"],
                                legendgroup="plan", showlegend=False, hovertemplate=f"<b>plan · {p['name']}</b><br>"
                                f"boyut {dims}<br>konum {loc}<extra></extra>"))
        fig.add_trace(go.Scatter3d(x=ex, y=ey, z=ez, mode="lines", line=dict(color=ACCENT, width=3), hoverinfo="skip",
                                   name="Plan", legendgroup="plan", showlegend=p is plan["parts"][0]))
    first = True
    for o in objects:
        if "bbox_min" not in o or o.get("type") != "MESH":
            continue
        xs, ys, zs, i, j, k, ex, ey, ez = _box(o["bbox_min"], o["bbox_max"])
        fig.add_trace(go.Scatter3d(x=ex, y=ey, z=ez, mode="lines", line=dict(color=ACCENT_2, width=2, dash="dash"),
                                   name="Blender'daki gerçek kutu", legendgroup="real", showlegend=first,
                                   hovertemplate=f"<b>gerçek · {o['name']}</b><br>boyut {o['dimensions']}<extra></extra>"))
        first = False
    axis = dict(showbackground=False, gridcolor=GRID, zerolinecolor=GRID, color=MUTED, title="")
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=30, b=0),
                      scene=dict(xaxis=axis, yaxis=axis, zaxis=axis, aspectmode="data",
                                 camera=dict(eye=dict(x=1.5, y=-1.5, z=1.0))),
                      legend=dict(orientation="h", y=1.04, x=0))
    return fig


def gauge(score: int | None, approved: bool | None, height: int = 250) -> go.Figure:
    val = score if score is not None else 0
    col = GOOD if approved else (WARN if score is not None and score >= 5 else CRITICAL)
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=val, number=dict(suffix="/10", font=dict(size=44, color=INK, family="Space Grotesk")),
        gauge=dict(axis=dict(range=[0, 10], tickcolor=MUTED, tickfont=dict(color=MUTED), dtick=2),
                   bar=dict(color=col, thickness=0.28), bgcolor="rgba(255,255,255,.03)", borderwidth=0,
                   steps=[dict(range=[0, 5], color="rgba(208,59,59,.10)"), dict(range=[5, 7], color="rgba(250,178,25,.08)"),
                          dict(range=[7, 10], color="rgba(12,163,12,.10)")],
                   threshold=dict(line=dict(color=INK_2, width=2), thickness=0.8, value=7))))
    fig.update_layout(height=height, margin=dict(l=20, r=20, t=20, b=0))
    return fig


def node_timeline(events: list[dict], height: int = 300) -> go.Figure:
    """Gantt chart of pipeline nodes (one bar per node visit)."""
    t, rows = 0.0, []
    for e in events:
        rows.append((e["node"], t, e["seconds"], e.get("groq", {}).get("total_tokens", 0)))
        t += e["seconds"]
    fig = go.Figure()
    seen = set()
    order = [n for n in NODE_LABELS if any(r[0] == n for r in rows)]
    for node, start, dur, tok in rows:
        fig.add_trace(go.Bar(
            y=[NODE_LABELS.get(node, node)], x=[max(dur, 0.08)], base=[start], orientation="h",
            marker=dict(color=NODE_COLORS.get(node, MUTED), line=dict(color="#07080f", width=2), cornerradius=4),
            name=NODE_LABELS.get(node, node), showlegend=False,
            hovertemplate=f"<b>{NODE_LABELS.get(node, node)}</b><br>başlangıç {start:.1f}s<br>süre {dur:.2f}s"
                          + (f"<br>{tok} token" if tok else "") + "<extra></extra>"))
        seen.add(node)
    fig.update_layout(height=height, barmode="overlay", xaxis_title="saniye",
                      yaxis=dict(categoryorder="array", categoryarray=[NODE_LABELS[n] for n in order][::-1]),
                      margin=dict(l=10, r=10, t=20, b=10))
    return fig
