# Axion — Fusion-style Part Workflow: Sketch -> Feature -> Part -> Assembly

**Date:** 2026-12-05
**Status:** Task for implementation (sprint, not a rewrite)
**Language of this task:** Russian (task text). Code / UI strings / commits / docs in the repo stay English-only, per AXION-SKETCH-ASSEMBLY.md.
**Base documents (do NOT redo, build on top):** `AXION-SKETCH-ASSEMBLY.md` (2026-12-04), `docs/PART-MODELING.md`, `docs/SKETCH-WORKFLOW.md`, `docs/FEATURE-HISTORY.md`
**Repo:** https://github.com/OlegUshakov-pl/Axion
**Reference behaviour (UX only, NOT code):** Fusion 360 / Inventor / InventCraft. Do not copy their code.

## Goal

Make the main happy path in Axion feel like Fusion 360:

> Plane -> Create Sketch -> draw + dimension (sketch updates live) -> Close Sketch -> Extrude / Revolve (with axis) -> select a face -> Create Sketch on face -> draw -> Close -> Extrude / Cut / etc. -> Part -> Assembly.

No command line needed for this path. No mesh/grid in Part/Assembly scene. One context menu on right-click. Faces, edges and surfaces are selectable.

## What is already declared done (do NOT redo, only fix where it breaks the path below)

From `AXION-SKETCH-ASSEMBLY.md` + README of the repo:
- `SketchSession`, `sketch.start / finish / edit`, `{type:'sketch'}` feature, `finishSketchRecompute`, Finish via ribbon + right-click + F6.
- Timeline as separate movable panel, `timelineLayout` persisted.
- Native formats `.axprt / .axasm / .axdrw` (ZIP + `manifest.json` + `document.json`).
- `AssemblyDocument`, components by relative path, 23 assembly constraint types, `insert-component`.
- Drawings: HLR / section views, BOM, balloons. **Do not break drawings.**
- Verification declared green: `1848 passed / 0 failed`, `pytest tests/core: 126 passed`.

If any item above does not actually work in the happy path below, it is a bug of THIS task, not "already done". Fix it, add a failing-first test, do not mark it done again without a test.

## Bugs reported by the user (this task fixes all 5)

### BUG-1. Sketch dimensions do not drive the sketch live
**Now (reported):** dimension is placed, sketch does not change as expected.
**Must be:**
1. User selects a plane (origin XY / YZ / XZ, work plane, or planar face — see BUG-3) -> `Create Sketch`.
2. User draws geometry (line, rectangle, circle, arc, slot, polygon).
3. User places a dimension (distance / horizontal / vertical / angle / radius / diameter).
4. Editing the dimension value -> solver re-solves -> geometry moves **immediately, in Sketch Mode, without closing the sketch**, without losing constraints.
5. Driving vs reference: driving dimension changes geometry; reference dimension only measures and never moves geometry. UI must show the difference (e.g. reference in parentheses / different colour — exact style decided in implementation, but it must be visible).
6. Dimension type follows placement like in Fusion/Inventor: a distance dimension placed mostly horizontally becomes Horizontal, mostly vertically becomes Vertical (rule from AXION-SKETCH-ASSEMBLY.md). Do not force the user to pick H/V manually in the common case.
7. Over-constrained / conflicting dimension: do NOT silently ignore or silently move other geometry. Show status in sketch (`over_constrained` / `conflicting`), highlight the conflicting dimension, keep document usable. User can delete / convert the dimension to reference.
8. DOF feedback: sketch header / status bar shows DOF count and status (`under_constrained / fully_constrained / over_constrained / conflicting`). Fully constrained sketch is achievable for a simple rectangle + 2 dimensions + coincident/horizontal/vertical constraints.

### BUG-2. Extrude / Revolve after closing the sketch; Revolve axis is unclear
**Must be:**
1. `Close Sketch` / Finish (ribbon + right-click + F6 + Esc-with-confirm-if-dirty) -> sketch lands in Browser + Timeline immediately, with status.
2. Immediately after closing, the last sketch stays selected / offered as profile for the next feature. User does NOT have to re-find it.
3. **Extrude:** dialog/panel has: profile (the closed sketch, auto-filled), direction (one side / symmetric / two sides), distance (driving value, editable), operation (`New / Join / Cut / Intersect`), preview before OK. Changing distance updates preview live. `Join` on first feature behaves as `New`. `Cut` with no intersection fails visibly with a reason, does not delete the part.
4. **Revolve:** dialog/panel has: profile (auto-filled), **axis selector (mandatory, no silent default that the user cannot see)**. Axis sources, in this priority:
   a. Sketch axis / construction line inside the sketch (user picks it in the dialog or in viewport);
   b. Origin axis (X / Y / Z);
   c. Work axis;
   d. Line/edge picked in viewport.
   Angle: full 360 by default, editable (e.g. 180, 270), one-side / symmetric. Preview before OK. Revolve of a profile crossing the axis fails visibly with a reason.
5. After OK, feature appears in Timeline + Browser, part rebuilds, downstream features rebuild. Editing the sketch or the feature distance/angle rebuilds downstream (parametric, never baked).
6. A feature whose profile is open / self-intersecting / empty must fail with `profile_missing / profile_open / profile_self_intersecting` and a clear message, not with a crash or an empty solid.

### BUG-3. Sketch on a face: draw -> close -> extrude/cut
**Must be:**
1. User selects a face of a solid (see BUG-5: faces must be selectable) -> `Create Sketch` -> sketch plane = that face (origin/normal/X/Y from the face).
2. Drawing on a face sketch works exactly like drawing on an origin plane (same tools, dimensions, constraints).
3. Close -> Extrude / Cut / etc. from the face sketch works. `Cut` into the solid is the main test case.
4. If the face disappears after an earlier feature edit (fillet, rebuild, reorder), the sketch becomes `broken`, reason `face_not_found`, with an action (re-attach to another face/plane). No crash, no silent move to a wrong plane.
5. Projected geometry: user can project face edges / origin geometry into the sketch (associative if possible, otherwise clearly marked non-associative). Projected geometry is reference by default and does not create a profile by itself unless the user converts it.

### BUG-4. No grid / mesh in Part and Assembly
**Now (reported):** a grid/mesh is visible when creating parts and assemblies.
**Must be:**
1. In Part workspace and in Assembly workspace there is **no grid, no mesh floor, no ground plane grid** by default. Clean solid-on-background scene, like Fusion 360 model workspace.
2. Grid (if it exists at all in the codebase) stays only where it belongs: 2D Drafting / Drawing workspace, and inside Sketch Mode only if it helps sketching — and even there it must have a visible toggle and must be OFF by default in Part/Assembly sketch? Decision: **Sketch Mode: grid OFF by default, toggle in View menu.** If the team wants grid in Sketch Mode, it must be a user setting, persisted, and never appear in Model/Assembly view.
3. No "mesh" rendering of the solid itself: solid is rendered as shaded B-rep / shaded mesh from the kernel, with clean edges. Wireframe/mesh debug view, if it exists, must be an explicit View option, never the default.
4. Acceptance: open Part -> new sketch -> extrude -> screenshot/scene has no grid lines. Open Assembly -> insert part -> no grid lines.

### BUG-5a. Two context menus on right-click (Axion x2 + browser menu)
**Now (reported):** right-click shows Axion menus AND the browser menu.
**Must be:**
1. **Exactly one** context menu on right-click in the viewport, Browser, and Timeline. The browser native menu must be suppressed everywhere inside the app (`contextmenu` -> `preventDefault()` on app root, not only on canvas).
2. The single Axion menu is context-sensitive:
   - In viewport, Model Mode, nothing selected: `Create Sketch`, `New Part/Assembly/Drawing`, view options.
   - In viewport, face/edge selected: `Create Sketch` (on that face), `Extrude`, `Revolve`, `Fillet`, `Chamfer`, `Hole`, `Hide/Show`, `Delete` (only where safe).
   - In viewport, Sketch Mode: `Finish Sketch`, sketch tools, dimension, constraints.
   - In Browser/Timeline, on a sketch: `Edit Sketch`, `Show/Hide Sketch`, `Delete`, `Rename`.
   - In Browser/Timeline, on a feature: `Edit Feature`, `Suppress/Unsuppress`, `Delete`, `Move/Rollback here`.
3. No duplicate Axion menus: one menu component / one dispatcher path for right-click. If two handlers exist, remove one.
4. Menu items that cannot run in the current state are disabled with a tooltip reason, not hidden silently where the user cannot learn why.

### BUG-5b. Faces and surfaces are not selectable
**Now (reported):** faces/surfaces do not select.
**Must be:**
1. Click on a solid selects: face (default), with a modifier / repeated click cycling to edge / whole solid if the app already has that convention — but at minimum **face click must work**.
2. Hover highlights the face under the cursor (pre-selection highlight). Selected face shows a distinct highlight. Selection is visible in viewport AND in Browser/Properties (same selection everywhere — one source of truth).
3. Selection works for: origin planes (for Create Sketch), work planes, planar faces (for Create Sketch), faces/edges for Fillet/Chamfer/Hole, faces for Extrude-Cut direction checks.
4. Picking must work with the real renderer (WebGPU + Canvas fallback). If picking uses raycast against triangles, it must map triangle -> face id, not return "mesh". If the kernel is absent, picking still works on the display mesh with face ids preserved.
5. Double-click on a feature in Timeline/Browser selects/highlights its solid/sketch. Click on empty space clears selection.
6. Selection must not be broken by BUG-4 fix (removing the grid must not remove picking).

## Scope / Non-goals (this sprint)

- Do NOT rewrite `app.js` in one step, do NOT migrate to FastAPI, do NOT build a full MCP server.
- No advanced assembly solver, no animation, no CAM, no FEA.
- No copying code from Fusion/Inventor/InventCraft. Behaviour reference only.
- Drawings keep working. `.axprt/.axasm/.axdrw` round-trip keeps working. `.kcad` loading keeps working.

## Implementation order

1. **Step 1 — Picking + single context menu (BUG-5a, BUG-5b).** Nothing else in this task can be tested without face selection. Land first.
2. **Step 2 — No grid in Part/Assembly (BUG-4).** Small, verifiable, screenshot test.
3. **Step 3 — Sketch live dimensions (BUG-1).** Solver + DOF + driving/reference + H/V-by-placement.
4. **Step 4 — Extrude / Revolve with explicit axis (BUG-2).** Profile validation + preview + parametric rebuild.
5. **Step 5 — Sketch on face (BUG-3).** Face plane re-resolve + `face_not_found` + project geometry.
6. **Step 6 — Hardening.** Every new behaviour has a test that fails before / passes after. No skipped-to-green tests.

## Acceptance tests (manual, must all pass after Save -> Close -> Reopen)

- **T1 — Bracket (the main path):** New Part -> XY plane -> Create Sketch -> rectangle -> Horizontal + Vertical dimensions -> edit dimension -> rectangle changes live in sketch -> Close -> Extrude 20 mm, Join/New -> solid appears. No grid. One context menu.
- **T2 — Revolve:** New Part -> XZ plane -> Create Sketch -> closed profile + construction axis line -> Close -> Revolve -> pick axis (construction line) -> 360 deg -> solid of revolution. Edit angle to 180 -> rebuilds to half. Edit sketch -> rebuilds.
- **T3 — Sketch on face + Cut:** T1 part -> click top face (face highlights, selects) -> right-click -> Create Sketch -> circle on face -> dimension diameter -> edit diameter -> circle changes live -> Close -> Extrude Cut 10 mm -> hole appears. Save -> Close -> Reopen -> hole, sketch, dimensions intact.
- **T4 — Fully constrained:** Rectangle + coincident + horizontal/vertical + 2 driving dimensions -> status `fully_constrained`, DOF = 0. Add a third driving dimension on the same size -> `over_constrained`, conflicting dimension highlighted, document still usable.
- **T5 — Broken face:** T3 part -> edit first feature so the top face disappears/changes (or reorder) -> face sketch becomes `broken / face_not_found` with re-attach action, no crash.
- **T6 — Assembly, no grid:** New Assembly -> Insert T1 part + T3 part -> no grid -> Ground first -> Concentric + Distance -> Save `.axasm` -> Close -> move folder -> Reopen -> constraints + positions restored.
- **T7 — Context menu:** Right-click in viewport / Browser / Timeline in Model, Sketch, Part, Assembly modes -> exactly one Axion menu each time, never the browser menu. Menu items match selection (face -> Create Sketch on face, sketch -> Edit Sketch, etc.).
- **T8 — Regression:** `python tools/verify.py` green, `pytest tests/core` green, drawings still open/render, `.axprt/.axasm/.axdrw` round-trip green.

## Tests to add (at minimum)

- JS/browser: face picking (click -> face id), hover highlight, single context menu (right-click -> 1 menu, browser menu suppressed), no-grid flag in Part/Assembly view state.
- Core (pytest): driving dimension re-solve, reference dimension does not move geometry, H/V-by-placement, over-constrained detection, revolve axis missing -> clear error, profile open/self-intersecting -> clear error, face plane re-resolve + `face_not_found`, sketch-on-face round-trip in `document.json`.
- JS: sketch lifecycle Start -> dimension edit (live) -> Finish -> Extrude -> Edit sketch -> rebuild; Timeline <-> Browser selection sync.

## File-format impact

- No breaking change to `schemaVersion=1` if possible. New fields additive, unknown fields ignored on load.
- Sketch / dimension / constraint / feature / face-plane data must live in `document.json`, not only in JS state.
- Save -> Close -> Open must preserve: sketches, dimensions (driving/reference), constraints, features, axis choice for Revolve, face-plane source ref, selection-independent state.

## Definition of Done

- All of BUG-1..BUG-5 fixed, T1..T8 pass, new tests green, no skipped-to-green.
- Docs updated: `docs/PART-MODELING.md`, `docs/SKETCH-WORKFLOW.md`, `changelog.md`, this file marked implemented.
- No new geometry/kernel logic in JS: core-first rule from AXION-SKETCH-ASSEMBLY.md still holds.
