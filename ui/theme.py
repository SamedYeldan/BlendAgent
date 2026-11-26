"""Look and feel: colour tokens, global CSS (aurora background, glass cards, animations) and the Plotly template."""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------- tokens ----------
BG = "#07080f"
SURFACE = "#11131f"
INK = "#e8e9f3"
INK_2 = "#b4b6c8"
MUTED = "#7d8099"
GRID = "#22253a"
AXIS = "#33364d"
ACCENT = "#a78bfa"      # brand violet (UI chrome, not a data series)
ACCENT_2 = "#22d3ee"    # brand cyan

# Status colours (always paired with an icon + label)
GOOD, WARN, SERIOUS, CRITICAL = "#0ca30c", "#fab219", "#ec835a", "#d03b3b"

# Categorical data colours, dark-mode steps, fixed order (validated palette)
SERIES = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"]
# Every method keeps its colour on every chart (colour follows the entity)
METHOD_COLORS = {"baseline": SERIES[0], "coder": SERIES[1], "full_norag": SERIES[2], "full": SERIES[3],
                 "edit": SERIES[4], "agent": SERIES[6]}
METHOD_LABELS = {"baseline": "Baseline (tek atış)", "coder": "Coder (kendini düzelten)",
                 "full_norag": "Tam sistem (RAG yok)", "full": "Tam sistem", "edit": "Düzenleme",
                 "agent": "Erken ajan (v0)"}
METHOD_SHORT = {"baseline": "Baseline", "coder": "Coder", "full_norag": "Full −RAG", "full": "Full", "edit": "Edit",
                "agent": "Ajan v0"}
METHOD_ORDER = ["baseline", "coder", "full_norag", "full", "edit", "agent"]


def method_label(m: str | None) -> str:
    return METHOD_LABELS.get(m or "", m or "?")


# ---------- plotly ----------
def _register_template() -> None:
    t = go.layout.Template()
    t.layout = go.Layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, Segoe UI, sans-serif", color=INK_2, size=13),
        title=dict(font=dict(family="Space Grotesk, Inter, sans-serif", size=16, color=INK), x=0, xanchor="left"),
        colorway=SERIES,
        xaxis=dict(gridcolor=GRID, linecolor=AXIS, zerolinecolor=AXIS, tickcolor=AXIS, title_font=dict(color=MUTED)),
        yaxis=dict(gridcolor=GRID, linecolor=AXIS, zerolinecolor=AXIS, tickcolor=AXIS, title_font=dict(color=MUTED)),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=INK_2, size=11), orientation="h", y=-0.2, yanchor="top", x=0),
        hoverlabel=dict(bgcolor="#1a1c2c", bordercolor="#3a3d58", font=dict(color=INK, family="Inter")),
        margin=dict(l=10, r=10, t=50, b=10),
        bargap=0.25, bargroupgap=0.08,
    )
    pio.templates["blendagent"] = t
    pio.templates.default = "plotly_dark+blendagent"


_register_template()


# ---------- CSS ----------
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;600&family=Space+Grotesk:wght@400;500;600;700&display=swap');

:root{
  --bg:#07080f; --surface:#11131f; --glass:rgba(255,255,255,.035); --glass-2:rgba(255,255,255,.06);
  --line:rgba(255,255,255,.08); --line-2:rgba(255,255,255,.14);
  --ink:#e8e9f3; --ink-2:#b4b6c8; --muted:#7d8099;
  --violet:#a78bfa; --cyan:#22d3ee; --pink:#f472b6; --amber:#fbbf24;
  --good:#0ca30c; --good-ink:#34d399; --warn:#fab219; --bad:#d03b3b; --bad-ink:#f87171;
}
html, body, [class*="css"], .stApp { font-family: Inter, system-ui, "Segoe UI", sans-serif; }
.stApp { background: var(--bg); }

/* ---- aurora background ---- */
.stApp::before{
  content:""; position:fixed; inset:-20vmax; z-index:0; pointer-events:none;
  background:
    radial-gradient(40vmax 30vmax at 15% 10%, rgba(167,139,250,.16), transparent 60%),
    radial-gradient(35vmax 28vmax at 85% 20%, rgba(34,211,238,.11), transparent 60%),
    radial-gradient(45vmax 35vmax at 60% 95%, rgba(244,114,182,.08), transparent 60%);
  filter: blur(10px); animation: aurora 26s ease-in-out infinite alternate;
}
.stApp::after{ /* faint dot grid */
  content:""; position:fixed; inset:0; z-index:0; pointer-events:none; opacity:.35;
  background-image: radial-gradient(rgba(255,255,255,.07) 1px, transparent 1px); background-size: 28px 28px;
  mask-image: radial-gradient(ellipse at 50% 30%, black 20%, transparent 75%);
}
@keyframes aurora{ 0%{transform:translate3d(0,0,0) rotate(0deg)} 50%{transform:translate3d(3vmax,-2vmax,0) rotate(8deg)} 100%{transform:translate3d(-2vmax,2vmax,0) rotate(-6deg)} }

[data-testid="stHeader"]{ background: rgba(7,8,15,.55); backdrop-filter: blur(14px); border-bottom:1px solid var(--line); }
[data-testid="stMainBlockContainer"]{ position:relative; z-index:1; padding-top:4.2rem; max-width:1480px; animation: pageIn .55s cubic-bezier(.2,.7,.2,1); }
@keyframes pageIn{ from{opacity:0; transform:translateY(14px)} to{opacity:1; transform:none} }

/* ---- sidebar ---- */
[data-testid="stSidebar"]{ background: linear-gradient(180deg, rgba(17,19,31,.92), rgba(9,10,18,.96)); border-right:1px solid var(--line); }
[data-testid="stSidebar"] [data-testid="stSidebarContent"]{ padding-top: .6rem; }

/* ---- typography ---- */
h1,h2,h3,h4{ font-family:"Space Grotesk", Inter, sans-serif !important; letter-spacing:-.01em; }
code, pre, .stCode{ font-family:"JetBrains Mono", ui-monospace, monospace !important; }

/* ---- buttons ---- */
.stButton>button, .stDownloadButton>button, [data-testid="stFormSubmitButton"]>button{
  border-radius:12px; border:1px solid var(--line-2); background:var(--glass-2); color:var(--ink);
  transition: transform .15s ease, box-shadow .25s ease, border-color .25s ease, background .25s ease;
}
.stButton>button:hover, .stDownloadButton>button:hover{ transform:translateY(-1px); border-color:rgba(167,139,250,.55); box-shadow:0 6px 24px -8px rgba(167,139,250,.55); }
.stButton>button[kind="primary"], [data-testid="stFormSubmitButton"]>button[kind="primaryFormSubmit"]{
  background: linear-gradient(120deg,#7c3aed,#a78bfa 45%,#22d3ee); background-size:200% 100%; border:0; color:#fff; font-weight:600;
  box-shadow:0 8px 30px -10px rgba(124,58,237,.8); animation: shimmerBtn 6s linear infinite;
}
@keyframes shimmerBtn{ 0%{background-position:0% 0} 50%{background-position:100% 0} 100%{background-position:0% 0} }

/* ---- tabs ---- */
[data-testid="stTabs"] [role="tablist"]{ gap:.35rem; border-bottom:1px solid var(--line); }
[data-testid="stTabs"] button[role="tab"]{ border-radius:10px 10px 0 0; padding:.45rem .9rem; transition: background .2s; }
[data-testid="stTabs"] button[role="tab"]:hover{ background:var(--glass-2); }
[data-testid="stTabs"] [data-baseweb="tab-highlight"]{ background: linear-gradient(90deg,var(--violet),var(--cyan)); height:3px; border-radius:3px; }
[data-testid="stTabs"] [data-baseweb="tab-panel"]{ animation: pageIn .4s ease; }

/* ---- containers ---- */
[data-testid="stVerticalBlockBorderWrapper"]{ border-radius:18px; }
[data-testid="stExpander"]{ border-radius:14px; border:1px solid var(--line); background:var(--glass); }
[data-testid="stMetric"]{ background:var(--glass); border:1px solid var(--line); border-radius:16px; padding:.8rem 1rem; }
[data-testid="stChatMessage"]{ background:var(--glass); border:1px solid var(--line); border-radius:18px; animation: pageIn .45s ease; }
[data-testid="stPlotlyChart"]{ background:var(--glass); border:1px solid var(--line); border-radius:18px; padding:.4rem .6rem; }
[data-testid="stDataFrame"]{ border-radius:14px; overflow:hidden; }
[data-testid="stImage"] img{ border-radius:14px; }

/* ================= custom components ================= */
.ba-hero{ position:relative; padding:1.6rem 1.8rem 1.4rem; border-radius:26px; overflow:hidden; border:1px solid var(--line);
  background: linear-gradient(135deg, rgba(124,58,237,.18), rgba(34,211,238,.06) 55%, rgba(244,114,182,.08)); margin-bottom:1.1rem; }
.ba-hero h1{ font-size:2.6rem; margin:0; line-height:1.05; font-weight:700;
  background: linear-gradient(90deg,#fff 0%,#c4b5fd 30%,#67e8f9 60%,#fff 90%); background-size:200% auto;
  -webkit-background-clip:text; background-clip:text; color:transparent; animation: textShine 7s linear infinite; }
.ba-hero p{ color:var(--ink-2); margin:.45rem 0 0; font-size:1.02rem; max-width:720px; position:relative; }
.ba-hero h1, .ba-hero .kicker{ position:relative; z-index:1; padding-right:150px; }
.ba-hero .kicker{ font: 600 .72rem/1 "JetBrains Mono", monospace; letter-spacing:.18em; text-transform:uppercase; color:var(--cyan); margin-bottom:.6rem; display:flex; gap:.6rem; align-items:center; }
.ba-hero .kicker i{ width:8px; height:8px; border-radius:50%; background:var(--cyan); box-shadow:0 0 12px var(--cyan); animation: blink 1.6s infinite; }
@keyframes textShine{ to{ background-position:200% center; } }
@keyframes blink{ 50%{ opacity:.25 } }
.ba-hero .orb{ position:absolute; border-radius:50%; filter:blur(2px); opacity:.85; pointer-events:none; }
.ba-hero .o1{ width:180px; height:180px; right:6%; top:-60px; background: radial-gradient(circle at 30% 30%, #c4b5fd, #7c3aed 60%, transparent 70%); animation: float 9s ease-in-out infinite; }
.ba-hero .o2{ width:90px; height:90px; right:22%; bottom:-30px; background: radial-gradient(circle at 30% 30%, #a5f3fc, #0891b2 60%, transparent 70%); animation: float 7s ease-in-out infinite reverse; }
.ba-hero .cube{ position:absolute; right:13%; top:28%; width:54px; height:54px; transform-style:preserve-3d; animation: spin3d 14s linear infinite; }
.ba-hero .cube span{ position:absolute; inset:0; border:1.5px solid rgba(196,181,253,.7); background:rgba(167,139,250,.06); }
.ba-hero .cube span:nth-child(1){ transform: translateZ(27px) } .ba-hero .cube span:nth-child(2){ transform: rotateY(180deg) translateZ(27px) }
.ba-hero .cube span:nth-child(3){ transform: rotateY(90deg) translateZ(27px) } .ba-hero .cube span:nth-child(4){ transform: rotateY(-90deg) translateZ(27px) }
.ba-hero .cube span:nth-child(5){ transform: rotateX(90deg) translateZ(27px) } .ba-hero .cube span:nth-child(6){ transform: rotateX(-90deg) translateZ(27px) }
@keyframes float{ 50%{ transform: translateY(16px) } }
@keyframes spin3d{ from{ transform: rotateX(-24deg) rotateY(0deg) } to{ transform: rotateX(-24deg) rotateY(360deg) } }

.ba-section{ display:flex; align-items:center; gap:.7rem; margin:1.3rem 0 .6rem; }
.ba-section h3{ margin:0; font-size:1.2rem; }
.ba-section .bar{ flex:1; height:1px; background: linear-gradient(90deg, var(--line-2), transparent); }
.ba-section .tag{ font:600 .7rem "JetBrains Mono"; color:var(--muted); letter-spacing:.12em; text-transform:uppercase; }

/* KPI tiles with counting numbers */
@property --n { syntax:'<integer>'; initial-value:0; inherits:false; }
.ba-kpis{ display:grid; grid-template-columns: repeat(auto-fit, minmax(170px,1fr)); gap:.8rem; margin:.4rem 0 1rem; }
.ba-kpi{ position:relative; padding:1rem 1.1rem .9rem; border-radius:18px; border:1px solid var(--line); background:var(--glass); overflow:hidden;
  animation: pageIn .6s both; }
.ba-kpi::after{ content:""; position:absolute; inset:auto -30% -60% auto; width:140px; height:140px; border-radius:50%;
  background: radial-gradient(circle, var(--glow, rgba(167,139,250,.25)), transparent 70%); }
.ba-kpi .lbl{ font-size:.78rem; color:var(--muted); text-transform:uppercase; letter-spacing:.08em; font-weight:600; }
.ba-kpi .val{ font: 700 2rem/1.15 "Space Grotesk", Inter, sans-serif; color:var(--ink); margin-top:.3rem; }
.ba-kpi .val .count{ animation: countUp 1.6s cubic-bezier(.2,.8,.2,1) forwards; counter-reset: n var(--n); }
.ba-kpi .val .count::after{ content: counter(n); }
.ba-kpi .sub{ font-size:.8rem; color:var(--ink-2); margin-top:.2rem; }
@keyframes countUp{ from{ --n: 0 } }

/* chips */
.ba-chip{ display:inline-flex; align-items:center; gap:.35rem; padding:.18rem .6rem; border-radius:999px; font-size:.76rem; font-weight:500;
  border:1px solid var(--line-2); background:var(--glass-2); color:var(--ink-2); margin:.12rem .2rem .12rem 0; white-space:nowrap; }
.ba-chip.good{ color:var(--good-ink); border-color:rgba(12,163,12,.45); background:rgba(12,163,12,.10); }
.ba-chip.bad{ color:var(--bad-ink); border-color:rgba(208,59,59,.5); background:rgba(208,59,59,.10); }
.ba-chip.warn{ color:#fcd34d; border-color:rgba(250,178,25,.45); background:rgba(250,178,25,.08); }
.ba-chip.violet{ color:#c4b5fd; border-color:rgba(167,139,250,.45); background:rgba(167,139,250,.10); }
.ba-chip.cyan{ color:#67e8f9; border-color:rgba(34,211,238,.4); background:rgba(34,211,238,.08); }
.ba-chip .dot{ width:7px; height:7px; border-radius:50%; background: currentColor; }
.ba-chip.mono{ font-family:"JetBrains Mono"; font-size:.72rem; }

/* glass card */
.ba-card{ border:1px solid var(--line); background:var(--glass); border-radius:18px; padding:1rem 1.1rem; animation: pageIn .5s both; }
.ba-card h4{ margin:.1rem 0 .5rem; font-size:1rem; }
.ba-muted{ color:var(--muted); font-size:.85rem; }

/* ---- pipeline graph ---- */
.ba-pipe{ width:100%; border-radius:22px; border:1px solid var(--line); background:
  radial-gradient(120% 90% at 50% 0%, rgba(167,139,250,.07), transparent 60%), rgba(255,255,255,.02); padding:.3rem .2rem; }
.ba-pipe svg{ width:100%; height:auto; display:block; }
.ba-pipe .edge{ fill:none; stroke:#2b2e45; stroke-width:2; }
.ba-pipe .edge.lit{ stroke:url(#gEdge); stroke-width:2.5; opacity:.9; }
.ba-pipe .edge.hot{ stroke:#67e8f9; stroke-width:3; stroke-dasharray:7 9; animation: dash .8s linear infinite; filter:url(#glow); }
.ba-pipe .edge.loop{ stroke-dasharray:4 6; }
@keyframes dash{ to{ stroke-dashoffset:-32; } }
.ba-pipe .node rect.box{ fill:#11131f; stroke:#2b2e45; stroke-width:1.5; transition: all .4s; }
.ba-pipe .node.active rect.box{ stroke:#67e8f9; fill:#0f1d2b; }
.ba-pipe .node.done rect.box{ stroke:rgba(52,211,153,.75); fill:#0e1a17; }
.ba-pipe .node.fail rect.box{ stroke:rgba(248,113,113,.85); fill:#1d1013; }
.ba-pipe .node.warn rect.box{ stroke:rgba(250,178,25,.85); fill:#1d1910; }
.ba-pipe .node.idle{ opacity:.55; }
.ba-pipe .node .ring{ fill:none; stroke:#67e8f9; stroke-width:2; opacity:0; }
.ba-pipe .node.active .ring{ animation: ring 1.4s ease-out infinite; transform-box: fill-box; transform-origin: center; }
@keyframes ring{ 0%{ opacity:.9; transform:scale(1) } 100%{ opacity:0; transform:scale(1.18,1.45) } }
.ba-pipe .node .spin{ fill:none; stroke:#67e8f9; stroke-width:2.5; stroke-linecap:round; stroke-dasharray:18 40; opacity:0; transform-box: fill-box; transform-origin:center; }
.ba-pipe .node.active .spin{ opacity:1; animation: spin 1s linear infinite; }
@keyframes spin{ to{ transform: rotate(360deg) } }
.ba-pipe .node.pop{ animation: pop .5s cubic-bezier(.2,1.6,.4,1); transform-box: fill-box; transform-origin:center; }
@keyframes pop{ 0%{ transform:scale(.92) } 100%{ transform:scale(1) } }
.ba-pipe text{ font-family: Inter, sans-serif; fill:#e8e9f3; }
.ba-pipe .t-title{ font: 600 14px "Space Grotesk", Inter, sans-serif; }
.ba-pipe .t-sub{ font: 400 10.5px "JetBrains Mono", monospace; fill:#8b8ea8; }
.ba-pipe .t-detail{ font: 500 11px Inter, sans-serif; fill:#b4b6c8; }
.ba-pipe .t-edge{ font: 500 10px "JetBrains Mono", monospace; fill:#6b6e88; }
.ba-pipe .badge{ font: 700 10px Inter, sans-serif; }
.ba-pipe .icon{ font-size:17px; }

/* ---- event feed ---- */
.ba-feed{ display:flex; flex-direction:column; gap:.45rem; max-height:430px; overflow:auto; padding-right:.3rem; }
.ba-ev{ display:grid; grid-template-columns: 26px 1fr auto; gap:.6rem; align-items:start; padding:.55rem .7rem; border-radius:12px;
  background:var(--glass); border:1px solid var(--line); }
.ba-ev.new{ animation: evIn .55s cubic-bezier(.2,.9,.2,1); border-color: rgba(103,232,249,.45); }
@keyframes evIn{ from{ opacity:0; transform: translateX(-14px) scale(.98); } to{ opacity:1; transform:none; } }
.ba-ev .ic{ width:26px; height:26px; border-radius:8px; display:grid; place-items:center; font-size:.85rem; background:var(--glass-2); }
.ba-ev .ttl{ font-weight:600; font-size:.88rem; color:var(--ink); }
.ba-ev .det{ font-size:.8rem; color:var(--ink-2); margin-top:.1rem; }
.ba-ev .tm{ font: 500 .72rem "JetBrains Mono"; color:var(--muted); white-space:nowrap; }
.ba-ev.good .ic{ background: rgba(12,163,12,.18); } .ba-ev.bad .ic{ background: rgba(208,59,59,.2); } .ba-ev.warn .ic{ background: rgba(250,178,25,.16); }

/* ---- live stat strip ---- */
.ba-live{ display:grid; grid-template-columns: repeat(4,1fr); gap:.6rem; }
.ba-live .c{ border:1px solid var(--line); background:var(--glass); border-radius:14px; padding:.6rem .8rem; }
.ba-live .c .l{ font-size:.7rem; color:var(--muted); text-transform:uppercase; letter-spacing:.08em; font-weight:600; }
.ba-live .c .v{ font: 700 1.35rem "Space Grotesk"; color:var(--ink); }
.ba-progress{ height:6px; border-radius:6px; background:var(--glass-2); overflow:hidden; margin:.6rem 0 .2rem; }
.ba-progress > div{ height:100%; background: linear-gradient(90deg,#7c3aed,#22d3ee); background-size:200% 100%; animation: shimmerBtn 2s linear infinite; transition: width .5s ease; border-radius:6px; }

/* ---- film strip (attempts) ---- */
.ba-film{ display:flex; gap:.7rem; overflow-x:auto; padding:.3rem .1rem .6rem; }
.ba-shot{ flex:0 0 auto; width:150px; border-radius:14px; overflow:hidden; border:1px solid var(--line); background:#0c0d16; position:relative; animation: pageIn .5s both; }
.ba-shot img{ width:150px; height:150px; object-fit:cover; display:block; transition: transform .35s; }
.ba-shot:hover img{ transform: scale(1.07); }
.ba-shot .cap{ padding:.4rem .55rem; font-size:.74rem; color:var(--ink-2); display:flex; justify-content:space-between; gap:.3rem; }
.ba-shot .st{ position:absolute; top:8px; left:8px; }

/* ---- render grid ---- */
.ba-views{ display:grid; grid-template-columns: 2fr 1fr 1fr; gap:.8rem; }
.ba-views > div{ position:relative; border-radius:18px; overflow:hidden; border:1px solid var(--line); background:#3d3d3d; aspect-ratio:1/1; }
.ba-views > .main{ grid-row: span 2; }
.ba-views img{ width:100%; height:100%; object-fit:cover; display:block; transition: transform .5s cubic-bezier(.2,.8,.2,1); }
.ba-views > div:hover img{ transform: scale(1.05); }
.ba-views .lab{ position:absolute; z-index:2; left:10px; top:10px; font:600 .68rem "JetBrains Mono"; letter-spacing:.12em; text-transform:uppercase;
  padding:.2rem .5rem; border-radius:8px; background:rgba(7,8,15,.65); color:var(--ink-2); backdrop-filter: blur(6px); }
.ba-views .info{ background: linear-gradient(160deg, rgba(167,139,250,.14), rgba(34,211,238,.06)); padding:1rem; display:flex; flex-direction:column; justify-content:center; gap:.5rem; }
.ba-views .info .k{ font-size:.7rem; color:var(--muted); text-transform:uppercase; letter-spacing:.1em; font-weight:600; }
.ba-views .info .v{ font: 700 1.15rem "Space Grotesk"; color:var(--ink); }

/* ---- gallery ---- */
.ba-gallery{ display:grid; grid-template-columns: repeat(auto-fill, minmax(190px,1fr)); gap:.9rem; }
.ba-tile{ position:relative; border-radius:18px; overflow:hidden; border:1px solid var(--line); background:#3d3d3d;
  transition: transform .35s cubic-bezier(.2,.8,.2,1), box-shadow .35s, border-color .35s; animation: pageIn .6s both; }
.ba-tile:hover{ transform: translateY(-5px) scale(1.02); box-shadow: 0 18px 40px -18px rgba(167,139,250,.6); border-color: rgba(167,139,250,.5); }
.ba-tile img{ width:100%; aspect-ratio:1/1; object-fit:cover; display:block; transition: transform .6s; }
.ba-tile:hover img{ transform: scale(1.08) rotate(-1deg); }
.ba-tile .meta{ position:absolute; inset:auto 0 0 0; padding:.6rem .7rem .55rem; background: linear-gradient(0deg, rgba(7,8,15,.94), rgba(7,8,15,.55) 70%, transparent); }
.ba-tile .meta b{ display:block; font: 600 .86rem "Space Grotesk"; color:#fff; }
.ba-tile .meta span{ font-size:.7rem; color:var(--ink-2); }
.ba-tile .cat{ position:absolute; top:8px; left:8px; }
.ba-tile .score{ position:absolute; top:8px; right:8px; }

/* similarity bars */
.ba-hit{ display:grid; grid-template-columns: 64px 1fr; gap:.8rem; align-items:center; padding:.55rem; border-radius:14px; border:1px solid var(--line); background:var(--glass); margin-bottom:.5rem; animation: evIn .5s both; }
.ba-hit img{ width:64px; height:64px; border-radius:10px; object-fit:cover; }
.ba-hit .nm{ font-weight:600; font-size:.9rem; }
.ba-hit .bar{ height:7px; border-radius:7px; background:var(--glass-2); margin-top:.35rem; overflow:hidden; }
.ba-hit .bar div{ height:100%; border-radius:7px; background: linear-gradient(90deg,#7c3aed,#22d3ee); animation: grow 1.1s cubic-bezier(.2,.8,.2,1) both; transform-origin:left; }
@keyframes grow{ from{ transform: scaleX(0) } }

/* version timeline */
.ba-versions{ display:flex; align-items:center; gap:0; overflow-x:auto; padding:.6rem .2rem 1rem; }
.ba-ver{ display:flex; flex-direction:column; align-items:center; gap:.35rem; min-width:118px; animation: pageIn .5s both; }
.ba-ver img{ width:84px; height:84px; border-radius:16px; object-fit:cover; border:2px solid var(--line-2); background:#3d3d3d; transition: transform .3s; }
.ba-ver.cur img{ border-color: var(--violet); box-shadow: 0 0 0 4px rgba(167,139,250,.18), 0 10px 30px -10px rgba(167,139,250,.8); }
.ba-ver:hover img{ transform: translateY(-3px); }
.ba-ver .v{ font: 700 .8rem "JetBrains Mono"; color:var(--ink); }
.ba-ver .r{ font-size:.72rem; color:var(--ink-2); max-width:118px; text-align:center; line-height:1.2; }
.ba-link{ flex:0 0 46px; height:2px; background: linear-gradient(90deg, var(--violet), var(--cyan)); margin-bottom:46px; position:relative; }
.ba-link::after{ content:""; position:absolute; right:-2px; top:-4px; border:5px solid transparent; border-left-color: var(--cyan); }

/* empty state */
.ba-empty{ text-align:center; padding:2.4rem 1rem; border:1px dashed var(--line-2); border-radius:20px; color:var(--ink-2); }
.ba-empty .big{ font-size:2.4rem; animation: float 4s ease-in-out infinite; display:inline-block; }

/* sidebar brand */
.ba-brand{ display:flex; align-items:center; gap:.7rem; padding:.2rem .2rem .9rem; border-bottom:1px solid var(--line); margin-bottom:.8rem; }
.ba-brand .logo{ width:38px; height:38px; border-radius:12px; display:grid; place-items:center; font-size:1.2rem;
  background: conic-gradient(from 200deg, #7c3aed, #22d3ee, #f472b6, #7c3aed); animation: spinHue 8s linear infinite; box-shadow:0 6px 20px -6px rgba(124,58,237,.8); }
@keyframes spinHue{ to{ filter: hue-rotate(360deg) } }
.ba-brand b{ font: 700 1.1rem "Space Grotesk"; display:block; }
.ba-brand span{ font-size:.72rem; color:var(--muted); }
.ba-mode{ border-radius:14px; padding:.7rem .8rem; border:1px solid var(--line); background:var(--glass); font-size:.8rem; color:var(--ink-2); margin-top:.4rem; }
.ba-mode.demo{ border-color: rgba(34,211,238,.35); } .ba-mode.live{ border-color: rgba(250,178,25,.45); background: rgba(250,178,25,.06); }
</style>
"""


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def section(title: str, tag: str = "") -> None:
    st.markdown(f'<div class="ba-section"><h3>{title}</h3><div class="bar"></div>'
                f'<span class="tag">{tag}</span></div>', unsafe_allow_html=True)


def chip(text: str, kind: str = "", dot: bool = False) -> str:
    return f'<span class="ba-chip {kind}">{"<span class=dot></span>" if dot else ""}{text}</span>'


def kpis(items: list[dict]) -> None:
    """items: {label, value (int -> animated counter, else text), sub, glow}"""
    cells = []
    for i, it in enumerate(items):
        v = it["value"]
        val = (f'<span class="count" style="--n:{int(v)}"></span>{it.get("suffix", "")}'
               if isinstance(v, int) else f'{v}{it.get("suffix", "")}')
        glow = it.get("glow", "rgba(167,139,250,.25)")
        cells.append(f'<div class="ba-kpi" style="--glow:{glow}; animation-delay:{i * 70}ms">'
                     f'<div class="lbl">{it["label"]}</div><div class="val">{val}</div>'
                     f'<div class="sub">{it.get("sub", "")}</div></div>')
    st.markdown('<div class="ba-kpis">' + "".join(cells) + "</div>", unsafe_allow_html=True)


def hero(kicker: str, title: str, text: str) -> None:
    st.markdown(f"""<div class="ba-hero"><div class="orb o1"></div><div class="orb o2"></div>
<div class="cube"><span></span><span></span><span></span><span></span><span></span><span></span></div>
<div class="kicker"><i></i>{kicker}</div><h1>{title}</h1><p>{text}</p></div>""", unsafe_allow_html=True)


def empty(icon: str, text: str) -> None:
    st.markdown(f'<div class="ba-empty"><div class="big">{icon}</div><div>{text}</div></div>', unsafe_allow_html=True)
