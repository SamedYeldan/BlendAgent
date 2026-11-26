"""Live agent-pipeline view: an animated SVG graph, an event feed, live stats and an attempt film strip.

The same view is driven by two sources:
  - a real run: run_pipeline(on_event=...) events coming from a worker thread
  - a replay of a saved result.json (Demo mode, no Groq): events rebuilt from its history
"""

from __future__ import annotations

import html
import time
from dataclasses import dataclass, field

from ui.data import attempt_info, img_uri

# ---------- layout ----------
W, H = 132, 74
NODES = {  # id: (x, y, icon, title, subtitle)
    "rag": (80, 120, "📚", "RAG", "ChromaDB · MiniLM"),
    "planner": (240, 120, "🧠", "Planner", "gpt-oss-120b"),
    "compiler": (400, 120, "⚙️", "Compiler", "deterministik"),
    "blender": (560, 120, "🟧", "Blender", "5.2 · headless"),
    "validator": (720, 120, "📐", "Validator", "kural tabanlı"),
    "critic": (880, 120, "👁️", "Critic", "Gemini Flash"),
    "asset": (1035, 120, "💎", "Asset", ".blend + render"),
    "coder": (400, 268, "💻", "Coder", "gpt-oss-20b"),
    "react": (720, 268, "🛠️", "ReAct Coder", "20B → 120B"),
}
EDGES = {  # (from, to): (svg path, label, label x, label y, loop?)
    ("rag", "planner"): ("M146 120 L174 120", "", 0, 0, False),
    ("planner", "compiler"): ("M306 120 L334 120", "", 0, 0, False),
    ("compiler", "blender"): ("M466 120 L494 120", "", 0, 0, False),
    ("blender", "validator"): ("M626 120 L654 120", "", 0, 0, False),
    ("validator", "critic"): ("M786 120 L814 120", "", 0, 0, False),
    ("critic", "asset"): ("M946 120 L969 120", "", 0, 0, False),
    ("critic", "planner"): ("M880 83 C880 14, 240 14, 240 83", "replan · critic reddetti", 560, 26, True),
    ("validator", "asset"): ("M745 83 C790 46, 990 46, 1030 83", "critic kapalı", 905, 50, True),
    ("validator", "react"): ("M720 157 L720 231", "hata → onar", 726, 200, True),
    ("react", "critic"): ("M786 268 C860 268, 880 225, 880 157", "onarıldı", 858, 262, True),
    ("react", "blender"): ("M654 262 C600 262, 560 215, 560 157", "run_code", 572, 238, True),
    ("validator", "coder"): ("M690 157 C650 318, 500 318, 466 282", "hata → yeniden yaz", 560, 314, True),
    ("coder", "blender"): ("M466 254 C520 254, 545 205, 545 157", "", 0, 0, True),
    ("planner", "coder"): ("M240 157 C240 235, 290 268, 334 268", "", 0, 0, True),
}


def view_node(graph_node: str, prev_graph_node: str | None) -> str:
    return {"retrieve": "rag", "plan": "planner", "edit": "planner", "replan": "planner",
            "execute": "blender", "validate": "validator", "react": "react", "critic": "critic"}.get(
        graph_node, "compiler" if prev_graph_node in ("plan", "edit", "replan") else "coder")


# ---------- state ----------
@dataclass
class PipeState:
    title: str = ""
    mode: str = "full"                 # full / edit / coder
    nodes: dict = field(default_factory=lambda: {k: {"status": "idle", "count": 0, "seconds": 0.0, "detail": ""}
                                                 for k in NODES})
    lit: set = field(default_factory=set)
    hot: tuple | None = None
    prev_view: str | None = None
    prev_graph: str | None = None
    changed: str | None = None
    feed: list = field(default_factory=list)
    shots: list = field(default_factory=list)
    t0: float = field(default_factory=time.time)
    sim_t: float = 0.0                 # replay clock (simulated seconds)
    replay: bool = False
    groq_calls: int = 0
    tokens: int = 0
    attempt: int = 0
    score: int | None = None
    done: bool = False
    ok: bool | None = None
    est_total: float = 0.0
    end_t: float | None = None

    def elapsed(self) -> float:
        if self.replay:
            return self.sim_t
        return (self.end_t or time.time()) - self.t0

    # ----- events -----
    def start(self, node: str, view: str | None = None) -> None:
        v = view or view_node(node, self.prev_graph)
        self._view = v
        n = self.nodes[v]
        n["status"], n["count"] = "active", n["count"] + 1
        if self.prev_view and (self.prev_view, v) in EDGES:
            self.lit.add((self.prev_view, v))
            self.hot = (self.prev_view, v)
        else:
            self.hot = None
        if node == "edit":
            self.nodes["planner"]["detail"] = "düzenleme planlanıyor"
        self.prev_view, self.changed = v, v

    def end(self, node: str, info: dict, seconds: float, groq: dict | None = None) -> None:
        v = getattr(self, "_view", None) or view_node(node, self.prev_graph)
        n = self.nodes[v]
        n["seconds"] += seconds
        groq = groq or {}
        self.groq_calls += groq.get("calls", 0)
        self.tokens += groq.get("total_tokens", 0)
        status, icon, title, det, kind = "done", "✓", node, "", "good"
        if node == "retrieve":
            hits = info.get("hits") or []
            det = ", ".join(f"{h[0]} ({h[1]:.2f})" for h in hits[:2]) or "uygun örnek yok"
            if info.get("subject"):
                det = f"anlam: {info['subject'].get('english_name')} · " + det
            icon, title, n["detail"] = "📚", "RAG benzer örnek buldu", (hits[0][0][:16] if hits else "boş")
            kind = "good" if hits else "warn"
        elif node in ("plan", "replan"):
            parts = info.get("parts", 0)
            icon = "🧠" if node == "plan" else "🔁"
            title = "Planner parça planı çıkardı" if node == "plan" else "Planner planı düzeltti"
            probs = info.get("plan_problems") or []
            det = f"{parts} parça" + (f" · {len(probs)} öz-kontrol uyarısı düzeltildi" if probs else "")
            n["detail"] = f"{parts} parça"
            kind = "good" if node == "plan" else "warn"
        elif node == "edit":
            ops = info.get("ops") or []
            icon, title = "✏️", f"Planner düzenledi: “{info.get('request', '')}”"
            det = " · ".join(_op_text(o) for o in ops) or "plan yeniden yazıldı"
            n["detail"] = f"{len(ops)} işlem" if ops else "yeniden yazım"
        elif node == "write_code":
            self.attempt = info.get("attempt") or self.attempt + 1
            if info.get("step") == "compile":
                icon, title, det = "⚙️", "Plan koda derlendi", f"LLM çağrısı yok · deneme #{self.attempt}"
                n["detail"] = f"deneme #{self.attempt}"
            else:
                esc = info.get("step") == "escalate"
                icon = "⚡" if esc else "💻"
                title = "Coder 120B'ye yükseltildi" if esc else "Coder kodu yeniden yazdı"
                det = f"{str(info.get('model') or 'gpt-oss-20b').replace('openai/', '')} · deneme #{self.attempt}"
                n["detail"] = f"deneme #{self.attempt}"
                kind = "warn" if esc else "good"
        elif node == "execute":
            ok = info.get("executed", True)
            status = "done" if ok else "fail"
            icon, kind = ("🟧", "good") if ok else ("💥", "bad")
            title = "Blender betiği çalıştırdı" if ok else "Blender hata verdi"
            err = (info.get("error") or [""])
            det = f"{seconds:.1f} sn · 4 açıdan render" if ok else (err[-1] if isinstance(err, list) else str(err))[:120]
            n["detail"] = f"{seconds:.1f} sn" if ok else "çöktü"
        elif node == "validate":
            ok = info.get("valid") and info.get("executed", True)
            issues = info.get("issues") or []
            status, kind = ("done", "good") if ok else ("fail", "bad")
            icon, title = ("📐", "Geometri kontrolü geçti") if ok else ("❌", "Geometri kontrolü başarısız")
            det = "yüzme, zemin, çakışma, boyut, plan uyumu ✓" if ok else ", ".join(dict.fromkeys(issues)) or "çalışmadı"
            n["detail"] = "✓ geçti" if ok else (issues[0] if issues else "hata")
            self._shot(info, ok, f"#{info.get('attempt', self.attempt)}")
        elif node == "react":
            fixed = info.get("fixed")
            status, kind = ("done", "good") if fixed else ("fail", "bad")
            trace = info.get("trace") or []
            icon = "🛠️"
            title = f"ReAct Coder {'onardı' if fixed else 'onaramadı'} ({info.get('steps', len(trace))} adım)"
            det = " → ".join(f"{t.get('tool')}" for t in trace[:6])
            n["detail"] = f"{info.get('steps', len(trace))} adım"
            self.attempt = info.get("attempt") or self.attempt
            self.lit.add(("react", "blender"))
            self._shot(info, bool(fixed), f"ReAct #{self.attempt}")
        elif node == "critic":
            if info.get("skipped") or info.get("score") is None:
                status, kind, icon, title, det = "warn", "warn", "👁️", "Critic atlandı", str(info.get("skipped") or "Gemini yanıt vermedi")
                n["detail"] = "atlandı"
            else:
                self.score = info.get("score")
                ok = info.get("approved")
                status, kind = ("done", "good") if ok else ("warn", "warn")
                icon = "👁️"
                title = f"Critic {'onayladı' if ok else 'reddetti'} · {self.score}/10"
                det = (info.get("issues") or ["görsel olarak doğru"])[0][:140]
                if info.get("identified_as"):
                    det = f"gördüğü: {info['identified_as']} · " + det
                n["detail"] = f"{self.score}/10 {'✓' if ok else '✗'}"
        n["status"] = status
        self.prev_graph, self.changed = node, v
        self.feed.append({"icon": icon, "title": title, "det": det, "t": self.elapsed(), "kind": kind,
                          "dt": seconds, "groq": groq.get("calls", 0)})

    def _shot(self, info: dict, ok: bool, label: str) -> None:
        a = attempt_info(info.get("out_dir"))
        r = (a.get("renders") or {}).get("iso")
        if r:
            self.shots.append({"uri": img_uri(r, 220), "label": label, "ok": ok})

    def finish(self, ok: bool, label: str = "") -> None:
        self.done, self.ok, self.end_t = True, ok, time.time()
        if self.prev_view and (self.prev_view, "asset") in EDGES:
            self.lit.add((self.prev_view, "asset"))
        self.hot = None
        a = self.nodes["asset"]
        a["status"], a["count"] = ("done" if ok else "fail"), 1
        a["detail"] = label or ("hazır" if ok else "başarısız")
        self.changed = "asset"
        self.feed.append({"icon": "🏁" if ok else "⚠️", "title": "Asset hazır" if ok else "Pipeline bitti (sorunlu)",
                          "det": label, "t": self.elapsed(), "kind": "good" if ok else "bad", "dt": 0, "groq": 0})


def _op_text(o: dict) -> str:
    parts = ", ".join(o.get("parts") or [])
    if o.get("op") == "scale":
        f = o.get("factor")
        return f"scale {parts} ×{tuple(f) if isinstance(f, list) else f}" + (f" · {o['anchor']}" if o.get("anchor") else "")
    if o.get("op") == "move":
        return f"move {parts} {o.get('offset') or o.get('to')}"
    if o.get("op") == "set":
        return f"set {parts} {o.get('field', '')}"
    return o.get("op", "?")


# ---------- rendering ----------
def _esc(s) -> str:
    return html.escape(str(s))


def svg(state: PipeState) -> str:
    out = ['<div class="ba-pipe"><svg viewBox="0 0 1110 330" xmlns="http://www.w3.org/2000/svg">',
           '<defs><linearGradient id="gEdge" x1="0" x2="1"><stop offset="0" stop-color="#a78bfa"/>'
           '<stop offset="1" stop-color="#22d3ee"/></linearGradient>'
           '<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3" result="b"/>'
           '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
           '<marker id="mA" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
           '<path d="M0,0 L10,5 L0,10 z" fill="#3a3d58"/></marker>'
           '<marker id="mL" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
           '<path d="M0,0 L10,5 L0,10 z" fill="#7dd3fc"/></marker></defs>']
    for key, (d, label, lx, ly, loop) in EDGES.items():
        cls = "edge" + (" loop" if loop else "")
        if key == state.hot:
            cls += " hot"
        elif key in state.lit:
            cls += " lit"
        marker = "mL" if key in state.lit or key == state.hot else "mA"
        both = ' marker-start="url(#mL)"' if key == ("react", "blender") and key in state.lit else ""
        out.append(f'<path class="{cls}" d="{d}" marker-end="url(#{marker})"{both}/>')
        if label:
            out.append(f'<text class="t-edge" x="{lx}" y="{ly}" text-anchor="middle">{_esc(label)}</text>')
    for k, (x, y, icon, title, sub) in NODES.items():
        n = state.nodes[k]
        if state.mode == "edit" and k == "planner":
            sub = "gpt-oss-120b · edit"
        st_ = n["status"]
        pop = " pop" if state.changed == k else ""
        detail = n["detail"]
        if n["seconds"] >= 0.05 and k not in ("asset",):
            detail = (detail + " · " if detail else "") + f"{n['seconds']:.1f}s"
        out.append(f'<g class="node {st_}" transform="translate({x - W / 2},{y - H / 2})"><g class="inner{pop}">')
        out.append(f'<rect class="ring" width="{W}" height="{H}" rx="16"/>')
        out.append(f'<rect class="box" width="{W}" height="{H}" rx="16"/>')
        out.append(f'<text x="12" y="27" class="icon">{icon}</text>')
        out.append(f'<text x="38" y="26" class="t-title">{_esc(title)}</text>')
        out.append(f'<text x="12" y="45" class="t-sub">{_esc(sub)}</text>')
        out.append(f'<text x="12" y="63" class="t-detail">{_esc(detail[:24])}</text>')
        if st_ == "active":
            out.append(f'<circle class="spin" cx="{W - 16}" cy="16" r="8"/>')
        elif st_ in ("done", "fail", "warn"):
            col = {"done": "#0ca30c", "fail": "#d03b3b", "warn": "#fab219"}[st_]
            sym = {"done": "✓", "fail": "✕", "warn": "!"}[st_]
            out.append(f'<circle cx="{W - 16}" cy="16" r="9" fill="{col}"/>'
                       f'<text x="{W - 16}" y="20" text-anchor="middle" class="badge" fill="{"#111" if st_ == "warn" else "#fff"}">{sym}</text>')
        if n["count"] > 1:
            out.append(f'<rect x="{W - 46}" y="7" width="22" height="17" rx="8" fill="#2a2d48"/>'
                       f'<text x="{W - 35}" y="19.5" text-anchor="middle" class="badge" fill="#c4b5fd">×{n["count"]}</text>')
        out.append("</g></g>")
    out.append("</svg></div>")
    return "".join(out)


def feed_html(state: PipeState, newest_first: bool = True) -> str:
    items = list(enumerate(state.feed))
    if newest_first:
        items = items[::-1]
    rows = []
    last = len(state.feed) - 1
    for i, e in items:
        groq = f" · {e['groq']} Groq" if e.get("groq") else ""
        rows.append(f'<div class="ba-ev {e["kind"]}{" new" if i == last else ""}"><div class="ic">{e["icon"]}</div>'
                    f'<div><div class="ttl">{_esc(e["title"])}</div><div class="det">{_esc(e["det"])}</div></div>'
                    f'<div class="tm">{e["t"]:5.1f}s{groq}</div></div>')
    if not rows:
        rows.append('<div class="ba-muted">Olaylar burada akacak…</div>')
    return '<div class="ba-feed">' + "".join(rows) + "</div>"


def stats_html(state: PipeState) -> str:
    score = f"{state.score}/10" if state.score is not None else "—"
    pct = 100 if state.done else min(95, 100 * state.elapsed() / state.est_total) if state.est_total else 0
    status = ("✅ Tamamlandı" if state.ok else "⚠️ Sorunlu bitti") if state.done else "⏳ Çalışıyor"
    return (f'<div class="ba-live"><div class="c"><div class="l">Süre</div><div class="v">{state.elapsed():.1f}s</div></div>'
            f'<div class="c"><div class="l">Groq çağrısı</div><div class="v">{state.groq_calls}</div></div>'
            f'<div class="c"><div class="l">Deneme</div><div class="v">{state.attempt or "—"}</div></div>'
            f'<div class="c"><div class="l">Critic</div><div class="v">{score}</div></div></div>'
            f'<div class="ba-progress"><div style="width:{pct:.0f}%"></div></div>'
            f'<div class="ba-muted">{status}{" · " + str(state.tokens) + " token" if state.tokens else ""}</div>')


def film_html(state: PipeState) -> str:
    if not state.shots:
        return ""
    cells = []
    for i, s in enumerate(state.shots):
        badge = '<span class="ba-chip good">✓</span>' if s["ok"] else '<span class="ba-chip bad">✕</span>'
        cells.append(f'<div class="ba-shot" style="animation-delay:{i * 60}ms"><div class="st">{badge}</div>'
                     f'<img src="{s["uri"]}"/><div class="cap"><span>{_esc(s["label"])}</span></div></div>')
    return '<div class="ba-film">' + "".join(cells) + "</div>"


# ---------- replay of saved runs ----------
EST = {"retrieve": 0.6, "plan": 6.0, "edit": 3.0, "replan": 5.0, "compile": 0.1, "llm": 8.0,
       "validate": 0.05, "critic": 6.0}


def replay_events(result: dict) -> list[dict]:
    """Rebuild the node sequence of a saved run from its history: [{node, info, seconds, groq, estimated}]."""
    seq: list[tuple[str, dict]] = []
    for h in result.get("history") or []:
        s = h.get("step")
        if s == "retrieve" or s in ("plan", "edit", "replan", "react", "critic"):
            seq.append((s, h))
        elif s in ("compile", "escalate"):
            seq.append(("write_code", h))
        elif s == "code":
            if not seq or seq[-1][0] != "write_code":
                seq.append(("write_code", {"step": "llm", "attempt": h.get("attempt"), "model": result.get("model")}))
            seq.append(("execute", h))
            seq.append(("validate", h))
    timings = result.get("timings") or []
    exact = len(timings) == len(seq) and all(t["node"] == n for t, (n, _) in zip(timings, seq))
    events = []
    for i, (node, info) in enumerate(seq):
        if exact:
            secs, groq = timings[i]["seconds"], timings[i]["groq"]
        else:   # old runs: no timings saved -> estimated seconds, Groq calls counted from the history
            calls = {"plan": 1, "edit": 1, "replan": 1, "react": info.get("steps") or 1}.get(node, 0)
            if node == "write_code" and info.get("step") != "compile":
                calls = 1
            groq = {"calls": calls}
            if node == "execute":
                secs = attempt_info(info.get("out_dir")).get("seconds") or 6.0
            elif node == "write_code":
                secs = EST["compile"] if info.get("step") == "compile" else EST["llm"]
            elif node == "react":
                secs = 9.0 * (info.get("steps") or 1)
            else:
                secs = EST.get(node, 1.0)
        view = None
        if node == "write_code":   # old runs had an LLM Coder right after the plan (no compiler yet)
            view = "compiler" if info.get("step") == "compile" else "coder"
        events.append({"node": node, "info": info, "seconds": float(secs), "groq": groq, "estimated": not exact,
                       "view": view})
    return events


def final_label(result: dict) -> tuple[bool, str]:
    ok = bool(result.get("success")) and bool((result.get("validation") or {}).get("ok"))
    rev = result.get("review") or {}
    bits = [f"v{result['version']}" if result.get("version") else ""]
    if rev.get("model"):
        bits.append(f"critic {rev.get('score')}/10")
    bits.append(f"{result.get('attempts')} deneme")
    return ok, " · ".join(b for b in bits if b)


def live_info(node: str, update: dict) -> dict:
    """Turn a node's state update (from on_event) into the same info dict the history holds."""
    if node == "execute":
        r = update.get("result") or {}
        err = (r.get("error") or "").strip().splitlines()[-1:] or None
        return {"executed": r.get("success"), "out_dir": r.get("out_dir"), "error": err}
    hist = update.get("history")
    if hist:
        return hist[-1]
    if node == "write_code":
        return {"step": "llm", "attempt": update.get("attempt")}
    return {}
