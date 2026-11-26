"""Driving the live pipeline view: replays of saved runs (Demo, no Groq) and real runs in a worker thread."""

from __future__ import annotations

import queue
import threading
import time
import traceback

import streamlit as st

from ui.pipeline_view import (PipeState, feed_html, film_html, final_label, live_info, replay_events,
                              stats_html, svg)


class Panel:
    """Placeholders of one live view (graph on top, feed + stats + film strip below)."""

    def __init__(self, compact: bool = False):
        self.pipe = st.empty()
        left, right = st.columns([1.15, 1], gap="large")
        with left:
            st.markdown("##### 📡 Olay akışı")
            self.feed = st.empty()
        with right:
            st.markdown("##### 📊 Canlı durum")
            self.stats = st.empty()
            st.markdown("##### 🎞️ Denemeler")
            self.film = st.empty()

    def draw(self, ps: PipeState, graph: bool = True) -> None:
        if graph:
            self.pipe.markdown(svg(ps), unsafe_allow_html=True)
            self.feed.markdown(feed_html(ps), unsafe_allow_html=True)
            self.film.markdown(film_html(ps) or '<div class="ba-muted">Her denemenin render’ı burada belirecek.</div>',
                               unsafe_allow_html=True)
        self.stats.markdown(stats_html(ps), unsafe_allow_html=True)


def replay(result: dict, panel: Panel, speed: float = 1.0) -> PipeState:
    """Play a saved run on the live view. Durations are real when the run has timings, else estimated."""
    events = replay_events(result)
    ps = PipeState(replay=True, mode="edit" if result.get("method") == "edit" else
                   ("coder" if not result.get("plan") else "full"))
    ps.est_total = sum(e["seconds"] for e in events) or 1
    panel.draw(ps)
    for ev in events:
        ps.start(ev["node"], ev.get("view"))
        panel.draw(ps)
        wall = min(max(ev["seconds"] / speed, 0.35), 2.4)
        steps = max(1, int(wall / 0.12))
        for _ in range(steps):
            time.sleep(wall / steps)
            ps.sim_t += ev["seconds"] / steps
            panel.draw(ps, graph=False)
        ps.end(ev["node"], ev["info"], ev["seconds"], ev["groq"])
        panel.draw(ps)
    ok, label = final_label(result)
    ps.finish(ok, label)
    panel.draw(ps)
    return ps


# ---------- real runs ----------

def start_job(kind: str, **kwargs) -> None:
    """kind 'pipeline' -> run_pipeline(**kwargs); kind 'edit' -> edit.run_edit(**kwargs). Uses Groq!"""
    q: queue.Queue = queue.Queue()

    def work():
        try:
            if kind == "edit":
                from edit import run_edit
                r = run_edit(on_event=q.put, **kwargs)
            else:
                from blendagent.agents.pipeline import run_pipeline
                from blendagent.llm import reset_usage
                reset_usage()
                r = run_pipeline(on_event=q.put, **kwargs)
            q.put({"phase": "done", "result": r})
        except Exception as e:  # noqa: BLE001 - shown in the UI
            q.put({"phase": "crash", "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()})

    th = threading.Thread(target=work, daemon=True)
    ps = PipeState(mode="edit" if kind == "edit" else ("full" if kwargs.get("use_planner", True) else "coder"))
    ps.est_total = 40.0
    st.session_state["job"] = {"thread": th, "queue": q, "state": ps, "kind": kind, "result": None, "error": None,
                               "kwargs": {k: v for k, v in kwargs.items() if k != "initial_plan"}}
    th.start()


def follow_job(panel: Panel) -> dict | None:
    """Consume the running job's events until it ends. Returns the job dict."""
    job = st.session_state.get("job")
    if not job:
        return None
    ps: PipeState = job["state"]
    panel.draw(ps)
    last_draw = 0.0
    while job["result"] is None and job["error"] is None:
        changed = False
        try:
            while True:
                ev = job["queue"].get_nowait()
                ph = ev.get("phase")
                if ph == "start":
                    ps.start(ev["node"], ev.get("view"))
                elif ph == "end":
                    ps.end(ev["node"], live_info(ev["node"], ev.get("update") or {}), ev.get("seconds", 0), ev.get("groq"))
                    ps.est_total = max(ps.est_total, ps.elapsed() + 10)
                elif ph == "error":
                    ps.feed.append({"icon": "💥", "title": f"{ev['node']} hata verdi", "det": ev.get("error", ""),
                                    "t": ps.elapsed(), "kind": "bad", "dt": 0, "groq": 0})
                elif ph == "done":
                    job["result"] = ev["result"]
                    ok, label = final_label(ev["result"])
                    ps.finish(ok, label)
                elif ph == "crash":
                    job["error"] = ev["error"]
                    ps.finish(False, ev["error"][:80])
                changed = True
        except queue.Empty:
            pass
        if changed:
            panel.draw(ps)
        elif time.time() - last_draw > 0.3:
            panel.draw(ps, graph=False)
            last_draw = time.time()
        time.sleep(0.12)
    panel.draw(ps)
    return job
