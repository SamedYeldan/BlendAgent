"""Everything about one finished run: renders, 3D, plan vs reality, checks, timeline, code."""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui.data import VIEW_LABELS, attempt_info, img_uri
from ui.pipeline_view import replay_events
from ui.theme import chip, method_label, section
from ui.viz import NODE_COLORS, NODE_LABELS, gauge, load_mesh, mesh_figure, node_timeline, plan_vs_actual


def views_html(renders: dict, result: dict | None = None, big: str = "iso") -> str:
    if not renders:
        return '<div class="ba-empty"><div class="big">🫥</div><div>Render yok</div></div>'
    if renders.get("beauty"):    # showcase render with materials is the hero image when there is one
        big = "beauty"
        small = ["iso", "front", "side"]
    else:
        small = ["front", "side", "top"]
    cells = [f'<div class="main"><span class="lab">{VIEW_LABELS[big]}</span><img src="{img_uri(renders.get(big), 900)}"/></div>']
    cells += [f'<div><span class="lab">{VIEW_LABELS[v]}</span><img src="{img_uri(renders[v], 420)}"/></div>'
              for v in small if renders.get(v)]
    if result:
        b = result.get("scene_bounds") or {}
        size = " × ".join(f"{hi - lo:.2f}" for lo, hi in zip(b.get("min", []), b.get("max", []))) or "—"
        meshes = [o for o in result.get("objects") or [] if o.get("type") == "MESH"]
        faces = sum(o.get("faces") or 0 for o in meshes)
        cells.append(f'<div class="info"><div><div class="k">Boyut (m)</div><div class="v">{size}</div></div>'
                     f'<div><div class="k">Parça</div><div class="v">{len(meshes)}</div></div>'
                     f'<div><div class="k">Yüz sayısı</div><div class="v">{faces:,}</div></div></div>')
    return '<div class="ba-views">' + "".join(cells) + "</div>"


def status_chips(r: dict) -> str:
    v = r.get("validation") or {}
    ok_run, ok_geo = bool(r.get("success")), bool(r.get("success")) and bool(v.get("ok"))
    rev = r.get("review") or {}
    c = [chip(method_label(r.get("method")), "violet", dot=True)]
    if r.get("adapted") and r.get("parts"):
        c.append(chip(f"🧩 {len(r['parts'])} parçadan birleştirildi", "cyan"))
    elif r.get("adapted"):
        c.append(chip(f"🧬 {r.get('reference')} örneğinden", "cyan"))
    c.append(chip("✓ çalıştı" if ok_run else "✕ çöktü", "good" if ok_run else "bad"))
    c.append(chip("✓ geometri geçerli" if ok_geo else "✕ geometri hatalı", "good" if ok_geo else "bad"))
    if rev.get("model"):
        c.append(chip(f"👁️ critic {rev.get('score')}/10", "good" if rev.get("approved") else "warn"))
    elif r.get("method") not in ("baseline", "coder"):
        c.append(chip("critic yok", ""))
    c.append(chip(f"{r.get('attempts', 1)} deneme", "cyan"))
    c.append(chip(f"{r.get('llm_calls', 0)} Groq çağrısı", "cyan"))
    if r.get("escalations"):
        c.append(chip(f"⚡ {r['escalations']}× 120B'ye yükseldi", "warn"))
    if r.get("version"):
        c.append(chip(f"v{r['version']}", "violet"))
    return "".join(c)


def _film(result: dict) -> str:
    shots = []
    for h in result.get("history") or []:
        if h.get("step") in ("code", "react") and h.get("out_dir"):
            a = attempt_info(h["out_dir"])
            iso = (a.get("renders") or {}).get("iso")
            if not iso:
                continue
            ok = h.get("valid") and h.get("executed", True) if h["step"] == "code" else h.get("fixed")
            label = f"#{h.get('attempt')}" + (" ReAct" if h["step"] == "react" else "")
            issues = ", ".join(dict.fromkeys(h.get("issues") or [])) or ("geçti" if ok else "hata")
            shots.append((iso, label, ok, issues))
    if len(shots) < 2:
        return ""
    cells = "".join(
        f'<div class="ba-shot" style="animation-delay:{i * 80}ms"><div class="st">'
        f'{chip("✓", "good") if ok else chip("✕", "bad")}</div><img src="{img_uri(p, 220)}"/>'
        f'<div class="cap"><b>{html.escape(lbl)}</b><span>{html.escape(iss[:22])}</span></div></div>'
        for i, (p, lbl, ok, iss) in enumerate(shots))
    return '<div class="ba-film">' + cells + "</div>"


def _adaptation(result: dict) -> None:
    """How an adapted run was made: what the scout understood, which tested script it started from, web facts."""
    from ui.data import LIB_OUT
    subj = result.get("subject") or {}
    ref = result.get("reference")
    scout = next((h for h in result.get("history") or [] if h.get("step") == "scout"), {})
    research = next((h for h in result.get("history") or [] if h.get("step") == "research"), {})
    c1, c2 = st.columns([1, 1.4], gap="large")
    with c1:
        thumb = LIB_OUT / str(ref) / "render_iso.png"
        if result.get("parts"):
            from ui.data import ROOT
            names = "".join(chip(p, "cyan") for p in result["parts"])
            st.markdown(f'<div class="ba-card"><h4>🧩 Kullanılan test edilmiş parçalar</h4><div>{names}</div>'
                        f'<div class="ba-muted">{html.escape(scout.get("reason") or "")}</div></div>',
                        unsafe_allow_html=True)
            shots = [ROOT / "outputs" / "_parts" / p / "render_iso.png" for p in result["parts"]]
            shots = [str(x) for x in shots if x.exists()][:6]
            if shots:
                st.image(shots, width=110)
        else:
            st.markdown(f'<div class="ba-card"><h4>🧬 Başlangıç noktası: <code>{html.escape(str(ref))}</code></h4>'
                        f'<div class="ba-muted">{html.escape(scout.get("reason") or "")}</div></div>',
                        unsafe_allow_html=True)
        if thumb.exists() and not result.get("parts"):
            a, b = st.columns(2)
            a.image(str(thumb), caption="kütüphanedeki test edilmiş örnek", use_container_width=True)
            iso = (result.get("renders") or {}).get("iso")
            if iso:
                b.image(iso, caption="uyarlanmış sonuç", use_container_width=True)
    with c2:
        feats = "".join(chip(f, "violet") for f in subj.get("features") or [])
        size = subj.get("size")
        st.markdown(f'<div class="ba-card"><h4>🔭 Scout’un anladığı: {html.escape(subj.get("english_name") or "?")}</h4>'
                    f'<div>{feats}</div>'
                    + (f'<div class="ba-muted" style="margin-top:.4rem">Tipik ölçü (m): {size}</div>' if size else "")
                    + "</div>", unsafe_allow_html=True)
        refs = [p for p in result.get("ref_images") or [] if Path(p).exists()]
        if refs:
            st.markdown('<div class="ba-muted" style="margin:.6rem 0 .3rem">📷 Critic’e gösterilen gerçek fotoğraflar (web)</div>',
                        unsafe_allow_html=True)
            cols = st.columns(len(refs))
            for c, p in zip(cols, refs):
                c.image(p, use_container_width=True)
        facts = result.get("web_facts") or ""
        src = research.get("sources") or []
        st.markdown('<div class="ba-card" style="margin-top:.7rem"><h4>🌐 Web’den bulunan bilgiler</h4>'
                    + (f'<div class="ba-muted" style="white-space:pre-wrap">{html.escape(facts)}</div>' if facts
                       else '<div class="ba-muted">Arama sonuç vermedi.</div>')
                    + "".join(f'<div><a href="{html.escape(u)}" target="_blank" class="ba-muted">↗ {html.escape(u[:70])}</a></div>'
                              for u in src[:5])
                    + "</div>", unsafe_allow_html=True)


def render(result: dict, key: str = "rd") -> None:
    d = Path(result.get("_dir") or result.get("out_dir"))
    st.markdown(f'<div style="margin:.2rem 0 .6rem">{status_chips(result)}</div>', unsafe_allow_html=True)
    if result.get("edit_request"):
        st.markdown(f'<div class="ba-card">✏️ <b>Düzenleme isteği:</b> “{html.escape(result["edit_request"])}”</div>',
                    unsafe_allow_html=True)

    tabs = st.tabs(["🖼️ Render", "🧊 3D model", "🧬 Uyarlama" if result.get("adapted") else "🧭 Plan ↔ gerçek", "🧪 Kontroller & Critic", "⏱️ Zaman çizelgesi", "💻 Kod"])

    with tabs[0]:
        st.markdown(views_html(result.get("renders") or {}, result), unsafe_allow_html=True)
        film = _film(result)
        if film:
            section("Denemelerin evrimi", "attempts")
            st.markdown(film, unsafe_allow_html=True)

    with tabs[1]:
        blend = result.get("blend_path")
        blend = blend if blend and Path(blend).exists() else str(d / "scene.blend")
        glb = d / "asset.glb"
        if glb.exists() and glb.stat().st_size < 25_000_000 and st.toggle(
                "Gerçek malzemelerle (GLB, dokulu)", value=True, key=f"{key}_glb"):
            import base64

            import streamlit.components.v1 as components
            data = base64.b64encode(glb.read_bytes()).decode()
            components.html(
                '<script type="module" src="https://unpkg.com/@google/model-viewer@3.5.0/dist/model-viewer.min.js">'
                '</script><model-viewer src="data:model/gltf-binary;base64,' + data + '" camera-controls auto-rotate '
                'shadow-intensity="1" exposure="1.05" environment-image="neutral" '
                'style="width:100%;height:600px;background:linear-gradient(#20242c,#3a3f4a);border-radius:12px">'
                '</model-viewer>', height=620)
            st.caption(f"asset.glb · {glb.stat().st_size / 1e6:.1f} MB · fareyle döndür, tekerlekle yakınlaştır "
                       "(oyun motorlarına giden dosyanın aynısı)")
        elif not Path(blend).exists():
            st.info("Bu çalışmada .blend dosyası yok.")
        else:
            c1, c2, _ = st.columns([1, 1, 4])
            clay = c1.toggle("Kil görünüm", value=False, key=f"{key}_clay")
            wire = c2.toggle("Tel kafes", value=False, key=f"{key}_wire")
            with st.spinner("Blender'dan mesh alınıyor…"):
                mesh = load_mesh(blend)
            if mesh and mesh.get("objects"):
                st.plotly_chart(mesh_figure(mesh, clay=clay, wire=wire), use_container_width=True,
                                config={"displaylogo": False}, key=f"{key}_mesh")
                st.caption(f"{len(mesh['objects'])} nesne · {mesh['triangles']:,} üçgen"
                           + (f" (gösterim için 1/{mesh['stride']} seyreltildi)" if mesh.get("stride", 1) > 1 else "")
                           + " · fareyle döndür, tekerlekle yakınlaştır")
            else:
                st.warning("Mesh dışa aktarılamadı.")

    with tabs[2]:
        plan = result.get("plan")
        if result.get("adapted"):
            _adaptation(result)
        elif not plan:
            st.info("Bu yöntem plan kullanmıyor (baseline / coder).")
        else:
            c1, c2 = st.columns([1.5, 1], gap="large")
            with c1:
                st.plotly_chart(plan_vs_actual(plan, result.get("objects") or []), use_container_width=True,
                                config={"displaylogo": False}, key=f"{key}_pva")
            with c2:
                st.markdown(f'<div class="ba-card"><h4>🧠 {html.escape(plan.get("object", ""))}</h4>'
                            f'<div class="ba-muted">Genel boyut (m): {plan.get("overall_dimensions")}</div>'
                            f'<div style="margin-top:.5rem">{"".join(chip(p["name"] + " · " + p.get("primitive", "?"), "violet") for p in plan.get("parts", []))}</div></div>',
                            unsafe_allow_html=True)
                diff = result.get("plan_diff")
                if diff:
                    changed = diff.get("changed") or {}
                    st.markdown('<div class="ba-card" style="margin-top:.7rem"><h4>✏️ Plan farkı</h4>'
                                + "".join(chip(f"~ {k}: {', '.join(v)}", "warn") for k, v in changed.items())
                                + "".join(chip(f"+ {k}", "good") for k in diff.get("added") or [])
                                + "".join(chip(f"− {k}", "bad") for k in diff.get("removed") or [])
                                + "</div>", unsafe_allow_html=True)
            rows = [{"parça": p["name"], "tip": p.get("primitive"), "boyut (m)": str(p.get("dimensions")),
                     "konum": str(p.get("location")), "destek": p.get("supported_by"), "not": p.get("notes", "")}
                    for p in plan.get("parts", [])]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with tabs[3]:
        rev = result.get("review") or {}
        c1, c2 = st.columns([1, 1.4], gap="large")
        with c1:
            if rev.get("model"):
                st.plotly_chart(gauge(rev.get("score"), rev.get("approved")), use_container_width=True,
                                config={"displayModeBar": False}, key=f"{key}_gauge")
                st.markdown(f'<div style="text-align:center">{chip("✓ onaylandı" if rev.get("approved") else "✕ reddedildi", "good" if rev.get("approved") else "warn")}'
                            f'{chip(rev.get("model"), "mono")}</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="ba-empty"><div class="big">👁️</div><div>Bu çalışmada critic puanı yok</div></div>',
                            unsafe_allow_html=True)
        with c2:
            issues = rev.get("issues") or []
            st.markdown("##### 👁️ Critic’in gördükleri")
            if issues:
                for i in issues:
                    st.markdown(f'<div class="ba-ev warn"><div class="ic">!</div><div class="det">{html.escape(i)}</div><div></div></div>',
                                unsafe_allow_html=True)
            else:
                st.markdown('<div class="ba-muted">Sorun bildirilmedi.</div>', unsafe_allow_html=True)
            v = result.get("validation") or {}
            st.markdown("##### 📐 Geometri doğrulayıcı")
            if v.get("issues"):
                st.dataframe(pd.DataFrame([{"kontrol": i.get("check"), "seviye": i.get("severity"),
                                            "mesaj": i.get("message")} for i in v["issues"]]),
                             use_container_width=True, hide_index=True)
            else:
                st.markdown(chip("✓ tüm kontroller geçti", "good"), unsafe_allow_html=True)
        sil = (result.get("subject") or {}).get("silhouette")
        front = (result.get("renders") or {}).get("front")
        if sil and front:
            from blendagent.tools.silhouette import measure
            hs = [h for h, _ in sil]
            got = measure(front, hs)
            if got:
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=[w for _, w in sil] + [-w for _, w in sil][::-1], y=hs + hs[::-1],
                                         fill="toself", name="hedef (Scout + web)", line=dict(color="#9085e9", width=2, dash="dot"),
                                         fillcolor="rgba(144,133,233,.12)", hoverinfo="skip"))
                fig.add_trace(go.Scatter(x=got + [-g for g in got][::-1], y=hs + hs[::-1], fill="toself",
                                         name="ölçülen (ön render)", line=dict(color="#22d3ee", width=2),
                                         fillcolor="rgba(34,211,238,.10)", hoverinfo="skip"))
                fig.update_layout(height=340, title="Silüet: hedef ↔ ölçülen (genişlik / en geniş nokta)",
                                  xaxis=dict(range=[-1.15, 1.15], zeroline=False, title=""),
                                  yaxis=dict(range=[-0.05, 1.05], title="göreli yükseklik"))
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{key}_sil")
        objs = [o for o in result.get("objects") or [] if o.get("type") == "MESH"]
        if objs:
            st.markdown("##### 🧱 Sahnedeki nesneler")
            st.dataframe(pd.DataFrame([{"nesne": o["name"], "boyut (m)": str(o.get("dimensions")),
                                        "alt z": o.get("bbox_min", [0, 0, 0])[2], "üst z": o.get("bbox_max", [0, 0, 0])[2],
                                        "köşe": o.get("vertices"), "yüz": o.get("faces"), "ebeveyn": o.get("parent")}
                                       for o in objs]),
                         use_container_width=True, hide_index=True,
                         column_config={"yüz": st.column_config.ProgressColumn("yüz", format="%d", min_value=0,
                                                                               max_value=max(o.get("faces") or 0 for o in objs) or 1)})

    with tabs[4]:
        events = replay_events(result)
        if not events:
            st.info("Bu çalışmanın adım geçmişi yok (baseline tek çağrıdır).")
        else:
            if events[0]["estimated"]:
                st.caption("ℹ️ Bu eski çalışmada adım süreleri kaydedilmemiş: Blender süreleri gerçek, LLM adımları tahmini. "
                           "Yeni çalışmalarda her adımın gerçek süresi ve token’ı kaydediliyor.")
            st.plotly_chart(node_timeline(events), use_container_width=True, config={"displaylogo": False},
                            key=f"{key}_tl")
            tok = [(e["node"], e["groq"].get("prompt_tokens", 0), e["groq"].get("completion_tokens", 0))
                   for e in events if e["groq"].get("total_tokens")]
            if tok:
                agg: dict[str, list[int]] = {}
                for n, p, c in tok:
                    a = agg.setdefault(n, [0, 0])
                    a[0] += p
                    a[1] += c
                fig = go.Figure()
                names = [NODE_LABELS.get(n, n) for n in agg]
                fig.add_bar(x=names, y=[v[0] for v in agg.values()], name="prompt", marker_color="#3987e5",
                            marker_cornerradius=4)
                fig.add_bar(x=names, y=[v[1] for v in agg.values()], name="completion", marker_color="#d95926",
                            marker_cornerradius=4)
                fig.update_layout(barmode="stack", height=300, title="Adım başına Groq token’ı",
                                  yaxis_title="token")
                st.plotly_chart(fig, use_container_width=True, key=f"{key}_tok")
            reacts = [h for h in result.get("history") or [] if h.get("step") == "react"]
            for h in reacts:
                st.markdown(f"##### 🛠️ ReAct izi (deneme #{h.get('attempt')}, {'onardı' if h.get('fixed') else 'onaramadı'})")
                rows = "".join(
                    f'<div class="ba-ev {"good" if "ok" in str(t.get("outcome", "")).lower() or "passed" in str(t.get("outcome", "")) else "warn"}">'
                    f'<div class="ic">{t.get("step")}</div><div><div class="ttl">{html.escape(str(t.get("tool")))}'
                    f' <span class="ba-chip mono">{html.escape(str(t.get("model", "")).replace("openai/", ""))}</span></div>'
                    f'<div class="det">{html.escape(str(t.get("outcome", "")))}</div></div><div></div></div>'
                    for t in h.get("trace") or [])
                st.markdown(f'<div class="ba-feed" style="max-height:none">{rows}</div>', unsafe_allow_html=True)

    with tabs[5]:
        script = d / "script.py"
        code = script.read_text(encoding="utf-8") if script.exists() else "# script.py bulunamadı"
        c1, c2, c3, c4, _ = st.columns([1, 1, 1, 1, 2])
        c1.download_button("⬇️ script.py", code, file_name=f"{d.name}.py", key=f"{key}_dl_py")
        blend = d / "scene.blend"
        if blend.exists():
            c2.download_button("⬇️ scene.blend", blend.read_bytes(), file_name=f"{d.name}.blend", key=f"{key}_dl_bl")
        glb = d / "asset.glb"
        if glb.exists():
            c4.download_button("⬇️ asset.glb", glb.read_bytes(), file_name=f"{d.name}.glb", key=f"{key}_dl_glb",
                               help="Oyun motorları (Unity, Unreal, Godot) ve web için")
        clean = {k: v for k, v in result.items() if not k.startswith("_")}
        c3.download_button("⬇️ result.json", json.dumps(clean, indent=2), file_name=f"{d.name}.json", key=f"{key}_dl_js")
        st.code(code, language="python", line_numbers=True)
