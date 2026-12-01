# TASK: Fusion 360-style workspaces + port selected InventCraft code into KestrelCAD

Repository: `OlegUshakov-pl/KestrelCAD` (fork of `wieslawsoltes/KestrelCAD`, MIT).
Reference repository (read-only source of ideas/code): `OlegUshakov-pl/inventcraft` (fork of `Artis-98/inventcraft`, Python + OpenCASCADE parametric CAD).

## Goal

Make KestrelCAD behave like Fusion 360 at the top level: the user switches between separate **workspaces** — **Model**, **Drawing**, **Assembly** — and each workspace shows only its own tools. In addition, bring the useful *Python modeling logic* from InventCraft into KestrelCAD's existing local Python kernel (`tools/serve.py` + CadQuery/OpenCascade), so that 3D modeling becomes feature-based and parametric.

## Hard rules (apply to every phase)

1. **Do NOT touch the drawing code** (dimensions, tolerances, roughness symbols, callouts, DXF/DWG import/export, layouts, hatches, text). Drawing functionality is already working and used daily. Phase 1 may only change *where* drawing tools are shown, never how they work.
2. **UI language stays English.** No Russian strings in the UI.
3. **No new JS frameworks, no CDN, no remote services.** The app must keep working offline and must keep working on GitHub Pages without the local kernel (display mesh remains viewable).
4. **Native kernel stays optional.** If CadQuery/OpenCascade or the local server is not available, the app must still start and the new Model features must degrade with a clear message, not crash.
5. **Do not break existing behavior:** `.kcad` project version 2 files must still open; undo/redo must stay atomic (one user action = one undo step); `python3 tools/verify.py` must pass as before (run it before and after each phase and compare).
6. **Python 3.10+ compatible** for `tools/`; kernel code may require 3.11+ as it already does.
7. **Licensing:** before copying any InventCraft code, read its `LICENSE`. If the license is not MIT-compatible (e.g. GPL/AGPL) — do NOT copy code; re-implement the *idea* from scratch and report this in the analysis file. Keep attribution comments where code is adapted under a compatible license.
8. **Work in small steps.** One phase at a time. At the end of each phase: stop, summarize what changed (files, commands to test), and wait for confirmation before starting the next phase.
9. Do not rewrite whole files to make a small change. Prefer minimal diffs.

---

## Phase 0 — Analysis only (NO code changes)

Produce a single new file `docs/INVENTCRAFT-ANALYSIS.md`. Do not modify any other file in this phase.

Investigate `inventcraft` and answer:

1. **License** and whether code may be copied into an MIT project.
2. **Stack:** which OpenCascade binding it uses (CadQuery, OCP, pythonOCC, other), Python version, GUI toolkit, dependencies.
3. **Module map:** list every top-level package/module with a one-line description and its approximate size (lines).
4. **Feature/history engine:** is there a feature tree / history / timeline? How are features stored (classes, JSON, dict)? How is recompute done after a parameter edit? How are references to faces/edges handled (persistent naming or indices)?
5. **Sketch → feature flow:** how a 2D sketch becomes extrude / revolve / sweep / loft / fillet / chamfer / shell / hole / pattern / mirror.
6. **Parameters:** how named parameters and expressions are stored and evaluated.
7. **Assemblies:** how assemblies/joints are represented (if present).
8. **Persistence:** file format for saving projects.
9. **Compare with KestrelCAD:** read `src/`, `tools/serve.py`, `docs/NATIVE-SOLIDS.md`, `docs/PARAMETRIC.md`, `docs/SPATIAL-CONSTRAINTS.md`. For each InventCraft module, classify:
   - `PORT` — worth porting to Python kernel side of KestrelCAD,
   - `IDEA ONLY` — re-implement in KestrelCAD's own way,
   - `SKIP` — not needed (e.g. its drawings, its GUI, anything KestrelCAD already does better).
10. **Risks and open questions.**
11. **Proposed port plan:** ordered list of small, independently testable steps for Phase 2, with estimated size of each.

Also document in the same file how KestrelCAD currently defines its ribbon tabs (which file, which data structure, how a tab/group/button is registered) — this is needed for Phase 1.

**Stop after writing the file and wait for confirmation.**

---

## Phase 1 — Workspaces (UI only)

Add a workspace switcher similar to Fusion 360's top-left workspace selector (or a segmented control above the ribbon). Three workspaces:

| Workspace | Purpose | Ribbon tabs it should show |
|-----------|---------|----------------------------|
| **Model** | 3D part modeling | Solids, Parametric (sketch constraints), plus the basic sketch/create/modify tools needed for modeling, Exchange (STEP/IGES/STL) |
| **Drawing** | 2D drafting/documentation | Drafting, Text, Blocks, layouts/plot, Exchange (DXF/DWG) — i.e. everything used for drawings |
| **Assembly** | Assemblies and joints | Assembly (mates, joint limits/drives, 3D constraints), interference/clearance checks, selection/move tools needed to position parts |

Instructions:

1. Use the real ribbon tab names found in the code (see Phase 0 notes). The table above is a starting point; adjust to the actual tabs and put each existing tab in the most logical workspace. A tab may appear in more than one workspace if it is genuinely shared (e.g. Exchange, view/navigation tools).
2. Implementation approach: a workspace → list-of-visible-tabs mapping in one place (single config object), and a function that shows/hides ribbon tabs. Do not duplicate or move command implementations.
3. **Commands must still work from the command line (Ctrl+K search and typed commands) regardless of the active workspace.** Switching workspace only changes what the ribbon shows.
4. Remember the last used workspace between sessions (use whatever persistence the app already uses for UI settings; if none exists, `localStorage` with try/catch).
5. Default workspace on first start: **Drawing** (the most used one), unless the file being opened is a pure 3D project, in which case **Model**.
6. When the user runs a command that belongs to another workspace (e.g. types `EXTRUDE` while in Drawing), do not block it; optionally switch workspace automatically.
7. Keep the Fusion-like look already implemented. Match spacing, icons and colors of the current theme; no new visual style.
8. Add tests (extend the existing browser tests) that check: each workspace shows the expected tabs; switching does not change the drawing content or the undo stack; commands still execute from the command line in every workspace.
9. Update `README.md` (short "Workspaces" section) and add `docs/WORKSPACES.md` describing the mapping and how to change it.

Acceptance criteria:
- Three workspaces selectable from the UI.
- No change to drawing behavior; `tools/verify.py` results are the same as before.
- Undo stack is not affected by switching workspace.

**Stop after Phase 1 and wait for confirmation.**

---

## Phase 2 — Port modeling logic from InventCraft (only steps marked `PORT` in the analysis)

Follow the plan from `docs/INVENTCRAFT-ANALYSIS.md`, one small step at a time. Expected main areas (adjust to what the analysis found):

1. **Feature history / timeline for native solids.**
   - Store an ordered list of features (type, parameters, references to sketch/profile) in the project alongside the existing native BREP bytes.
   - Show a **Feature tree / timeline** panel in the Model workspace (list of features, click to select, rename, suppress/unsuppress, delete, reorder if safe).
   - Editing a feature parameter recomputes the following features on the Python kernel side and replaces the resulting native body in **one undo step**.
2. **Named parameters** for features (reuse KestrelCAD's existing parameter/expression system from the Parametric ribbon instead of creating a second one).
3. **Feature operations**, in this order of priority, only if not already covered by KestrelCAD's native tools or if InventCraft's version is clearly better: extrude (join/cut/new body, both directions, symmetric), revolve, hole, fillet, chamfer, shell, linear/circular pattern, mirror.
4. **Reference stability:** if InventCraft has a better approach to face/edge references than raw numeric indices, port or re-implement it; otherwise document the limitation clearly in `docs/NATIVE-SOLIDS.md`.
5. Expose everything through `tools/serve.py` endpoints that follow the existing patterns (same error handling, same JSON conventions, localhost-only binding).
6. Persistence: bump nothing silently. If the project format must change, add a **new optional field** so that `.kcad` version 2 files still load and old versions of the app are not broken more than necessary; document the change.

Rules specific to this phase:
- Keep ported Python code in its own module(s) under `tools/` (e.g. `tools/features/`), not mixed into unrelated files.
- Every ported function needs at least one automated test using the optional kernel (skip the test with a clear message if CadQuery is missing).
- Invalid results must be rejected **before** committing an undoable change (same rule as existing native solid tools).
- Add `docs/FEATURE-HISTORY.md` describing the data model, recompute rules, limitations and tests.

Acceptance criteria (verify manually and in tests):
- Draw a sketch profile → Extrude → Fillet an edge → change the sketch/parameter value → the body updates and the fillet is still applied (or a clear error is reported).
- Undo/redo of a parametric edit restores the previous body exactly in one step.
- Project save/load keeps the feature history; opening the project without the local kernel still shows the display mesh.
- STEP export of the resulting body still works.

**Stop after each numbered step above and wait for confirmation.**

---

## Phase 3 — Final checks

1. Run `python3 tools/verify.py --previews` and attach the results summary.
2. Update `README.md` (Model workspace + feature history sections, kept short, in the same style as the existing sections).
3. Update `docs/V2-REVIEW.md` or add a short changelog entry listing what was added and known gaps.
4. Rebuild the standalone `Kestrel-CAD.html` with `python3 tools/build.py` and confirm it still opens by double-click without the server (drawing tools fully working; native 3D features reporting that the kernel is unavailable).

---

## Out of scope (do not do in this task)

- Replacing JavaScript with Python in the whole app.
- Replacing the view cube.
- Any change to dimensioning, tolerances, roughness, callouts, DXF/DWG handling.
- Porting InventCraft's drawing module, GUI, colors or panels.
- Adding a parts library (separate task).

## Reporting format after each phase

- What was done (short list).
- Files added/changed.
- How to test it by hand (exact commands/clicks).
- Test results (before vs after).
- Anything that was skipped or uncertain.
