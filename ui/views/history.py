"""History: every saved run, filterable, with a timeline and a full detail view."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui import data
from ui.run_detail import render as render_detail
from ui.theme import CRITICAL, GOOD, METHOD_ORDER, hero, method_label, section


def timeline(df: pd.DataFrame) -> go.Figure:
    df = df.sort_values("time").assign(n=range(1, len(df) + 1))
    fig = go.Figure()
    lanes = [method_label(m) for m in METHOD_ORDER if m in df["method"].unique()]
    for ok, name, col, sym in ((True, "geometri geçerli ✓", GOOD, "circle"), (False, "hatalı ✕", CRITICAL, "x")):
        s = df[df["valid"] == ok]
        fig.add_trace(go.Scatter(
            x=s["n"], y=s["method"].map(method_label), mode="markers", name=name,
            marker=dict(color=col, size=11 + s["score"].fillna(0) * 0.9, symbol=sym, opacity=.85,
                        line=dict(color="#07080f", width=1.5)),
            customdata=pd.DataFrame({"p": s["prompt"], "s": s["score"].fillna("—"), "t": s["time"].dt.strftime("%d.%m %H:%M")}).values,
            hovertemplate="<b>%{customdata[0]}</b><br>critic %{customdata[1]}<br>%{customdata[2]} · #%{x}<extra>%{y}</extra>"))
    fig.update_layout(height=300, title="Çalıştırma zaman tüneli (nokta boyutu = critic puanı)",
                      yaxis=dict(categoryorder="array", categoryarray=lanes[::-1], title=""),
                      xaxis_title="çalıştırma sırası (eskiden yeniye)", legend=dict(y=-0.28))
    return fig


def page() -> None:
    hero("Geçmiş · outputs/", "Her deneme bir iz bırakır.",
         "Tüm kayıtlı çalıştırmalar: filtrele, satıra tıkla, render’ları, 3D modeli, planı ve kodu incele.")
    runs = data.load_runs()
    if not runs:
        st.info("Kayıt yok.")
        return
    df = pd.DataFrame(runs)
    c1, c2, c3 = st.columns([2, 2, 1.2])
    text = c1.text_input("Ara", placeholder="prompt ya da düzenleme…", key="h_text")
    methods = [m for m in METHOD_ORDER if m in df["method"].unique()]
    pick_m = c2.multiselect("Yöntem", methods, default=methods, format_func=method_label, key="h_methods")
    status = c3.segmented_control("Durum", ["Hepsi", "Geçerli", "Hatalı"], default="Hepsi", key="h_status") or "Hepsi"
    f = df[df["method"].isin(pick_m)]
    if text:
        t = text.lower()
        f = f[f["prompt"].str.lower().str.contains(t, regex=False) |
              f["edit_request"].fillna("").str.lower().str.contains(t, regex=False)]
    if status != "Hepsi":
        f = f[f["valid"] == (status == "Geçerli")]
    if f.empty:
        st.info("Filtreye uyan çalıştırma yok.")
        return

    st.plotly_chart(timeline(f), use_container_width=True, config={"displaylogo": False, "displayModeBar": False})

    section("Çalıştırmalar", f"{len(f)} kayıt")
    table = pd.DataFrame({
        "görsel": [data.img_uri(r.get("beauty") or r.get("iso"), 96) for r in f["renders"]],
        "zaman": f["time"], "prompt": f["prompt"],
        "düzenleme": f["edit_request"].fillna(""),
        "yöntem": f["method"].map(method_label),
        "geçerli": f["valid"], "critic": f["score"], "deneme": f["attempts"], "groq": f["llm_calls"],
        "id": f["id"],
    })
    ev = st.dataframe(
        table, use_container_width=True, hide_index=True, height=480, on_select="rerun", selection_mode="single-row",
        key="h_table", row_height=64,
        column_config={
            "görsel": st.column_config.ImageColumn("görsel", width="small"),
            "zaman": st.column_config.DatetimeColumn("zaman", format="DD.MM HH:mm"),
            "geçerli": st.column_config.CheckboxColumn("geçerli"),
            "critic": st.column_config.ProgressColumn("critic", min_value=0, max_value=10, format="%d/10"),
            "groq": st.column_config.NumberColumn("Groq çağrısı"),
            "id": st.column_config.TextColumn("klasör", width="medium"),
        })
    rows = (ev or {}).get("selection", {}).get("rows", []) if ev else []
    if not rows:
        st.markdown('<div class="ba-muted">👆 Ayrıntı için bir satır seç.</div>', unsafe_allow_html=True)
        return
    run = f.iloc[rows[0]]
    section(f"“{run['prompt']}”" + (f" ✏️ {run['edit_request']}" if run["edit_request"] else ""), run["id"])
    c1, c2, _ = st.columns([1.2, 1.2, 4])
    if run["method"] in ("full", "full_norag", "coder", "edit") and c1.button("▶ Stüdyoda oynat", use_container_width=True):
        st.session_state.replay_target = run["id"]
        st.session_state.view_run = None
        st.switch_page(st.session_state["pages"]["studio"])
    if run["editable"] and run["valid"] and c2.button("✏️ Düzenle", use_container_width=True):
        st.session_state.edit_goto = run["id"]
        st.switch_page(st.session_state["pages"]["edit"])
    render_detail(data.load_result(run["path"]), key=f"hist_{run['id']}")
