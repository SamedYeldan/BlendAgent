"""Analytics: how the methods compare, where runs fail, what the critic thinks, what Groq costs."""

from __future__ import annotations

from collections import Counter, defaultdict

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui import data
from ui.pipeline_view import replay_events
from ui.theme import (CRITICAL, GOOD, INK_2, METHOD_COLORS, METHOD_ORDER, METHOD_SHORT, MUTED, SERIES, WARN, hero,
                      kpis, method_label, section)
from ui.viz import NODE_COLORS, NODE_LABELS

CFG = {"displaylogo": False, "displayModeBar": False}


def _hex_rgba(h: str, a: float) -> str:
    h = h.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def rates_chart(df: pd.DataFrame) -> go.Figure:
    metrics = [("success", "Çalıştı"), ("valid", "Geometri geçerli"), ("approved_rate", "Critic onayı")]
    fig = go.Figure()
    for m in [m for m in METHOD_ORDER if m in df["method"].unique()]:
        sub = df[df["method"] == m]
        appr = sub["approved"].dropna()
        vals = [sub["success"].mean() * 100, sub["valid"].mean() * 100,
                (appr.astype(float).mean() * 100) if len(appr) else None]
        fig.add_bar(x=[t for _, t in metrics], y=vals, name=method_label(m), marker_color=METHOD_COLORS[m],
                    marker_cornerradius=4, customdata=[[len(sub)]] * 3,
                    hovertemplate=f"<b>{method_label(m)}</b><br>%{{x}}: %{{y:.0f}}%<br>n=%{{customdata[0]}}<extra></extra>")
    fig.update_layout(barmode="group", height=360, title="Yöntemlere göre başarı oranları",
                      yaxis=dict(range=[0, 105], ticksuffix="%"))
    return fig


def radar_chart(df: pd.DataFrame, bench: pd.DataFrame) -> go.Figure:
    axes = ["Çalıştı", "Geçerli geometri", "Hakem puanı", "Hakem onayı", "Az Groq çağrısı"]
    fig = go.Figure()
    max_calls = max(df["llm_calls"].max(), 1)
    for m in [m for m in ("baseline", "coder", "full_norag", "full") if m in df["method"].unique()]:
        sub, bs = df[df["method"] == m], bench[bench["method"] == m]
        judge = bs["judge"].dropna()
        appr = bs["approved"].dropna()
        vals = [sub["success"].mean(), sub["valid"].mean(), judge.mean() / 10 if len(judge) else 0,
                appr.astype(float).mean() if len(appr) else 0, 1 - sub["llm_calls"].mean() / max_calls]
        vals = [round(v * 100) for v in vals]
        c = METHOD_COLORS[m]
        fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=axes + axes[:1], name=method_label(m), fill="toself",
                                      line=dict(color=c, width=2), fillcolor=_hex_rgba(c, .12),
                                      hovertemplate="%{theta}: %{r}<extra>" + method_label(m) + "</extra>"))
    fig.update_layout(height=360, title="Yöntem profili (0–100)",
                      polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(range=[0, 100], gridcolor="#22253a", tickfont=dict(color=MUTED, size=9)),
                                 angularaxis=dict(gridcolor="#22253a", tickfont=dict(color=INK_2, size=11))))
    return fig


def sankey_chart(df: pd.DataFrame) -> go.Figure:
    methods = [m for m in METHOD_ORDER if m in df["method"].unique()]
    stages = ["Çalıştı", "Çöktü", "Geometri geçerli", "Geometri hatalı", "Critic onayladı", "Critic reddetti", "Critic yok"]
    labels = [method_label(m) for m in methods] + stages
    idx = {s: len(methods) + i for i, s in enumerate(stages)}
    flows: Counter = Counter()
    for _, r in df.iterrows():
        mi = methods.index(r["method"])
        if not r["success"]:
            flows[(mi, idx["Çöktü"])] += 1
            continue
        flows[(mi, idx["Çalıştı"])] += 1
        if not r["valid"]:
            flows[(idx["Çalıştı"], idx["Geometri hatalı"])] += 1
            continue
        flows[(idx["Çalıştı"], idx["Geometri geçerli"])] += 1
        tgt = "Critic yok" if r["approved"] is None or pd.isna(r["approved"]) else ("Critic onayladı" if r["approved"] else "Critic reddetti")
        flows[(idx["Geometri geçerli"], idx[tgt])] += 1
    stage_cols = {"Çalıştı": "#5b5f80", "Çöktü": CRITICAL, "Geometri geçerli": "#5b5f80", "Geometri hatalı": CRITICAL,
                  "Critic onayladı": GOOD, "Critic reddetti": WARN, "Critic yok": "#5b5f80"}
    node_cols = [METHOD_COLORS[m] for m in methods] + [stage_cols[s] for s in stages]
    src, tgt, val, lcol = [], [], [], []
    for (a, b), v in flows.items():
        src.append(a); tgt.append(b); val.append(v)
        lcol.append(_hex_rgba(node_cols[a] if a < len(methods) else node_cols[b], .28))
    fig = go.Figure(go.Sankey(
        arrangement="snap",
        node=dict(label=labels, color=node_cols, pad=18, thickness=16, line=dict(color="#07080f", width=1),
                  hovertemplate="%{label}: %{value} çalıştırma<extra></extra>"),
        link=dict(source=src, target=tgt, value=val, color=lcol,
                  hovertemplate="%{source.label} → %{target.label}: %{value}<extra></extra>")))
    fig.update_layout(height=420, title="Çalıştırmaların pipeline’daki akışı", font=dict(size=12, color=INK_2))
    return fig


def score_timeline(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    sub = df.dropna(subset=["score"]).sort_values("time")
    sub = sub.assign(n=range(1, len(sub) + 1), t=sub["time"].dt.strftime("%d.%m %H:%M"))
    for m in [m for m in METHOD_ORDER if m in sub["method"].unique()]:
        s = sub[sub["method"] == m]
        fig.add_trace(go.Scatter(
            x=s["n"], y=s["score"], mode="markers", name=method_label(m),
            marker=dict(color=METHOD_COLORS[m], size=s["attempts"].fillna(1).clip(1, 9) * 3 + 8,
                        line=dict(color="#07080f", width=2), opacity=.9),
            customdata=s[["prompt", "attempts", "t"]].values,
            hovertemplate="<b>%{customdata[0]}</b><br>critic %{y}/10<br>%{customdata[1]} deneme<br>%{customdata[2]}<extra>"
                          + method_label(m) + "</extra>"))
    fig.add_hline(y=7, line=dict(color=MUTED, dash="dot", width=1), annotation_text="onay eşiği ~7",
                  annotation_font=dict(color=MUTED, size=10))
    fig.update_layout(height=360, title="Critic puanları zaman içinde (nokta boyutu = deneme sayısı)",
                      yaxis=dict(range=[-0.5, 10.8], title="puan"), xaxis_title="puanlı çalıştırma sırası (eskiden yeniye)")
    return fig


def heatmap(bench: pd.DataFrame) -> go.Figure | None:
    b = bench.dropna(subset=["judge"])
    if b.empty:
        return None
    piv = b.pivot_table(index="prompt", columns="method", values="judge", aggfunc="mean")
    cnt = b.pivot_table(index="prompt", columns="method", values="judge", aggfunc="count")
    cols = [m for m in METHOD_ORDER if m in piv.columns]
    piv, cnt = piv[cols], cnt[cols]
    text = [[f"{v:.1f}<br><sub>n={int(n)}</sub>" if pd.notna(v) else "" for v, n in zip(rv, rn)]
            for rv, rn in zip(piv.values, cnt.fillna(0).values)]
    seq = ["#16182a", "#184f95", "#256abf", "#3987e5", "#6da7ec", "#9ec5f4"]
    fig = go.Figure(go.Heatmap(
        z=piv.values, x=[METHOD_SHORT.get(c, c) for c in cols], y=piv.index, zmin=0, zmax=10, showscale=False,
        colorscale=[[i / (len(seq) - 1), c] for i, c in enumerate(seq)], text=text, texttemplate="%{text}",
        textfont=dict(color="#fff", size=12), xgap=3, ygap=3,
        hovertemplate="%{y} · %{x}<br>ort. hakem puanı %{z:.1f}<extra></extra>"))
    fig.update_layout(height=360, title="Hakem puanı: prompt × yöntem", xaxis=dict(side="top", tickangle=0),
                      yaxis=dict(autorange="reversed"))
    return fig


def errors_chart(df: pd.DataFrame) -> go.Figure | None:
    labels, parents, values, colors = [], [], [], []
    per = defaultdict(Counter)
    for _, r in df.iterrows():
        for e in r["errors"]:
            per[r["method"]][e] += 1
    if not per:
        return None
    for m in [m for m in METHOD_ORDER if m in per]:
        labels.append(method_label(m)); parents.append(""); values.append(sum(per[m].values()))
        colors.append(METHOD_COLORS[m])
        for e, n in per[m].most_common():
            labels.append(f"{e}"); parents.append(method_label(m)); values.append(n)
            colors.append(_hex_rgba(METHOD_COLORS[m], .55))
    ids = [f"{p}/{l}" if p else l for l, p in zip(labels, parents)]
    fig = go.Figure(go.Sunburst(ids=ids, labels=labels, parents=parents, values=values, branchvalues="total",
                                marker=dict(colors=colors, line=dict(color="#07080f", width=2)),
                                hovertemplate="<b>%{label}</b><br>%{value} hata<extra></extra>",
                                insidetextfont=dict(color="#fff")))
    fig.update_layout(height=380, title="Kalan geometri hataları (yöntem → kontrol)", margin=dict(l=0, r=0, t=50, b=0))
    return fig


def calls_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for m in [m for m in METHOD_ORDER if m in df["method"].unique()]:
        s = df[df["method"] == m]
        fig.add_trace(go.Box(y=s["llm_calls"], name=METHOD_SHORT.get(m, m), marker_color=METHOD_COLORS[m], boxpoints="all",
                             jitter=.45, pointpos=0, line=dict(width=1.5), fillcolor=_hex_rgba(METHOD_COLORS[m], .15),
                             marker=dict(size=7, line=dict(color="#07080f", width=1)),
                             hovertemplate="%{y} çağrı<extra>" + method_label(m) + "</extra>"))
    fig.update_layout(height=380, title="Çalıştırma başına Groq çağrısı", showlegend=False, yaxis_title="çağrı",
                      xaxis=dict(tickangle=0))
    return fig


def node_time_chart(df: pd.DataFrame) -> tuple[go.Figure | None, bool]:
    agg: dict[str, list[float]] = defaultdict(list)
    estimated = False
    for _, r in df[df["method"].isin(["full", "full_norag", "edit"])].iterrows():
        res = data.load_result(r["path"])
        evs = replay_events(res)
        if not evs:
            continue
        estimated |= evs[0]["estimated"]
        per = defaultdict(float)
        for e in evs:
            per[e["node"]] += e["seconds"]
        for k, v in per.items():
            agg[k].append(v)
    if not agg:
        return None, False
    nodes = [n for n in NODE_LABELS if n in agg]
    means = [sum(agg[n]) / len(agg[n]) for n in nodes]
    fig = go.Figure(go.Pie(labels=[NODE_LABELS[n] for n in nodes], values=means, hole=.62, sort=False,
                           marker=dict(colors=[NODE_COLORS[n] for n in nodes], line=dict(color="#07080f", width=3)),
                           textinfo="label+percent", textposition="outside", textfont=dict(color=INK_2, size=11),
                           hovertemplate="<b>%{label}</b><br>ort. %{value:.1f} sn<extra></extra>"))
    fig.update_layout(height=380, title="Süre nereye gidiyor? (planlı çalıştırmalar, ortalama)", showlegend=False,
                      annotations=[dict(text=f"<b>{sum(means):.0f} sn</b><br><span style='font-size:11px'>ort. toplam</span>",
                                        showarrow=False, font=dict(size=20, color="#e8e9f3"))])
    return fig, estimated


def tokens_chart(df: pd.DataFrame) -> go.Figure | None:
    s = df.dropna(subset=["total_tokens"])
    s = s[s["total_tokens"] > 0].sort_values("time")
    if s.empty:
        return None
    x = [f"{p[:14]}{' ✏️' + e[:12] if isinstance(e, str) else ''}<br>{t:%d.%m %H:%M}" for p, e, t in
         zip(s["prompt"], s["edit_request"], s["time"])]
    fig = go.Figure()
    fig.add_bar(x=x, y=s["prompt_tokens"], name="prompt token", marker_color=SERIES[0], marker_cornerradius=4)
    fig.add_bar(x=x, y=s["completion_tokens"], name="completion token", marker_color=SERIES[1], marker_cornerradius=4)
    fig.update_layout(barmode="stack", height=340, title="Groq token kullanımı (ölçülen çalıştırmalar)", yaxis_title="token")
    return fig


def page() -> None:
    hero("Analiz · geliştirme sırasındaki tüm çalıştırmalar", "Ajanlar ne kadar iyi?",
         "Yöntemleri, hata türlerini, critic puanlarını ve Groq maliyetini karşılaştır. Her grafik kayıtlı "
         "result.json dosyalarından anlık hesaplanır.")
    runs = pd.DataFrame(data.load_runs())
    bench = pd.DataFrame(data.load_benchmarks())
    if runs.empty:
        st.info("Henüz çalıştırma yok.")
        return
    c1, c2 = st.columns([2, 2])
    methods = [m for m in METHOD_ORDER if m in runs["method"].unique()]
    pick_m = c1.multiselect("Yöntem", methods, default=methods, format_func=method_label, key="an_methods")
    prompts = sorted(runs["prompt"].unique(), key=lambda p: -int((runs["prompt"] == p).sum()))
    pick_p = c2.multiselect("Prompt", prompts, default=[], placeholder="hepsi", key="an_prompts")
    df = runs[runs["method"].isin(pick_m)]
    bf = bench[bench["method"].isin(pick_m)] if not bench.empty else bench
    if pick_p:
        df = df[df["prompt"].isin(pick_p)]
        bf = bf[bf["prompt"].isin(pick_p)] if not bf.empty else bf
    if df.empty:
        st.info("Seçime uyan çalıştırma yok.")
        return

    scored = df["score"].dropna()
    kpis([
        {"label": "Çalıştırma", "value": int(len(df)), "sub": f"{df['prompt'].nunique()} farklı prompt",
         "glow": "rgba(167,139,250,.30)"},
        {"label": "Geçerli geometri", "value": int(round(df["valid"].mean() * 100)), "suffix": "%",
         "sub": f"{int(df['valid'].sum())} / {len(df)}", "glow": "rgba(12,163,12,.30)"},
        {"label": "Ort. critic puanı", "value": f"{scored.mean():.1f}" if len(scored) else "—", "suffix": "/10" if len(scored) else "",
         "sub": f"{len(scored)} puanlı çalıştırma", "glow": "rgba(250,178,25,.25)"},
        {"label": "Groq çağrısı", "value": int(df["llm_calls"].sum()), "sub": f"ort. {df['llm_calls'].mean():.1f} / çalıştırma",
         "glow": "rgba(34,211,238,.28)"},
        {"label": "Benchmark satırı", "value": int(len(bf)), "sub": f"{bf['bench'].nunique() if not bf.empty else 0} compare.py turu",
         "glow": "rgba(244,114,182,.25)"},
    ])
    st.caption("ℹ️ Geliştirme sürecindeki çalıştırmalar (prompt başına n küçük, rastgelelik var); final benchmark değil.")

    section("Yöntem karşılaştırması", "methods")
    a, b = st.columns([1.35, 1], gap="medium")
    a.plotly_chart(rates_chart(df), use_container_width=True, config=CFG)
    b.plotly_chart(radar_chart(df, bf if not bf.empty else pd.DataFrame(columns=["method", "judge", "approved"])),
                   use_container_width=True, config=CFG)

    section("Akış", "sankey")
    st.plotly_chart(sankey_chart(df), use_container_width=True, config=CFG)

    section("Görsel kalite", "critic & judge")
    a, b = st.columns([1.35, 1], gap="medium")
    a.plotly_chart(score_timeline(df), use_container_width=True, config=CFG)
    hm = heatmap(bf) if not bf.empty else None
    if hm:
        b.plotly_chart(hm, use_container_width=True, config=CFG)
    else:
        b.info("Hakem puanlı benchmark satırı yok.")

    section("Hatalar ve maliyet", "errors · groq")
    a, b = st.columns(2, gap="medium")
    ec = errors_chart(df)
    if ec:
        a.plotly_chart(ec, use_container_width=True, config=CFG)
    else:
        a.success("Seçimde kalan geometri hatası yok 🎉")
    b.plotly_chart(calls_chart(df), use_container_width=True, config=CFG)

    section("Zaman ve token", "timings")
    a, b = st.columns([1, 1.3], gap="medium")
    fig, est = node_time_chart(df)
    if fig:
        a.plotly_chart(fig, use_container_width=True, config=CFG)
        if est:
            a.caption("Eski çalıştırmalarda LLM adım süreleri tahmini; Blender süreleri gerçek.")
    tc = tokens_chart(df)
    if tc:
        b.plotly_chart(tc, use_container_width=True, config=CFG)
    else:
        b.info("Token sayısı kaydedilmiş çalıştırma yok (yeni çalıştırmalar kaydediyor).")

    with st.expander("📋 Tablo görünümü"):
        show = df[["time", "prompt", "method", "success", "valid", "score", "attempts", "llm_calls", "id"]].copy()
        show["method"] = show["method"].map(method_label)
        st.dataframe(show, use_container_width=True, hide_index=True,
                     column_config={"score": st.column_config.ProgressColumn("critic", min_value=0, max_value=10, format="%d"),
                                    "time": st.column_config.DatetimeColumn("zaman", format="DD.MM HH:mm")})
