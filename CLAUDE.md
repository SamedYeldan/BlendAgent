# BlendAgent

SE423 Agentic AI course project (Üsküdar University). Text-to-3D in Blender: a multi-agent
system writes Blender Python (bpy) code from a text prompt, runs it, checks it and fixes it.
Benchmarked against a single-shot baseline. **Zero cost**: free tiers only.

## Rules from Samed (always follow)

- **Ask before every Groq call.** Groq's free quota is small. Before any run that calls Groq
  (baseline, `compare.py`, pipeline or planner tests, even a 1-call limit check), say what you
  want to run and roughly how many Groq calls it uses, then wait for a yes.
  Blender-only work, the validator and RAG indexing need no approval.
  When a Groq test is approved, test only **2 objects**, not the whole list.
- **Discuss before coding** larger changes: explain the plan first, then build.
- **Push only with Samed's direct approval** in the chat. Commit locally in small steps freely.
- Answer in **Turkish**, simple first, details after.
- Be honest in results: report failures, randomness (n=1 runs), and what was hand-written.

## Architecture

```
prompt -> retrieve (RAG) -> Planner -> compile plan / Coder -> execute (Blender) -> Validator --ok--> Critic --ok--> END
                                         ^                              |               |
                                         +------ crash / geometry ------+               |
                                         +------------ replan (Planner) <---------------+
```

| Part | File | Model / tech |
|---|---|---|
| Executor | `blendagent/tools/executor.py`, `blender_side.py` | `blender -b`; returns success, error, scene JSON, `.blend`, renders front/side/top + iso (512px Workbench) |
| Geometry validator | `blendagent/tools/validator.py` | rule-based bbox checks (floating, floor, overlap, size, seat/top height, plan match) |
| Scout / research / Adaptör | `blendagent/agents/scout.py` | 120B names the object (English + defining features + size) and picks the closest TESTED `knowledge/` script; DuckDuckGo (`ddgs`, facts only, never code); 120B adapts that script (or revises it after critic/stuck ReAct). No suitable script -> Planner path |
| Planner | `blendagent/agents/planner.py` | Groq `openai/gpt-oss-20b`; JSON part plan + self-checks; `revise_plan` after critic rejection |
| Coder | `blendagent/agents/pipeline.py` (`write_code`) | Groq 20B; gets plan, RAG example, feedback |
| Visual critic | `blendagent/agents/critic.py` | Gemini `gemini-3.5-flash`, falls back to `gemini-3.5-flash-lite` (flash often 503) |
| RAG | `blendagent/rag/store.py`, `knowledge/*.py` | ChromaDB + local all-MiniLM-L6-v2 embeddings |
| Graph | `blendagent/agents/pipeline.py` | LangGraph; limits: 4 code attempts, 2 critic rounds |
| Baseline | `baseline.py` | one Groq call, no feedback |
| Benchmark | `compare.py` | methods `baseline`, `coder`, `full_norag`, `full`; neutral Gemini judge on every result |
| UI | `app.py`, `ui/` | Streamlit: Studio (live pipeline view), Edit chat, Analytics, RAG library, History |

Planned later: MCP server wrapping the tool functions (they are plain Python with clean
signatures for this), final benchmark with `openai/gpt-oss-120b`.

## UI (Streamlit)

- Run: `.venv\Scripts\streamlit.exe run app.py`. **Demo mode is the default**: it replays saved
  runs from `outputs/` and makes no API calls. Live mode asks for confirmation (with a Groq call
  estimate) before every run or edit.
- `run_pipeline(on_event=...)` reports each node's start/end; every node's seconds and Groq usage
  are saved in `result["timings"]` (older runs have none: the UI shows estimated LLM step times).
- 3D viewer: `blendagent/tools/mesh_export.py` exports the `.blend` meshes to `mesh.json` (Blender only).
- RAG gallery thumbnails: `python -m ui.build_library` renders every `knowledge/` example into
  `outputs/_library/` (Blender only, ~3 min).

## Decisions

- 2026-11-26 (after Samed found chair/sofa/wine-glass results unusable): **adapt from the closest tested example**
  is the main path; the plan->compile path is the fallback when the scout finds no reasonable starting script.
  Held-out objects (e.g. tea glass) may start from a *different* object's script (glass set) - report this honestly
  as "adapted from the nearest technique". Planner also has `cushion` / `taper` part types; `snap_supports()` fixes
  support heights without an LLM. Critic approves only at score >= 8, names the object before reading the plan
  (rejects a mug for "kadeh"). Validator gets the English name so category checks work for Turkish prompts.

- Models by role (decided 2026-11-24): **Planner = `gpt-oss-120b`** (few calls, needs spatial reasoning;
  plan quality was the bottleneck), **Coder = `gpt-oss-20b`** (many calls, mostly turns plan lines into helper
  calls). Gemini Flash for the critic. `run_pipeline(planner_model=...)` switches the Planner model.
- First draft of every planned object is COMPILED from the plan (`agents/plan_compiler.py`, no LLM); the Coder
  LLM only repairs failures. If the same failure repeats twice, that Coder turn escalates to 120B.
- Agent Coder gets predefined helpers `box()`, `lathe()`, `tube()` (`tools/bpy_helpers.py`, exec'd before every
  script); the baseline prompt does not mention them. Planner part types include `lathe` and `curve`.
- RAG holds **tested example scripts for inspiration**, not answers. Every file in `knowledge/`
  must run in Blender and pass the validator. Docstring format: `TITLE:`, `TAGS:`, `NOTES:`.
  Examples use smooth techniques (bevel, lathe/screw, curves, subdivision, shade smooth by angle),
  because Samed wants smooth results, not raw boxes.
- Goal of the outputs: **single ready-to-use assets** for someone building a (natural/game) environment,
  not whole scenes. Asset conventions in `knowledge/`: pivot = base centre at (0, 0, 0) (parts parented
  to an Empty named after the asset), sits on z = 0, scale applied, real-world size in metres,
  descriptive part names, moderate polygon count, `SEED` for variation in organic assets.
- Benchmark must include objects **not** in `knowledge/` to test transfer. Held-out test objects
  (never add them to `knowledge/`): **vase, stool, tea glass, cactus, mailbox**.
- Validation of baseline/coder is measured only, never fed back (fair comparison).

## Environment

- Repo: `C:\Users\asmed\Desktop\BlendAgent\BlendAgent` (the outer folder is not the repo).
- Blender 5.2 LTS at `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`
  (override with `BLENDER_PATH`). Python 3.13, venv in `.venv`.
- Keys in `.env` (never commit): `GROQ_API_KEY`, `GEMINI_API_KEY`. See `.env.example`.
- Run: `.venv\Scripts\python.exe compare.py "a mug" --methods full` (uses Groq: ask first).
- Outputs go to `outputs/<timestamp>_<name>/` (gitignored); ChromaDB index in `.chroma/` (rebuilt
  automatically when `knowledge/` changes).

## Gotchas

- Groq free tier: 8000 tokens/minute, and `max_tokens` counts toward it; `llm.chat` shrinks
  `max_tokens` for long prompts and waits on 429. A daily token cap kicks in after ~3 full
  4-prompt benchmarks (waits of 4–10 minutes).
- gpt-oss is a reasoning model: use `reasoning_effort="low"` or answers come back empty/cut off.
- Common bpy mistakes of the 20B model (now in `codegen.SYSTEM_PROMPT`): cube size vs scale,
  placing parts from local `bound_box`, torus orientation.
- bpy gotchas found while building `knowledge/`: SCREW (lathe) `merge_threshold` defaults to 1 cm and
  collapses small profiles (set 0.0001); `bpy.ops.mesh.subdivide` only acts on selected geometry (call
  `select_all(action="SELECT")` first); deleting vertices via edit-mode selection is unreliable after
  creating a primitive (use `bmesh.ops.delete`); bezier AUTO handles round a closed square into a circle
  (use a POLY spline); to rotate around a hinge, `transform_apply(location=True)` with the mesh built at
  the hinge first.
- The scene starts with no collections; use `bpy.context.scene.collection` to link new objects.
- PowerShell 5.1 `Out-File -Encoding utf8` writes a BOM, which breaks `.env` parsing.
