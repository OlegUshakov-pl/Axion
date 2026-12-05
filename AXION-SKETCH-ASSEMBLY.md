# Axion — Sketch, Part & Assembly Specification

**Date:** 2026-12-04
**Status:** Active development target
**Language:** English only (code, UI strings, comments, commits, docs)
**Supersedes / continues:** `AXION_NEXT.md`, `AXION_MIGRATION.md`, audit `audit.md` (04.12.2026)
**Goal:** Turn Axion from "drawings are good, modelling is MVP" into normal
parametric modelling: **Sketch -> Feature -> Part -> Assembly -> Drawing**,
with rebuild that does not break.

**Non-goals for this spec:**
- Copying code from InventCraft / Inventor / Fusion.
- Full MCP server, FastAPI migration, complete `app.js` rewrite in one step.
- Advanced assembly solver, animation, CAM, FEA.

**Reference behaviour (UX only, not code):**
InventCraft / Inventor / Fusion: constrained sketch, history-based feature tree,
draggable End of Part, Show / Share Sketch, model parameters `d1, d2, ...`
next to user parameters, dimensions that become Horizontal / Vertical
depending on placement, Ground first component in assembly.

---

## 0. Current State (from audit 04.12.2026)

**Already done — do NOT redo:**
- `SketchSession`, `sketch.start / finish / edit`, `{type:'sketch'}` feature,
  `finishSketchRecompute`, `markProfileMissing`, full rendering in Sketch Mode,
  Finish via ribbon + right-click + F6.
- Timeline as separate movable vertical panel, `timelineLayout` persisted.
- Native formats by default: `.axprt / .axasm / .axdrw` (ZIP + `manifest.json` +
  `document.json` + optional `thumbnail.png`), `migrate_kcad()` for `.kcad` v1-4.
- `AssemblyDocument`: components with relative POSIX `path`, `_check_relative_path`,
  duplicate-id check, constraint-ref check, `resolve_paths / normalize_paths`,
  `ASSEMBLY_CONSTRAINT_TYPES=23`, `SpatialConstraints`, `insert-component`
  for `.axprt` by reference, broken-link reporting.
- Drawings: strong 2D drafting, MTEXT, fields, tolerances, roughness,
  balloons, HLR / section views. **Do not break drawings.**
- Verification green: `1848 passed / 0 failed across 103 suites`,
  `pytest tests/core: 126 passed`.

**Known gaps that block "normal models" (this spec fixes them):**
1. Sketch solver is bounded LM, but constraint set, DOF feedback, driving
   dimensions, profile validation, trim/offset/projected geometry are incomplete.
2. `solver.evaluate()` violates `ValidationError` contract:
   `1/0` -> `ZeroDivisionError`, `0^-1` -> `ZeroDivisionError`,
   `2^99999` -> `OverflowError`.
3. Part rebuild is not a single clean pipeline in `axion.core`. Part of logic
   still lives in `tools/` and in JS (`app.js` ~4.9k lines). `part-sweep-loft`
   test is skipped -> green.
4. Assembly stores constraints but does not solve them. No DOF, no Ground /
   subassembly semantics, no component replacement, no interference check.
5. No named Parameters table with formulas driving sketch + features.
6. Security / robustness P1/P2 from audit remain: percent-encoded hidden-path
   bypass in `axion.server.app`, ZIP bomb (uncompressed size not limited),
   `.kcad` `UnicodeDecodeError` -> HTTP 500 instead of 422 / `FormatError`.

---

## 1. Principles

1. **Core first.** Geometry, sketch solving, feature rebuild, assembly solving,
   parameters, formats live in `axion.core`. JS is thin client: UI, viewport,
   command dispatch, display of core data. No geometry / kernel logic in JS.
2. **One source of truth.** Document state lives in core. Browser + Timeline +
   Properties all read the same document. Selecting in one selects in the other.
3. **Parametric, not destructive.** Editing a sketch / parameter / feature must
   rebuild downstream features. Never silently bake geometry.
4. **Fail visibly, fail locally.** One failed feature / constraint must mark
   itself failed with a clear reason, not kill the whole document.
5. **Small commits, runnable after every step.** Keep `.kcad` loading,
   `.axprt/.axasm/.axdrw` round-trip, and drawings working.
6. **Tests for every new core behaviour.** No new solver / rebuild / assembly
   code without a pytest / JS test that fails before and passes after.
7. **English only.** Code, comments, UI, docs, commits.

---

## 2. Data Model Changes

### 2.1 Sketch

```python
Sketch:
  id: str
  name: str
  plane: SketchPlane          # origin, normal, x_axis, y_axis, base_plane
  entities: list[SketchEntity]  # line, circle, arc, ellipse, spline, rect, slot, polygon
  constraints: list[SketchConstraint]
  dimensions: list[SketchDimension]  # driving or reference
  construction: list[SketchEntity]   # construction geometry, not profile
  projected: list[ProjectedEntity]   # source_ref + associative flag
  status: ok | under_constrained | fully_constrained | over_constrained | conflicting | broken
  dof: int
  profile: Profile | None     # validated closed profile(s), cached after solve
```

`SketchPlane`:
- `type`: `origin_xy | origin_yz | origin_xz | work_plane | planar_face`
- `source_ref`: work plane id OR `feature_id:face_id` for face-based sketch
- `origin: vec3`, `normal: vec3`, `x_axis: vec3`, `y_axis: vec3`
- On face change / fillet / rebuild, plane must be re-resolved. If face is gone,
  sketch becomes `broken` with reason `face_not_found`, not crash.

`SketchEntity` must carry:
- `id`, `type`, `geometry` (points, radius, angles), `construction: bool`,
  `fixed: bool` (for solver anchoring).

### 2.2 SketchConstraint

Required set (minimum for "normal" sketch):

| Constraint | Applies to |
|---|---|
| Coincident | point-point, point-curve endpoint |
| Horizontal | line |
| Vertical | line |
| Parallel | line-line |
| Perpendicular | line-line |
| Tangent | curve-curve, curve-line |
| Equal | line-line, circle-circle, arc-arc |
| Symmetric | point/line/curve about line/point |
| Midpoint | point on line midpoint |
| Concentric | circle-circle, arc-arc |
| Collinear | line-line |
| PointOnCurve | point-curve |
| Fixed / Grounded | point / entity |

Rules:
- Every constraint has `id`, `type`, `refs: list[entity_id]`, `status`.
- Conflicting / redundant constraints are detected and reported, not silently ignored.
- Deleting an entity deletes / invalidates its constraints with a clear message.

### 2.3 SketchDimension

- `type`: `distance | horizontal | vertical | angle | radius | diameter`
- `value: float`, `driving: bool` (default True), `name: str` e.g. `d1`
- Driving dimension changes geometry via solver. Reference dimension only measures.
- Dimension value is linked to `Parameters` (see §5). Editing dimension edits parameter.

### 2.4 Part Feature

```python
Feature:
  id: str
  type: extrude | revolve | hole | fillet | chamfer | shell | pattern | mirror | work_plane | work_axis | sweep | loft
  sketch_id: str | None
  params: dict              # all params are Parameter refs or literals, never magic numbers
  suppressed: bool
  status: ok | failed | suppressed | needs_rebuild
  error: str | None
  consumed_sketch_ids: list[str]
```

Rules:
- Consumed sketches: **one consistent rule, documented in UI + docs**:
  keep sketch visible in Browser, nested under the feature that uses it
  (Inventor style). Do NOT hide it without a toggle.
- Feature order = Timeline order. Reordering is allowed only if dependencies
  allow it. Illegal reorder is rejected with reason.
- Suppress: feature is skipped in rebuild, downstream features rebuild without it
  if possible, otherwise they become `failed` with dependency reason.

### 2.5 Assembly

```python
AssemblyDocument:
  components: list[ComponentInstance]
  constraints: list[AssemblyConstraint]
  subassemblies: list[AssemblyDocument]  # .axasm inside .axasm

ComponentInstance:
  id: str
  name: str
  source: { type: part | assembly, path: relative POSIX path, uuid: str }
  transform: mat4            # solved transform, cached
  grounded: bool
  suppressed: bool
  status: ok | broken_link | failed | suppressed

AssemblyConstraint:
  id: str
  type: mate | flush | coincident | concentric | angle | distance | tangent | fixed
  refs: [component_id:entity_ref, component_id:entity_ref]
  value: float | None        # distance / angle
  status: ok | conflicting | redundant | broken_ref
  dof_contribution: int
```

Rules:
- First component: offer `Ground` by default, user can unground.
- Paths are always relative POSIX. Absolute paths are rejected on save.
- Broken link: component shows `broken_link`, assembly still opens, user can
  `Find File` / `Replace Component`.
- Replacing a component keeps constraints whose refs still resolve, drops /
  reports the rest.

### 2.6 Parameters

```python
Parameters:
  user: list[Parameter]    # user-defined, e.g. Width = 60
  model: list[Parameter]   # auto-created from driving dimensions, d1, d2, ...
Parameter:
  name: str
  value: float | str
  expression: str | None   # e.g. "Width * 2 + 5"
  unit: str
  comment: str
```

Rules:
- Sketch dimensions, feature depths / angles / counts can reference Parameters.
- Circular references are rejected with a clear error.
- Renaming a parameter updates all references.

---

## 3. Sprint 1 — Sketch That Holds a Model (Highest Priority)

### 3.1 Solver

- [ ] Implement full constraint set from §2.2 in `axion.core.sketch.solver`.
- [ ] Fix `evaluate()` contract: wrap `/`, `^`, `pow` in
  `try/except (ZeroDivisionError, OverflowError, ValueError) -> ValidationError`.
  Add tests for `1/0`, `0^-1`, `2^99999`.
- [ ] Solver must return: `solved_geometry`, `dof`, `status`,
  `conflicting_constraints`, `redundant_constraints`.
- [ ] Solver must be deterministic: same input -> same output.
- [ ] Solver must not mutate document on failure. Failed solve leaves last good geometry.
- [ ] Add `SketchSession` API in core: `start / add_entity / add_constraint /
  add_dimension / solve / finish / edit / cancel`. Frontend sends
  `sketch.start / sketch.finish / sketch.edit`, not direct mutation.
- [ ] Undo inside active sketch and after Finish must work sensibly:
  undo stack is per-sketch-session + per-document, not global chaos.

### 3.2 DOF + Diagnostics

- [ ] Show in Sketch Mode: `Fully Constrained (green) / Under-constrained (amber) /
  Over-constrained / Conflicting (red)`.
- [ ] Highlight under-constrained entities / DOF directions.
- [ ] List conflicting / redundant constraints with one-click `Delete` / `Suppress`.
- [ ] Status must be visible in Browser: sketch icon changes with status.

### 3.3 Driving Dimensions

- [ ] Every driving dimension creates / links a model Parameter `dN`.
- [ ] Editing dimension in sketch, in Properties, or in Parameters table rebuilds
  sketch -> feature -> part.
- [ ] Reference dimensions never drive geometry.
- [ ] Dimension placement decides Horizontal / Vertical (Inventor-like) when
  user drops the label.

### 3.4 Profile Validation

Before any Extrude / Revolve / Hole can run, profile must be validated:

- [ ] Closed loop detection. If not closed, report gap location + nearest endpoints.
- [ ] Self-intersection detection.
- [ ] Multiple loops: allowed for Extrude with holes, rejected for Revolve with
  clear reason.
- [ ] Dangling / duplicate entities reported.
- [ ] Validation error must show in UI as: `Profile not closed at (x, y)` /
  `Self-intersection at (x, y)`, not generic `Rebuild failed`.

### 3.5 Sketch Editing Tools

- [ ] Line, Rectangle (2-point / 3-point), Circle (center-radius / 3-point),
  Arc (3-point / center), Ellipse, Spline, Slot, Polygon.
- [ ] Trim, Extend, Split, Offset, Fillet (sketch), Chamfer (sketch),
  Pattern (sketch), Mirror (sketch).
- [ ] Construction geometry toggle: construction entities never become profile.
- [ ] Projected geometry: project edge / face / axis / work plane into sketch,
  with associative flag. If source moves, projection updates or becomes broken
  with reason.
- [ ] Sketch on face: face -> plane resolution, origin at face center / selected
  point, normal = face normal. Test after Fillet / Chamfer changes face.

### 3.6 Acceptance — Sprint 1

- [ ] **Test A — Bracket sketch:** Plane XY -> Rectangle 60x40 -> driving
  dimensions -> Symmetric + Equal -> Finish -> Extrude 10 -> Save `.axprt` ->
  Reopen -> Edit sketch -> change 60 to 80 -> model rebuilds, drawing still valid.
- [ ] **Test B — Over-constrained:** Add conflicting constraint -> UI shows
  conflict, solver does not crash, user can delete one constraint and recover.
- [ ] **Test C — Open profile:** Extrude on open profile is blocked with
  gap location, not silent fail.
- [ ] **Test D — Sketch on face:** Sketch on planar face after Fillet -> Hole ->
  change Fillet radius -> sketch plane + Hole still resolve or fail with clear reason.
- [ ] No command line needed for any of the above.

---

## 4. Sprint 2 — Part Rebuild That Does Not Break

### 4.1 Rebuild Pipeline

- [ ] Single `PartDocument.rebuild()` in `axion.core.part.rebuild`:
  `features[] -> kernel -> B-rep / cached mesh -> status per feature`.
- [ ] Move kernel workers out of `tools/` into `axion.*` (audit §4.5).
  Remove `sys.path ROOT/tools` hack. Package must be installable as wheel.
- [ ] Fill `axion.core.geometry` (currently empty) with `brep.py` / `mesh.py`
  interfaces, not docstring-only.
- [ ] Frontend must not contain geometry / rebuild logic. It sends
  `feature.create / feature.edit / feature.suppress / feature.delete /
  feature.reorder / rebuild` and displays core result.
- [ ] Rebuild must be incremental where possible, full where needed, but always
  correct. Cache mesh per feature for viewport.
- [ ] Kernel missing (no CadQuery / OCCT): return cached mesh, mark document
  read-only for modelling, show clear message. Do not crash.

### 4.2 Features (minimum for normal parts)

| Feature | Required options |
|---|---|
| Extrude | Symmetric, Two-sided, Blind, To-face, Up-to-vertex, Midplane |
| Revolve | Axis from sketch / origin axis / work axis, Angle, Symmetric |
| Hole | Through-all, Blind depth, Diameter, Countersink / Counterbore (diameter + depth) |
| Fillet | Constant radius, multi-edge, rollback on failure |
| Chamfer | Distance-distance, Distance-angle |
| Shell | Thickness, faces to remove |
| Pattern | Linear, Circular, Mirror (feature-level) |
| Mirror | Feature mirror about work plane / planar face |
| Work Plane | Offset, On-face, Midplane, Angle |
| Work Axis | Through edge / cylinder axis / normal to plane |
| Sweep | Path + profile, later sprint if needed |
| Loft | Multiple profiles, later sprint if needed |

Rules:
- Every feature stores `sketch_id` (if any) + `params` as Parameter refs.
- Editing sketch updates feature. Editing feature does not silently change sketch.
- Failed feature: mark `failed`, show `error`, allow `Edit Feature` / `Edit Sketch` /
  `Suppress` / `Delete`. Downstream features show dependency status.

### 4.3 Rollback / End of Part

- [ ] Draggable End of Part marker in Timeline.
- [ ] Rollback to any feature: model shows state up to that feature.
- [ ] Suppress / Unsuppress from Timeline + Browser + right-click.
- [ ] Reorder within dependency limits, with rejection reason if illegal.

### 4.4 Parameters UI

- [ ] Parameters panel: User + Model parameters, Name / Value / Expression / Unit.
- [ ] Editing a parameter triggers rebuild of all dependent sketches / features.
- [ ] Circular reference detection with clear error.

### 4.5 Acceptance — Sprint 2

- [ ] **Test E — Bracket:** Sketch1 -> Pad -> Sketch2 on face -> Pocket ->
  Hole -> Fillet -> Save `.axprt` -> Reopen -> change parameter in Sketch1 ->
  everything rebuilds.
- [ ] **Test F — Failed Fillet:** Fillet radius too large -> Fillet marked failed,
  rest of model still shows, user can reduce radius and recover.
- [ ] **Test G — Rollback:** Drag End of Part to Extrude -> model shows only
  Extrude -> drag back -> full model returns.
- [ ] **Test H — Suppress:** Suppress Hole -> model without Hole -> Unsuppress ->
  Hole returns.
- [ ] **Test I — Sweep/Loft:** Un-skip `part-sweep-loft` test. Sweep + Loft
  work or are explicitly marked not-supported with UI disabled, not fake green.
- [ ] Drawings generated from the rebuilt part still open and update.

---

## 5. Sprint 3 — Assembly That Does Not Fall Apart

### 5.1 Assembly Solver (Phase 1 — sufficient for normal assemblies)

- [ ] Implement solver for: Mate / Flush, Coincident, Concentric, Angle,
  Distance, Tangent, Fixed / Ground.
- [ ] Solver returns: solved transforms, `dof_per_component`, `status`,
  `conflicting_constraints`, `redundant_constraints`.
- [ ] Solver must not move Grounded components.
- [ ] Solver must be deterministic and stable: small change -> small movement.
- [ ] If solver cannot solve, keep last good transforms, mark constraints
  conflicting, do not teleport components.

### 5.2 Assembly UX

- [ ] Create Assembly `.axasm` -> Insert `.axprt` -> Move / Rotate ->
  Apply constraint -> Save -> Reopen -> positions + constraints restored.
- [ ] Ground: first component offers Ground by default. Grounded icon in Browser.
- [ ] Move / Rotate respects constraints: dragging a constrained component
  moves it only within its remaining DOF, or shows "fully constrained".
- [ ] Subassembly: insert `.axasm` into `.axasm`, constraints inside subassembly
  stay local, subassembly itself can be constrained in parent.
- [ ] Replace Component: pick another `.axprt`, keep resolvable constraints,
  report dropped ones.
- [ ] Broken link: assembly opens, component shows `broken_link`, user can
  `Find File` / `Replace` / `Remove`.
- [ ] Browser shows: Components + Constraints + Subassemblies, with status icons.

### 5.3 BOM + Drawing Link

- [ ] BOM from assembly: Part name, Quantity, Material (from `PartDocument.metadata`),
  Mass (if kernel available, else `-`).
- [ ] BOM in drawing: balloons linked to BOM rows. Changing assembly quantity
  updates drawing BOM after rebuild.
- [ ] Export BOM as CSV (simple, no extra UI complexity).

### 5.4 Checks

- [ ] Interference check: at least bounding-box / mesh-level, list intersecting
  component pairs.
- [ ] Clearance check (optional in this sprint): minimum distance between
  selected components.

### 5.5 Acceptance — Sprint 3

- [ ] **Test J — Plate + Pin:** Assembly -> Insert `plate.axprt` + `pin.axprt` ->
  Ground plate -> Concentric pin in hole -> Distance -> Save `.axasm` ->
  Close -> Move whole folder -> Reopen -> constraints + positions restored.
- [ ] **Test K — Broken link:** Rename a part file -> Open assembly ->
  broken link reported clearly -> Find File -> assembly recovers.
- [ ] **Test L — Replace:** Replace `pin.axprt` with `pin_long.axprt` ->
  Concentric constraint kept, Distance updated or reported.
- [ ] **Test M — Subassembly:** Assembly inside assembly, Ground only in parent,
  save / reopen works.
- [ ] **Test N — BOM:** Assembly with 2x pin + 1x plate -> BOM shows 2 / 1,
  drawing balloons match BOM.

---

## 6. Sprint 4 — Hardening (Do Not Skip)

From audit 04.12.2026, in priority order:

1. **P1 — Hidden-path bypass:** `axion.server.app` must check decoded path,
   reuse `tools/serve.py` logic. Add test for `/%2egit/config`,
   `/%2Egit%2fconfig`, `/%2evenv/...` -> 403, not 200.
2. **P1/P2 — ZIP bomb:** Limit uncompressed size, file count, total size.
   Check `infolist` `file_size`, `read(MAX+1)`, check thumbnail before reading
   it, `json.loads(parse_constant=reject NaN/Infinity)`.
3. **P2 — `.kcad` `UnicodeDecodeError`:** Wrap in `FormatError`, return 422,
   not 500. Same for any `UnicodeDecodeError` in `Api.open`.
4. **P2 — Packaging:** `axion.core` workers into `axion.*`, `pyproject`
   `include=["axion*"]` must actually package everything, wheel install test.
5. **P2 — Branding / docs:** Remove `X-Kestrel-Client` from docs,
   `stage_site.py` default repo, phase contradictions in `ARCHITECTURE`.
   Keep intentional `kestrel-cad` format tag + `KESTREL_EVAL_` with comment.
6. **P3 — Licences:** Complete `THIRD-PARTY-NOTICES.md`: `bidi-shaper`,
   `iso286.js`, LibreDWG, CadQuery/OCCT.
7. **P3 — Tests:** No `new Function` in production, no skipped-to-green tests,
   `core.test.js` must not write into `examples/`.

---

## 7. UI / UX Rules

- Sketch Mode must be visually distinct from Model Mode (background, ribbon,
  cursor, Browser highlight).
- In Sketch Mode, only sketch tools are primary. Finish Sketch is always
  reachable: ribbon + right-click + F6 + Esc (with confirm if sketch is dirty).
- After Finish, sketch appears in Browser + Timeline immediately, with status.
- Context menus everywhere: Browser, Timeline, viewport right-click.
- No command line needed for Sketch -> Feature -> Assembly workflow.
  Command line stays hidden by default, optional via View menu.
- Context-sensitive tabs: Part -> Model, Drawing -> Drawing, Assembly -> Assembly.
- All new UI strings in English. No mojibake. No hardcoded version.
- Every error must be actionable: what failed, where, what to do next.
  Never bare `Rebuild failed` or `Error 500`.

---

## 8. File Format Impact

- No breaking change to `.axprt / .axasm / .axdrw` `schemaVersion=1` if possible.
  New fields are additive, unknown fields ignored on load.
- If a breaking change is unavoidable, bump `schemaVersion`, add migration,
  document it in `docs/FORMATS.md` + `changelog.md`, add round-trip tests.
- Sketch / constraint / dimension / parameter / assembly-solver data must be
  in `document.json`, not only in JS state.
- Save -> Close -> Open must preserve: sketches, constraints, dimensions,
  parameters, features, assembly constraints, transforms, BOM, broken-link state.

---

## 9. Testing Plan

### 9.1 Core (pytest, `tests/core`)

- Sketch solver: each constraint type, DOF, conflict, redundancy.
- `evaluate()`: `1/0`, `0^-1`, `2^99999` -> `ValidationError`.
- Profile validation: closed, open, self-intersecting, multi-loop.
- Rebuild: each feature type, suppress, rollback, reorder, failed feature.
- Parameters: formula, circular ref, rename propagation.
- Assembly: each constraint type, Ground, solver conflict, broken link,
  replace component, subassembly, relative paths.
- Formats: save -> load round-trip for all three types with new fields.

### 9.2 Web (JS tests)

- Sketch lifecycle: Start -> draw -> Finish -> Extrude -> Edit -> rebuild.
- Timeline <-> Browser sync, suppress, rollback.
- Assembly UI: insert, constrain, save, reopen, broken link dialog.
- No command line needed for happy path.

### 9.3 Manual Acceptance (Definition of Done for this spec)

1. Bracket (Test A + E) works end-to-end.
2. Plate + Pin assembly (Test J) works end-to-end.
3. Drawing from that assembly shows correct BOM + balloons.
4. All manual tests pass after Save -> Close -> Reopen, including after moving
   the project folder.
5. `python tools/verify.py` green, `pytest tests/core` green, no skipped-to-green.
6. Docs updated: `docs/FORMATS.md`, `docs/ARCHITECTURE.md`, `docs/API.md`,
   `changelog.md`, this file marked implemented per sprint.

---

## 10. Implementation Order

1. **Sprint 1 — Sketch:** Solver + constraints + DOF + driving dimensions +
   profile validation + trim/offset/projected + `evaluate()` fix.
2. **Sprint 2 — Part:** Rebuild pipeline in `axion.core` + features +
   rollback + Parameters.
3. **Sprint 3 — Assembly:** Solver + Ground / subassembly + replace / broken link +
   BOM + interference.
4. **Sprint 4 — Hardening:** Security + packaging + licences + test hygiene.

Do not start Sprint 3 before Sprint 1 acceptance tests pass. Assembly solver
built on a broken sketch solver will only hide bugs.

---

**End of Specification**
