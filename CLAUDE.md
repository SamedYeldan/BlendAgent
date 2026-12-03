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
| Parts library | `blendagent/parts/*.py` | ~70 tested parametric part functions + 7 structure templates in 9 categories (`make_turned_leg`, `make_vessel`, `make_cushion`, `mat_wood`, `array_circular` ...); exec'd into every Blender script after `bpy_helpers.py`; docstring = summary + `TAGS:` + `EXAMPLE:`; `blendagent.parts.catalog()` reads them without bpy |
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
- Parts gallery: `python -m blendagent.parts.test_parts --beauty --sheet` (Blender only, a few minutes).

## Decisions

- 2026-12-01 Phase 4 (hybrid): the Scout also returns `"build": "parts" | "generate"`. Organic / sculpted objects
  (animals, characters, food, statues ...) go to the **neural path** (`tools/neural.py`, `pipeline._neural_step`):
  FLUX.1-schnell image (free HF Space) -> rembg cut-out (colours bled past the edge) -> TRELLIS (textured GLB) or
  Hunyuan3D-2 shape (~25 s GPU) -> `import_generated()` (parts/neural.py: loose debris removed, real height, z = 0,
  decimated, the cut-out projected from the front when the mesh has no texture, faces turned away get the average
  colour). A rejection makes a new image (other seed, reviewer issues in the prompt); max 2 generations
  (`MAX_NEURAL_TRIES`); if the Spaces fail it falls back to parts. Free ZeroGPU quota is small (anonymous: a few
  minutes/day; TRELLIS asks 120 s per call): optional `HF_TOKEN` in `.env` raises it and puts TRELLIS first.
  Hunyuan3D-2's texture step was broken on its Space (2026-12-01). Dry test: `python -m tests.test_neural_dry`.
  HF_TOKEN is set in Samed's .env (read token, works; TRELLIS ~55 s per textured mesh).
  **Open (2026-12-01 real test, n=1):** (1) cat: scout read "oturan kedi" as a plush toy -> critic judged it as a
  toy, score 7 (fixed in the scout prompt: keep the literal meaning; not re-tested). (2) cactus: the scout reply
  was unusable, the run fell back to the old Planner + ReAct code loop and burned Groq calls (stopped by hand);
  fixed: scout retries once, then keeps the form path with a minimal subject. Re-test 2026-12-03 (n=1): both took
  the neural path with 1 Groq call each (TRELLIS, textured): cat 9 min, score 5 (face details / short tail),
  cactus 7 min, score 8 but not approved (only the lite critic ensemble answered, it needs 9). Next: Phase 5
  (benchmark, MCP).

- 2026-12-01 Stage 3 (library growth, no Groq used): new templates `make_sofa` (sofa / armchair / loveseat),
  `make_bed` (draped blanket, pillows), `make_lamp` (table / floor / desk, glowing bulb via `mat_light`), `make_tree`
  (broadleaf / conifer / palm / dead); these apply default materials, a form material call can target parts with
  `"select": "Leg|Pillow"` (`_pick`). Only templates whose TAGS name the object go into the form prompt
  (`form.matching_templates`, fallback chair/table/cabinet) to keep Groq prompts small. Every successful run also
  writes `asset.glb` (procedural detail flattened to plain colours; image textures kept). **Self-growing library**:
  an approved form is saved to `library/recipes/<name>.json` (`blendagent/recipes.py`) and a similar later request
  starts from it; held-out objects are never saved and `compare.py` runs with `use_recipes=False`.
  **CC0 PBR textures** (Poly Haven, 1K): `python -m blendagent.tools.textures` downloads them to `assets/textures/`
  (gitignored); `paint(texture=..., tint=...)` then uses image colour / roughness / normal maps on real-world UVs
  (`uv_world`), tinted to the requested colour (exported to GLB as baseColorFactor). Without the files materials stay
  procedural.

- 2026-12-01 (Samed gave full control; free only, no NVIDIA GPU). **Form mode is the main path**
  (`agents/form.py`, `run_pipeline(use_form=True)`): the Scout (gpt-oss-120b) picks parts, the Adaptor fills a JSON
  FORM of part / template calls, `compile_form()` writes the code deterministically: unknown args dropped, numbers
  clamped to each part's `RANGES:`, unknown `OPTIONS:` -> default (docstring sections, parsed by
  `parts.catalog()`), notes fed back next round. `place_on` / `settle` (parts/_core.py) seat items on real surfaces
  by ray casts. Failures and critic rejections go back to the form (no code-writing LLM, no ReAct on this path).
  The critic gets the form text and returns `form_changes`; it also sees an objective **shape score**
  (`tools/shape_match.py`: rembg IS-Net cut-out of the reference photos vs the render mask, balanced IoU +
  aspect; "photo" render view = front-right product-shot angle; front view for turned objects). Gemma was tried
  and cancelled (503 overload). Dry test without any LLM: `python -m tests.test_form_dry`.

- 2026-11-27 (Samed): **compose from tested PARTS** is the main path. The Scout picks part functions from
  `blendagent/parts` (`use_parts=True`, default), the Adaptör `compose()`s them (sizes, positions, repeats,
  materials); revise/detail passes get the part signatures. Whole-object adaptation (`reference`) is the fallback
  when `use_parts=False`; the Planner path when the scout picks nothing. Parts are generic techniques: never add a
  part named after a held-out object (vase, stool, tea glass, cactus, mailbox) or an example that builds one.
  Test every part: `.venv\Scripts\python.exe -m blendagent.parts.test_parts [names] [--beauty] [--sheet]`
  (Blender only) -> `outputs/_parts/<name>/`, `summary.json`, `gallery.png`. A part passes when its EXAMPLE runs and
  the validator finds no error. Plan: ~300 parts in batches; batch 1 = 60 parts.
- 2026-11-27 (after Samed compared results with real photos): (1) outline objects get their silhouette MEASURED
  from web product photos (`tools/photo_outline.py`, `scout.photo_outline()`, cached in `outputs/_refs/<name>/outline/`):
  plain-background photos only, symmetric width per row, saucer photos only confirm the upper outline; needs 2 full
  photos or 1 full + 2 confirming, else the scout's guess stays. The critic no longer overwrites a measured outline.
  (2) Structure templates `parts/templates.py` (`make_chair_frame`, `make_table_frame`, `make_cabinet`) make the
  joinery right by construction (chair back legs = backrest posts). (3) Critic returns a per-feature checklist;
  a missing defining feature caps the score at 7 (not approved).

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
- Parts gotchas: a metaball of radius 1 (stiffness 2) shows a surface of radius 0.574 (`make_blob_body` corrects it);
  2D curve bevel grows the shape (`_extrude_outline` offsets the outline inwards, holes outwards); the validator's
  contact check is vertex-to-surface (6 mm), so parts that only INTERSECT without nearby vertices count as
  floating: make supports meet at faces (e.g. the roof's wall plates, rails on post fronts).
- `_bake()` (parts/_core.py) works in world space: it moves the object's own transform into the mesh first.
- PowerShell 5.1 `Out-File -Encoding utf8` writes a BOM, which breaks `.env` parsing.
