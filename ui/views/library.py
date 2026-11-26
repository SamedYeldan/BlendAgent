"""RAG library: gallery of the tested example scripts, semantic search and an embedding map."""

from __future__ import annotations

import html

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from ui import data
from ui.run_detail import views_html
from ui.theme import ACCENT_2, chip, hero, kpis, section
from ui.viz import load_mesh, mesh_figure

THRESHOLD = 0.75   # retrieve() drops hits farther than this


@st.cache_resource(show_spinner="RAG indeksi açılıyor…")
def _collection():
    from blendagent.rag.store import get_collection
    return get_collection()


@st.cache_data(show_spinner=False)
def _embeddings() -> tuple[list[str], np.ndarray]:
    got = _collection().get(include=["embeddings"])
    return list(got["ids"]), np.asarray(got["embeddings"], dtype=float)


@st.cache_data(show_spinner=False)
def _pca() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    _, X = _embeddings()
    mu = X.mean(axis=0)
    _, _, vt = np.linalg.svd(X - mu, full_matrices=False)
    comps = vt[:2]
    return (X - mu) @ comps.T, mu, comps


@st.cache_data(show_spinner=False, max_entries=64)
def search(query: str, k: int = 6) -> tuple[list[tuple[str, float]], list[float]]:
    col = _collection()
    res = col.query(query_texts=[query], n_results=k, include=["distances", "embeddings"])
    hits = list(zip(res["ids"][0], res["distances"][0]))
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
    q = DefaultEmbeddingFunction()([query])[0]
    return hits, [float(v) for v in q]


def map_figure(items: list[dict], hits: list[tuple[str, float]], qvec: list[float] | None) -> go.Figure:
    ids, _ = _embeddings()
    P, mu, comps = _pca()
    by_id = {it["id"]: it for it in items}
    fig = go.Figure()
    cats = list(dict.fromkeys(by_id[i]["category"] for i in ids if i in by_id))
    for c in cats:
        idx = [n for n, i in enumerate(ids) if i in by_id and by_id[i]["category"] == c]
        fig.add_trace(go.Scatter(
            x=P[idx, 0], y=P[idx, 1], mode="markers", name=c,
            marker=dict(size=12, color=data.CAT_COLORS.get(c, "#7d8099"), line=dict(color="#07080f", width=2), opacity=.9),
            text=[by_id[ids[n]]["title"] for n in idx], customdata=[ids[n] for n in idx],
            hovertemplate="<b>%{text}</b><br>%{customdata}<extra>" + c + "</extra>"))
    if qvec is not None and hits:
        q2 = (np.asarray(qvec) - mu) @ comps.T
        pos = {i: n for n, i in enumerate(ids)}
        for hid, dist in hits[:4]:
            n = pos.get(hid)
            if n is None:
                continue
            fig.add_trace(go.Scatter(x=[q2[0], P[n, 0]], y=[q2[1], P[n, 1]], mode="lines", showlegend=False,
                                     line=dict(color=ACCENT_2 if dist <= THRESHOLD else "#5b5f80", width=2,
                                               dash="solid" if dist <= THRESHOLD else "dot"), hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=[q2[0]], y=[q2[1]], mode="markers+text", name="sorgu", text=["  sorgu"],
                                 textposition="middle right", textfont=dict(color="#fff", size=13),
                                 marker=dict(size=22, symbol="star", color="#fff", line=dict(color=ACCENT_2, width=3)),
                                 hoverinfo="skip"))
    fig.update_layout(height=520, title="Embedding haritası (MiniLM 384 boyut → PCA 2B)",
                      xaxis=dict(showticklabels=False, zeroline=False, title=""),
                      yaxis=dict(showticklabels=False, zeroline=False, title=""))
    return fig


def gallery_html(items: list[dict]) -> str:
    cells = []
    for i, it in enumerate(items):
        tags = ", ".join(it["tags"].split(",")[:3])
        cells.append(f'<div class="ba-tile" style="animation-delay:{min(i, 30) * 25}ms" title="{html.escape(it["notes"][:300])}">'
                     f'<span class="cat">{chip(it["emoji"] + " " + it["category"])}</span>'
                     f'<span class="score">{chip(f"{it["parts"]} parça", "cyan")}</span>'
                     f'<img loading="lazy" src="{data.img_uri(it["thumb"], 300)}"/>'
                     f'<div class="meta"><b>{html.escape(it["title"][:40])}</b><span>{html.escape(tags[:60])}</span></div></div>')
    return '<div class="ba-gallery">' + "".join(cells) + "</div>"


def page() -> None:
    hero("RAG · test edilmiş Blender örnekleri", "Ajanların ilham kütüphanesi.",
         "Her örnek Blender’da çalışan ve doğrulayıcıdan geçen bir bpy betiği. Coder bunları cevap olarak değil, "
         "teknik ilhamı olarak kullanır. Ara, haritada gez, 3D olarak incele.")
    items = data.load_library()
    cats = list(dict.fromkeys(it["category"] for it in items))
    kpis([
        {"label": "Örnek betik", "value": len(items), "sub": "knowledge/*.py"},
        {"label": "Kategori", "value": len(cats), "sub": " · ".join(cats[:3]) + "…", "glow": "rgba(34,211,238,.28)"},
        {"label": "Render edildi", "value": sum(1 for i in items if i["thumb"]), "sub": "Blender 5.2 · Workbench",
         "glow": "rgba(12,163,12,.28)"},
        {"label": "Kod satırı", "value": sum(i["lines"] for i in items), "sub": "toplam", "glow": "rgba(250,178,25,.25)"},
        {"label": "Yüz", "value": sum(i["faces"] for i in items), "sub": "tüm örneklerde", "glow": "rgba(244,114,182,.25)"},
    ])
    if not any(i["thumb"] for i in items):
        st.warning("Küçük resimler yok. Oluşturmak için (sadece Blender): `.venv\\Scripts\\python.exe -m ui.build_library`")

    section("Semantik arama", "retrieve()")
    q = st.text_input("Ne arıyorsun?", key="lib_q", placeholder="ör. a ceramic vase, wooden stool, sword…")
    hits, qvec = (search(q) if q.strip() else ([], None))
    a, b = st.columns([1, 1.5], gap="large")
    with a:
        if hits:
            by_id = {it["id"]: it for it in items}
            rows = []
            for i, (hid, dist) in enumerate(hits):
                it = by_id.get(hid)
                if not it:
                    continue
                sim = max(0.0, 1 - dist)
                used = dist <= THRESHOLD and i < 2
                rows.append(f'<div class="ba-hit" style="animation-delay:{i * 70}ms"><img src="{data.img_uri(it["thumb"], 160)}"/>'
                            f'<div><div class="nm">{html.escape(it["title"][:44])} '
                            f'{chip("pipeline’a gider", "good") if used else (chip("eşik dışı", "bad") if dist > THRESHOLD else chip("aday", ""))}</div>'
                            f'<div class="ba-muted">{hid} · mesafe {dist:.3f}</div>'
                            f'<div class="bar"><div style="width:{sim * 100:.0f}%; animation-delay:{i * 90}ms"></div></div></div></div>')
            st.markdown("".join(rows), unsafe_allow_html=True)
            st.caption(f"Pipeline en yakın 2 örneği alır; kosinüs mesafesi {THRESHOLD}’ten büyük olanları yanıltmasın diye atar.")
        else:
            st.markdown('<div class="ba-empty"><div class="big">🔎</div><div>Bir şey yaz; en yakın örnekler ve '
                        'haritadaki konumu burada görünsün.</div></div>', unsafe_allow_html=True)
    with b:
        ev = st.plotly_chart(map_figure(items, hits, qvec), use_container_width=True, config={"displaylogo": False},
                             on_select="rerun", selection_mode="points", key="lib_map")
        sel = (ev or {}).get("selection", {}).get("points", []) if ev else []
        if sel and sel[0].get("customdata") and sel[0]["customdata"] != st.session_state.get("_lib_map_last"):
            st.session_state.lib_sel = st.session_state._lib_map_last = sel[0]["customdata"]
    if hits and st.session_state.get("_lib_q_last") != q:
        st.session_state.lib_sel = hits[0][0]
    st.session_state._lib_q_last = q

    section("Galeri", f"{len(items)} örnek")
    pick_c = st.pills("Kategori", ["Hepsi"] + cats, default="Hepsi", key="lib_cat", label_visibility="collapsed")
    shown = [it for it in items if pick_c in (None, "Hepsi") or it["category"] == pick_c]
    st.markdown(gallery_html(shown), unsafe_allow_html=True)

    section("Örneği incele", "detay")
    ids = [it["id"] for it in items]
    if st.session_state.get("lib_sel") not in ids:
        st.session_state.lib_sel = ids[0]
    pick = st.selectbox("Örnek", ids, key="lib_sel",
                        format_func=lambda i: next(f"{x['emoji']} {x['title']} ({i})" for x in items if x["id"] == i))
    it = next(x for x in items if x["id"] == pick)
    st.markdown(f'<div style="margin:.2rem 0 .6rem">{chip(it["emoji"] + " " + it["category"], "violet")}'
                + "".join(chip(t.strip(), "") for t in it["tags"].split(",")[:8])
                + (chip(f"{it['size'][0]} × {it['size'][1]} × {it['size'][2]} m", "cyan") if it["size"] else "")
                + "</div>", unsafe_allow_html=True)
    t1, t2, t3 = st.tabs(["🖼️ Render", "🧊 3D", "💻 Kod & notlar"])
    with t1:
        st.markdown(views_html(it["renders"]), unsafe_allow_html=True)
    with t2:
        if it["blend"]:
            with st.spinner("Mesh hazırlanıyor…"):
                mesh = load_mesh(it["blend"])
            if mesh and mesh.get("objects"):
                st.plotly_chart(mesh_figure(mesh), use_container_width=True, config={"displaylogo": False}, key="lib_mesh")
        else:
            st.info("Önce `python -m ui.build_library` ile render et.")
    with t3:
        st.markdown(f'<div class="ba-card"><h4>📝 Notlar</h4><div class="ba-muted">{html.escape(it["notes"])}</div></div>',
                    unsafe_allow_html=True)
        st.code(it["code"], language="python", line_numbers=True)
