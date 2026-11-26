"""Edit: chat with the Planner to change an existing object; versions, before/after slider, plan diff."""

from __future__ import annotations

import difflib
import html

import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from ui import data
from ui.pipeline_view import _op_text
from ui.run_detail import render as render_detail
from ui.runner import Panel, follow_job, replay, start_job
from ui.theme import SERIES, chip, empty, hero, method_label, section

EDITABLE = ("full", "full_norag", "edit")


def slider_html(before: str, after: str, lb: str, la: str, size: int = 560) -> str:
    return f"""
<style>
 body{{margin:0;background:transparent;font-family:Inter,system-ui,sans-serif}}
 .w{{position:relative;width:min(100%,{size}px);aspect-ratio:1/1;margin:0 auto;border-radius:20px;overflow:hidden;
     border:1px solid rgba(255,255,255,.1);background:#3d3d3d;box-shadow:0 20px 60px -30px rgba(124,58,237,.7)}}
 .w img{{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;user-select:none;-webkit-user-drag:none}}
 .a{{clip-path:inset(0 0 0 50%)}}
 .h{{position:absolute;top:0;bottom:0;left:50%;width:3px;margin-left:-1.5px;background:linear-gradient(#a78bfa,#22d3ee);
     box-shadow:0 0 18px #22d3ee;pointer-events:none}}
 .k{{position:absolute;top:50%;left:50%;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;
     background:rgba(7,8,15,.75);border:2px solid #a5f3fc;display:grid;place-items:center;color:#e0f2fe;font-size:18px;
     pointer-events:none;backdrop-filter:blur(6px);animation:pulse 2s infinite}}
 @keyframes pulse{{0%{{box-shadow:0 0 0 0 rgba(34,211,238,.6)}}70%{{box-shadow:0 0 0 16px rgba(34,211,238,0)}}100%{{box-shadow:0 0 0 0 rgba(34,211,238,0)}}}}
 .lab{{position:absolute;top:12px;padding:4px 10px;border-radius:9px;font:600 11px 'JetBrains Mono',monospace;letter-spacing:.12em;
     background:rgba(7,8,15,.7);color:#e8e9f3;backdrop-filter:blur(6px)}}
 .l{{left:12px}} .r{{right:12px;color:#a5f3fc}}
 input{{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:ew-resize;margin:0}}
</style>
<div class="w" id="w"><img src="{before}"/><img class="a" id="a" src="{after}"/><div class="h" id="h"></div>
<div class="k" id="k">⇆</div><span class="lab l">ÖNCE · {html.escape(lb)}</span><span class="lab r">SONRA · {html.escape(la)}</span>
<input type="range" min="0" max="100" value="50" id="s"/></div>
<script>
 const s=document.getElementById('s'),a=document.getElementById('a'),h=document.getElementById('h'),k=document.getElementById('k');
 function set(v){{a.style.clipPath='inset(0 0 0 '+v+'%)';h.style.left=v+'%';k.style.left=v+'%';}}
 s.addEventListener('input',e=>set(e.target.value));
 let t=0; const intro=setInterval(()=>{{t+=1; const v=50+38*Math.sin(t/14); set(v); s.value=v; if(t>88){{clearInterval(intro);set(50);s.value=50;}}}},16);
 s.addEventListener('pointerdown',()=>clearInterval(intro));
</script>"""


def versions_html(chain: list[dict], current: str, kids: list[dict]) -> str:
    out = []
    for i, r in enumerate(chain):
        if i:
            out.append('<div class="ba-link"></div>')
        req = r["edit_request"] or r["prompt"]
        score = f" · {r['score']}/10" if r["score"] is not None else ""
        out.append(f'<div class="ba-ver{" cur" if r["id"] == current else ""}" style="animation-delay:{i * 90}ms">'
                   f'<img src="{data.img_uri(r["renders"].get("beauty") or r["renders"].get("iso"), 200)}"/><div class="v">v{r["version"]}{score}</div>'
                   f'<div class="r">{html.escape(req[:34])}</div></div>')
    if kids:
        out.append('<div class="ba-link" style="opacity:.35"></div>')
        out.append('<div class="ba-ver"><div class="v" style="margin-top:20px">⑂ ' + str(len(kids)) +
                   ' dal</div><div class="r">' + html.escape(", ".join(dict.fromkeys(k["edit_request"] or "?" for k in kids))[:60])
                   + "</div></div>")
    return '<div class="ba-versions">' + "".join(out) + "</div>"


def dims_chart(before: dict, after: dict) -> go.Figure | None:
    b = {p["name"]: p for p in (before.get("plan") or {}).get("parts", [])}
    a = {p["name"]: p for p in (after.get("plan") or {}).get("parts", [])}
    labels, vb, va = [], [], []
    for name in list(dict.fromkeys(list(b) + list(a))):
        for ax, axn in enumerate("xyz"):
            db = (b.get(name) or {}).get("dimensions")
            da = (a.get(name) or {}).get("dimensions")
            if db is None and da is None:
                continue
            labels.append(f"{name} · {axn}")
            vb.append(db[ax] if db else 0)
            va.append(da[ax] if da else 0)
    if not labels:
        return None
    changed = [i for i, (x, y) in enumerate(zip(vb, va)) if abs(x - y) > 1e-6]
    keep = sorted(set(changed) | set(range(min(len(labels), 6)))) if len(labels) > 12 else range(len(labels))
    labels = [labels[i] for i in keep]
    vb = [vb[i] for i in keep]
    va = [va[i] for i in keep]
    fig = go.Figure()
    fig.add_bar(y=labels, x=vb, name="önce", orientation="h", marker=dict(color=SERIES[0], cornerradius=4),
                hovertemplate="%{y}: %{x:.3f} m<extra>önce</extra>")
    fig.add_bar(y=labels, x=va, name="sonra", orientation="h", marker=dict(color=SERIES[1], cornerradius=4),
                text=[f"{(y / x - 1) * 100:+.0f}%" if x and abs(y - x) > 1e-6 else "" for x, y in zip(vb, va)],
                textposition="outside", textfont=dict(color="#e8e9f3"),
                hovertemplate="%{y}: %{x:.3f} m<extra>sonra</extra>")
    fig.update_layout(barmode="group", height=max(260, 34 * len(labels) + 90), title="Parça boyutları (m): önce → sonra",
                      xaxis=dict(title="metre", range=[0, max(vb + va) * 1.22]), yaxis=dict(autorange="reversed"))
    return fig


@st.dialog("⚠️ Groq kullanımı onayı")
def confirm_edit(run: dict, request: str) -> None:
    st.markdown(f"**Düzenleme:** “{request}”  \n**Nesne:** {run['prompt']} (v{run['version']})\n\n"
                "Tahmini Groq çağrısı: **1** (Planner, 120B, ~1.7k token); geometri hatası çıkarsa ReAct onarımı için "
                "adım başına +1. Critic için 1 Gemini çağrısı.")
    ok = st.checkbox("Groq kotasından harcanacağını biliyorum")
    if st.button("Evet, düzenle", type="primary", disabled=not ok, use_container_width=True):
        start_job("edit", source=run["path"], request=request)
        st.rerun()


def page() -> None:
    hero("İnsan-döngüde düzenleme · Planner op’ları",
         "Sohbetle düzenle, versiyonları karşılaştır.",
         "“Vazoyu uzat”, “kulpu büyüt”… Planner sadece istenen parçaya scale / move / set işlemi uygular; "
         "plan yeniden derlenir, doğrulanır ve critic önceki render’la kıyaslar.")
    runs = data.load_runs()
    editable = [r for r in runs if r["method"] in EDITABLE and r["editable"] and r["valid"]]
    if not editable:
        empty("✏️", "Düzenlenebilir (planlı ve geçerli) bir çalışma yok.")
        return
    kids = data.children_map(runs)
    by_id = {r["id"]: r for r in runs}
    ids = [r["id"] for r in editable]
    goto = st.session_state.pop("edit_goto", None)        # set by other pages / after a new version
    if goto and goto in by_id:
        if goto not in ids:
            ids.insert(0, goto)
        st.session_state.edit_pick = goto
    cur = st.session_state.get("edit_pick")
    if cur in by_id and cur not in ids:
        ids.insert(0, cur)
    if cur not in ids:
        st.session_state.edit_pick = next((r["id"] for r in editable if r["method"] == "edit"), ids[0])

    def fmt(i: str) -> str:
        r = by_id[i]
        req = f" ✏️ “{r['edit_request']}”" if r["edit_request"] else ""
        return f"{r['prompt']} · v{r['version']}{req} · {method_label(r['method'])} · {r['time']:%d.%m %H:%M}"

    pick = st.selectbox("Düzenlenecek versiyon", ids, format_func=fmt, key="edit_pick")
    run = by_id[pick]
    chain = data.chain(pick, runs)
    my_kids = kids.get(pick, [])
    st.markdown(versions_html(chain, pick, my_kids), unsafe_allow_html=True)

    # ---- running job / replay ----
    job = st.session_state.get("job")
    target = st.session_state.get("edit_replay")
    if target and (r := by_id.get(target)):
        section(f"Düzenleme oynatılıyor · “{r['edit_request']}”", "demo replay · groq yok")
        replay(data.load_result(r["path"]), Panel(), speed=st.session_state.get("speed", 1.5))
        st.session_state.edit_replay = None
        st.session_state.edit_goto = target
        st.rerun()
    if job and job["kind"] == "edit":
        section(f"Düzenleme çalışıyor · “{job['kwargs'].get('request', '')}”", "gerçek çalıştırma")
        job = follow_job(Panel())
        if job["result"]:
            data.load_runs.clear()
            st.session_state.edit_goto = str(job["result"]["out_dir"]).replace("\\", "/").split("/")[-1]
            st.session_state.job = None
            st.rerun()
        elif job["error"]:
            st.error(f"Düzenleme hata verdi: {job['error']}")
            st.session_state.job = None

    left, right = st.columns([1, 1.35], gap="large")
    with left:
        section("Sohbet", f"{len(chain)} versiyon")
        box = st.container(height=640, border=False)
        with box:
            for i, r in enumerate(chain):
                if i == 0:
                    with st.chat_message("assistant", avatar="💎"):
                        st.markdown(f"**v1 oluşturuldu:** “{r['prompt']}”")
                        st.markdown(chip(method_label(r["method"]), "violet") +
                                    (chip(f"critic {r['score']}/10", "good" if r["approved"] else "warn") if r["score"] is not None else "")
                                    + chip(f"{r['parts']} parça", "cyan"), unsafe_allow_html=True)
                        st.image(r["renders"].get("iso"), width=180)
                    continue
                with st.chat_message("user", avatar="🧑‍🎨"):
                    st.markdown(r["edit_request"] or "?")
                res = data.load_result(r["path"])
                ed = next((h for h in res.get("history") or [] if h.get("step") == "edit"), {})
                with st.chat_message("assistant", avatar="🧠"):
                    ops = ed.get("ops") or []
                    st.markdown(f"**v{r['version']}** · " + ("Planner şu işlemleri seçti:" if ops else "Plan yeniden yazıldı."))
                    st.markdown("".join(chip(_op_text(o), "violet mono") for o in ops) +
                                "".join(chip(f"~ {k}", "warn") for k in (res.get("plan_diff") or {}).get("changed", {})) +
                                (chip(f"critic {r['score']}/10", "good" if r["approved"] else "warn") if r["score"] is not None else "") +
                                chip(f"{r['groq_calls'] or r['llm_calls']} Groq çağrısı", "cyan"),
                                unsafe_allow_html=True)
                    st.image(r["renders"].get("iso"), width=180)
            if my_kids:
                st.markdown('<div class="ba-muted" style="margin:.4rem 0">Bu versiyondan önceki düzenlemeler (demo’da oynatılabilir):</div>',
                            unsafe_allow_html=True)
                for k in my_kids[-4:]:
                    if st.button(f"▶ “{k['edit_request']}” → v{k['version']}"
                                 + (f" · {k['score']}/10" if k["score"] is not None else ""), key=f"kid_{k['id']}"):
                        st.session_state.edit_replay = k["id"]
                        st.rerun()
        prompt = st.chat_input("Bir değişiklik yaz… (ör. vazoyu uzat, kulpu büyüt, bacakları incelt)")
        if prompt:
            if st.session_state.get("demo", True):
                def sim(k: dict) -> float:
                    return difflib.SequenceMatcher(None, prompt.lower(), (k["edit_request"] or "").lower()).ratio()
                # most similar request; among equals the best-scored, newest version
                match = max(my_kids, key=lambda k: (round(sim(k), 2), k["valid"], k["score"] or 0, k["time"]), default=None)
                if match and sim(match) >= 0.55:
                    st.session_state.edit_replay = match["id"]
                    st.rerun()
                st.warning("Demo modunda yeni düzenleme üretilmez (Groq gerekir). Kenar çubuğundan **Canlı mod**’a geç "
                           "ya da yukarıdaki kayıtlı düzenlemelerden birini oynat.")
            else:
                confirm_edit(run, prompt)

    with right:
        parent = by_id.get(run["parent"]) if run["parent"] else None
        if not parent:
            section("Önce / sonra", "")
            empty("🔀", "Bu ilk versiyon. Bir düzenleme yaz ya da bir dal seç; karşılaştırma burada görünecek.")
        else:
            section(f"Önce / sonra · v{parent['version']} → v{run['version']}", "karşılaştırma")
            c1, c2 = st.columns([1.3, 1])
            view = c1.segmented_control("Görünüm", data.VIEWS, default="iso", format_func=lambda v: data.VIEW_LABELS[v],
                                        key="cmp_view", label_visibility="collapsed") or "iso"
            mode = c2.segmented_control("Mod", ["Kaydırıcı", "Yan yana", "Fark"], default="Kaydırıcı",
                                        key="cmp_mode", label_visibility="collapsed") or "Kaydırıcı"
            pb, pa = parent["renders"].get(view), run["renders"].get(view)
            if not (pb and pa):
                st.info("Bu görünüm için render yok.")
            elif mode == "Kaydırıcı":
                components.html(slider_html(data.img_uri(pb, 700), data.img_uri(pa, 700),
                                            f"v{parent['version']}", f"v{run['version']}"), height=580)
            elif mode == "Yan yana":
                a, b = st.columns(2)
                a.image(pb, caption=f"önce · v{parent['version']}", use_container_width=True)
                b.image(pa, caption=f"sonra · v{run['version']}", use_container_width=True)
            else:
                st.markdown(f'<div style="border-radius:20px;overflow:hidden;border:1px solid var(--line)">'
                            f'<img src="{data.diff_uri(pb, pa)}" style="width:100%;display:block"/></div>',
                            unsafe_allow_html=True)
                st.caption("Camgöbeği: iki render arasında değişen pikseller.")
            fig = dims_chart(data.load_result(parent["path"]), data.load_result(run["path"]))
            if fig:
                st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False}, key="dims")

    section(f"v{run['version']} ayrıntıları", run["id"])
    render_detail(data.load_result(run["path"]), key=f"edit_{run['id']}")
