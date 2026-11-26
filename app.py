r"""BlendAgent Studio: Streamlit UI.

    .venv\Scripts\streamlit.exe run app.py

Demo mode (default) replays saved runs from outputs/ and never calls Groq.
Live mode runs the real pipeline and asks for confirmation before every Groq-using run.
"""

from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="BlendAgent Studio", page_icon="💎", layout="wide", initial_sidebar_state="expanded")

from ui import data, theme  # noqa: E402
from ui.views import analytics, edit, history, library, studio  # noqa: E402

theme.inject()

pages = {
    "studio": st.Page(studio.page, title="Stüdyo", icon=":material/auto_awesome:", url_path="studio", default=True),
    "edit": st.Page(edit.page, title="Düzenle", icon=":material/forum:", url_path="edit"),
    "analytics": st.Page(analytics.page, title="Analiz", icon=":material/monitoring:", url_path="analytics"),
    "library": st.Page(library.page, title="RAG Kütüphanesi", icon=":material/photo_library:", url_path="library"),
    "history": st.Page(history.page, title="Geçmiş", icon=":material/history:", url_path="history"),
}
st.session_state["pages"] = pages

with st.sidebar:
    st.markdown('<div class="ba-brand"><div class="logo">💎</div><div><b>BlendAgent</b>'
                '<span>SE423 · metinden 3D’ye ajanlar</span></div></div>', unsafe_allow_html=True)
    demo = st.toggle("Demo modu (Groq yok)", value=st.session_state.get("demo", True), key="demo_toggle",
                     help="Açıkken kayıtlı çalışmalar canlıymış gibi oynatılır; hiçbir API çağrısı yapılmaz.")
    st.session_state["demo"] = demo
    if demo:
        st.slider("Oynatma hızı", 0.5, 6.0, st.session_state.get("speed", 1.5), 0.5, key="speed")
        st.markdown('<div class="ba-mode demo">🟢 <b>Demo</b> · kayıtlı çalışmalar oynatılır, kota harcanmaz.</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown('<div class="ba-mode live">🟠 <b>Canlı mod</b> · Üret ve Düzenle gerçek Groq/Gemini çağrısı yapar; '
                    'her çalıştırmadan önce onay istenir.</div>', unsafe_allow_html=True)
    runs = data.load_runs()
    lib = data.load_library()
    st.markdown("---")
    c1, c2 = st.columns(2)
    c1.metric("Çalıştırma", len(runs))
    c2.metric("RAG örneği", len(lib))
    scored = [r["score"] for r in runs if r["score"] is not None]
    c1.metric("Ort. critic", f"{sum(scored) / len(scored):.1f}" if scored else "—")
    c2.metric("Geçerli", f"{100 * sum(r['valid'] for r in runs) / max(len(runs), 1):.0f}%")
    if st.button("↻ Verileri yenile", use_container_width=True):
        data.load_runs.clear()
        data.load_library.clear()
        data.load_benchmarks.clear()
        st.rerun()

st.navigation(list(pages.values()), position="top").run()
