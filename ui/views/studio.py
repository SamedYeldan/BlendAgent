"""Studio: type a prompt, watch the agents work live, inspect the result."""

from __future__ import annotations

import difflib

import streamlit as st

from ui import data
from ui.pipeline_view import PipeState, final_label, replay_events, svg
from ui.run_detail import render as render_detail
from ui.runner import Panel, follow_job, replay, start_job
from ui.theme import chip, empty, hero, method_label, section

QUICK = ["a mug", "a vase", "a chair", "a table", "a bookshelf with books", "a lion"]
REPLAYABLE = ("full", "full_norag", "coder", "edit")


def replayable_runs() -> list[dict]:
    return [r for r in data.load_runs() if r["method"] in REPLAYABLE]


def best_match(prompt: str, runs: list[dict]) -> tuple[dict | None, float]:
    best, best_key = None, (-1.0, -1.0)
    for r in runs:
        ratio = difflib.SequenceMatcher(None, prompt.lower().strip(), r["prompt"].lower()).ratio()
        key = (round(ratio, 2), (r["score"] or 0) + (5 if r["valid"] else 0) + (1 if r["method"] == "full" else 0))
        if key > best_key:
            best, best_key = r, key
    return best, best_key[0]


def run_option(r: dict) -> str:
    score = f"{r['score']}/10" if r["score"] is not None else "—"
    req = f" ✏️ “{r['edit_request']}”" if r["edit_request"] else ""
    return f"{r['prompt']}{req} · {method_label(r['method'])} · critic {score} · {r['time']:%d.%m %H:%M}"


def static_state(result: dict) -> PipeState:
    ps = PipeState(replay=True, mode="edit" if result.get("method") == "edit" else
                   ("coder" if not result.get("plan") else "full"))
    for ev in replay_events(result):
        ps.start(ev["node"], ev.get("view"))
        ps.sim_t += ev["seconds"]
        ps.end(ev["node"], ev["info"], ev["seconds"], ev["groq"])
    ok, label = final_label(result)
    ps.finish(ok, label)
    ps.changed = None
    return ps


@st.dialog("⚠️ Groq kullanımı onayı", width="large")
def confirm_run(kwargs: dict, estimate: str) -> None:
    st.markdown(f"Bu işlem **gerçek bir çalıştırma**: Groq (ve critic için Gemini) API’sini kullanır.\n\n"
                f"**Prompt:** `{kwargs['prompt']}`  \n**Tahmini Groq çağrısı:** {estimate}")
    st.caption("Groq ücretsiz kotası küçük; emin değilsen Demo modunda kayıtlı çalışmaları oynat.")
    ok = st.checkbox("Groq kotasından harcanacağını biliyorum")
    if st.button("Evet, çalıştır", type="primary", disabled=not ok, use_container_width=True):
        start_job("pipeline", **kwargs)
        st.session_state.view_run = None
        st.rerun()


def _how_it_works() -> None:
    section("Ajanlar nasıl çalışıyor?", "pipeline")
    st.markdown(svg(PipeState()), unsafe_allow_html=True)
    cards = [
        ("📚", "RAG", "Test edilmiş 79 Blender örneği içinden en benzer olanları bulur (lokal embedding)."),
        ("🧠", "Planner", "gpt-oss-120b nesneyi boyutlu, konumlu parçalara ayıran bir JSON plan çıkarır."),
        ("⚙️", "Compiler", "Plan LLM’siz, deterministik olarak bpy koduna derlenir."),
        ("📐", "Validator", "Yüzme, zemin, çakışma, boyut ve plan uyumunu kurallarla kontrol eder."),
        ("🛠️", "ReAct Coder", "Hata varsa araç kullanan Coder düzeltir; aynı hata tekrarlarsa 120B’ye yükselir."),
        ("👁️", "Critic", "Gemini 4 render’a bakıp puan verir; reddederse Planner planı yeniden düzenler."),
    ]
    cols = st.columns(3)
    for i, (ic, t, d) in enumerate(cards):
        cols[i % 3].markdown(f'<div class="ba-card" style="animation-delay:{i * 80}ms; margin-bottom:.8rem">'
                             f'<h4>{ic} {t}</h4><div class="ba-muted">{d}</div></div>', unsafe_allow_html=True)


def page() -> None:
    demo = st.session_state.get("demo", True)
    hero("BlendAgent Studio · çok ajanlı metinden-3D",
         "Metni yaz, ajanlar inşa etsin.",
         "Planner parçaları planlar, Compiler kodu üretir, Blender çalıştırır, Validator ölçer, Critic bakar. "
         "Hepsini canlı izle, sonucu 3D olarak döndür, sonra sohbetle düzenle.")

    runs = replayable_runs()
    with st.container(border=True):
        c1, c2 = st.columns([6, 1.2], vertical_alignment="bottom")
        prompt = c1.text_input("Ne üretelim?", key="prompt", placeholder="ör. a ceramic vase, a wooden stool…")
        go_ = c2.button("✨ Üret" if not demo else "▶ Oynat", type="primary", use_container_width=True)
        st.pills("Hızlı örnekler", QUICK, key="quick", label_visibility="collapsed",
                 on_change=lambda: st.session_state.update(prompt=st.session_state.quick or st.session_state.prompt))
        if demo:
            ids = [r["id"] for r in runs]
            if prompt:
                m, ratio = best_match(prompt, runs)
                if m and ratio >= 0.5 and st.session_state.get("_last_prompt") != prompt:
                    st.session_state.replay_pick = m["id"]
            st.session_state["_last_prompt"] = prompt
            st.selectbox("Demo modu: oynatılacak kayıtlı çalışma (Groq kullanılmaz)", ids, key="replay_pick",
                         format_func=lambda i: run_option(next(r for r in runs if r["id"] == i)))
        else:
            with st.expander("⚙️ Ayarlar", expanded=False):
                a, b, c = st.columns(3)
                method = a.radio("Yöntem", ["full", "full_norag", "coder"], format_func=method_label, key="opt_method")
                planner = b.selectbox("Planner modeli", ["openai/gpt-oss-120b", "openai/gpt-oss-20b"], key="opt_planner")
                critic = b.toggle("Görsel critic (Gemini)", value=True, key="opt_critic")
                attempts = c.slider("En fazla kod denemesi", 1, 6, 4, key="opt_attempts")
                rounds = c.slider("En fazla critic turu", 0, 3, 2, key="opt_rounds")

    if go_:
        if demo:
            st.session_state.replay_target = st.session_state.get("replay_pick")
            st.session_state.view_run = None
        elif not prompt.strip():
            st.toast("Önce bir prompt yaz ✍️")
        else:
            from blendagent.llm import DEV_MODEL
            planned = method != "coder"
            kwargs = dict(prompt=prompt.strip(), model=DEV_MODEL, use_planner=planned, use_critic=critic and planned,
                          use_rag=method == "full", planner_model=planner, max_code_attempts=attempts,
                          max_critic_rounds=rounds, method=method)
            est = ("en az 1 (Planner); hata çıkarsa ReAct adım başına +1 (en çok 6), critic reddederse replan +1 "
                   f"(en çok {rounds}). Tipik: 1–4." if planned else f"1–{attempts} (Coder her denemede 1).")
            confirm_run(kwargs, est)

    job = st.session_state.get("job")
    target = st.session_state.get("replay_target")
    if target:
        run = data.run_by_id(target)
        if run:
            result = data.load_result(run["path"])
            section(f"Canlı pipeline · “{run['prompt']}”", "demo replay · groq yok")
            if run["edit_request"]:
                st.markdown(chip(f"✏️ düzenleme: “{run['edit_request']}”", "violet"), unsafe_allow_html=True)
            replay(result, Panel(), speed=st.session_state.get("speed", 1.5))
            st.session_state.replay_target = None
            st.session_state.view_run = target
            if run["valid"] and run["approved"] in (True, None):
                st.balloons()
    elif job:
        section(f"Canlı pipeline · “{job['kwargs'].get('prompt', '')}”", "gerçek çalıştırma")
        follow_job(Panel())
        if job["result"]:
            data.load_runs.clear()
            st.session_state.view_run = str(job["result"]["out_dir"]).replace("\\", "/").split("/")[-1]
            st.session_state.job = None
        elif job["error"]:
            st.error(f"Çalıştırma hata verdi: {job['error']}")
            with st.expander("Ayrıntı"):
                st.code(job.get("trace") or job["error"])
            st.session_state.job = None
    elif st.session_state.get("view_run"):
        run = data.run_by_id(st.session_state.view_run)
        if run:
            result = data.load_result(run["path"])
            section(f"Pipeline · “{run['prompt']}”", run["id"])
            st.markdown(svg(static_state(result)), unsafe_allow_html=True)

    view = st.session_state.get("view_run")
    if view and not st.session_state.get("replay_target"):
        run = data.run_by_id(view)
        if run:
            section("Sonuç", "asset")
            render_detail(data.load_result(run["path"]), key=f"studio_{view}")
            c1, c2, _ = st.columns([1.3, 1.3, 4])
            if run["has_plan"] and c1.button("✏️ Bu nesneyi düzenle", use_container_width=True):
                st.session_state.edit_goto = run["id"]
                st.switch_page(st.session_state["pages"]["edit"])
            if c2.button("✖ Kapat", use_container_width=True):
                st.session_state.view_run = None
                st.rerun()
    elif not target and not job:
        _how_it_works()
        if not runs:
            empty("🫙", "Henüz kayıtlı çalışma yok.")
