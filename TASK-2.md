# TASK 2: Drawings from 3D models, assemblies from real parts, BOM

Repository: `OlegUshakov-pl/KestrelCAD` (MIT).
Prerequisite: TASK.md is finished (Model / Drawing / Assembly workspaces exist, native solids have a feature history, kernel code lives under `tools/`).
Optional reference: `./_reference/inventcraft` (read-only; see rule 7).

## Goal

Connect the three workspaces into one workflow, like Fusion 360:

1. **Model** -> create a part (3D solid with feature history).
2. **Drawing** -> create a drawing sheet from that part: standard views, section views, hidden lines, then dimension it with the existing drafting tools.
3. **Assembly** -> insert real parts as **components** (with position and joints), and generate a **BOM** (bill of materials) with balloons on the assembly drawing.

## Hard rules (apply to every phase)

1. **Do not change how existing drafting tools work** (dimensions, tolerances, roughness, callouts, hatches, text, DXF/DWG import/export, layouts). New code may *create* ordinary drawing entities, but must not alter existing entity behavior. DXF export must keep working for the new entities too.
2. **UI language stays English.**
3. **No new JS frameworks, no CDN, no remote services.** App must still start offline and from `Kestrel-CAD.html` without the server.
4. **Native kernel stays optional.** Without CadQuery/OpenCascade or the local server: the app starts, existing files open, and new 3D-dependent features show a clear "kernel unavailable" message instead of crashing. Views already generated and stored in a drawing must still display without the kernel.
5. **Do not break existing behavior:** `.kcad` version 2 files must still open; undo/redo stays atomic (one user action = one undo step); `python3 tools/verify.py` must pass as before (run before and after each phase and compare).
6. **Small steps.** One phase at a time. At the end of each phase: stop, report, wait for confirmation. Minimal diffs, no whole-file rewrites for small changes.
7. **Reference code:** `./_reference/inventcraft` is read-only, never committed, never imported at runtime. Copy code from it only if its license is MIT-compatible (check `docs/INVENTCRAFT-ANALYSIS.md` from TASK.md); otherwise re-implement the idea.
8. Invalid results from the kernel must be rejected **before** committing an undoable change.
9. New Python goes in its own modules under `tools/` (e.g. `tools/drawing_views.py`, `tools/bom.py`), not mixed into unrelated files. Every new kernel function needs an automated test (skipped with a clear message if CadQuery is missing).

---

## Phase 0: Analysis only (NO code changes)

Write `docs/DRAWING-ASSEMBLY-ANALYSIS.md`. Do not modify any other file.

Answer, based on the actual code:

1. **How a native solid is stored today** in the project (BREP bytes, display mesh, feature history, transform) and how it is referenced from the scene.
2. **Drawing sheets / layouts / viewports today:** what already exists (paper space, viewports, scale, sheet size, title block)? How are drawing entities and layers stored? Is there anything that already shows a 3D body in a viewport?
3. **Assembly today:** what is an "assembly object" now? How are joints/mates stored? Are bodies in an assembly independent parts, or just solids in the same file? How are they positioned (transform per body)?
4. **Kernel API:** list the existing `tools/serve.py` endpoints and their JSON conventions; how errors are reported.
5. **Projection options.** Evaluate how to produce 2D views from a solid in the Python kernel. Compare at least: OpenCascade HLR (`HLRBRep_Algo` / `HLRBRep_PolyAlgo`, or the CadQuery wrapper/exporters) vs. other approaches. Report: availability in the installed CadQuery/OCP version, quality of visible/hidden edge separation, performance on a typical part, how to get curves back (lines, arcs, circles, ellipses, splines) vs. polylines.
6. **Section views:** how to cut a solid with a plane and get the cut face outline + hatching boundary.
7. **Assembly components:** options to represent a component (embedded copy of the part vs. reference to another file vs. reference to a part inside the same project), with pros/cons for this codebase. Recommend one.
8. **BOM:** what data a component needs (item number, part number, name, material, quantity, mass), where it should be stored.
9. **Risks, open questions, and a proposed ordered implementation plan** (small independently testable steps).

**Stop after writing the file and wait for confirmation.**

---

## Phase 1: Drawing views from a 3D part

Add to the **Drawing** workspace a command group **"Views from model"**.

1. **Base View** command: user picks a solid (or a component), picks orientation (Front, Back, Top, Bottom, Left, Right, Isometric) and scale, clicks to place it on the current sheet.
2. **Projected Views**: from an existing view, user clicks to the right / below / above / left to add the first-angle or third-angle projection (add a project/sheet setting for projection type, default **first angle** (ISO/European)).
3. **Hidden lines**: toggle per view (shown with a dashed linetype on a dedicated layer, e.g. `HIDDEN`). Visible edges on layer `VISIBLE` (or the layer names already used by the app, if any).
4. **Centerlines / axis marks** for circles and cylinders: automatic, optional, per view (layer `CENTER`).
5. **Section View**: user draws a cutting line (straight, optionally with a bend) on a parent view -> a section view is generated, with section hatch (use the existing hatch patterns), section label ("A-A") and arrows on the parent view.
6. **Detail View**: circle/rectangle on a parent view -> enlarged view at a chosen scale with label.
7. **Isometric view** with visible edges only, optionally with hidden lines.
8. View results are created as **ordinary drawing entities grouped in a view block** (so existing dimension/snap/OSNAP tools work on them). Each view block stores metadata: source body id, orientation, scale, projection type, view type.
9. **Associativity (stage A, required):** views are a snapshot. Provide a command **Update View** that regenerates the selected view(s) from the current body (keeps position and scale; user-added dimensions that attach to still-existing endpoints should survive if the existing dimension system supports it, otherwise document the limitation).
10. **Associativity (stage B, optional, only after stage A is confirmed):** mark views as out of date when the source body's feature history changes.
11. Sheet setup: sheet size (A4-A0, landscape/portrait), simple title block with fields (title, part number, material, scale, date, author), reuse the existing layout/title block if one exists.
12. Kernel endpoint(s) in `tools/serve.py` that take a body, an orientation/section plane, and return edges grouped as visible / hidden / cut, as lines, arcs, circles, ellipses and splines (fallback: dense polylines; document which).
13. Tests: projection of a box, a cylinder, a part with a hole and a fillet; section through a hole; check edge counts and bounding boxes of the result. Add one visual preview into the existing `--previews` set.

Acceptance criteria:
- Model a bracket with a hole and a fillet -> create Front, Top, Left and Isometric views -> hidden lines show the hole -> section A-A shows hatching -> dimension it with the existing tools -> export DXF -> opens correctly in another DXF viewer with correct layers and linetypes.
- Change the model, run Update View -> view updates.
- Open the saved project without the kernel -> views are still displayed.

**Stop after Phase 1 and wait for confirmation.**

---

## Phase 2: Assemblies from real parts (components)

Follow the recommendation from `docs/DRAWING-ASSEMBLY-ANALYSIS.md` for how components are represented. Required behavior:

1. **Part** concept: a solid with metadata (part number, name, material, density, optional description). Edited in the Model workspace.
2. **Insert Component** command in the Assembly workspace: insert a part into the assembly as a **component instance** with its own transform. The same part can be inserted several times. Editing the part updates all instances.
3. **Move / Rotate component** (gizmo or numeric entry) using the existing transform tools.
4. **Joints/mates** (the existing Assembly tools) must work between component instances: rigid, revolute, slider, cylindrical, planar, ball (use whichever exist already; do not add new joint types in this phase).
5. **Ground** (fix) one component.
6. **Component tree** (browser panel) in the Assembly workspace: assembly -> components -> joints. Click to select, rename, hide/show, suppress, delete, isolate.
7. **Interference check** between components (if already available, make it work on component instances).
8. Mass properties of the assembly (using part density, if the analysis shows it is cheap to compute in the kernel).
9. Project format: add **optional** new fields only; old `.kcad` version 2 files still open. Document the change in `docs/`.
10. Undo/redo: inserting, moving, deleting a component are each one undo step.
11. Tests: insert the same part twice, move one, check transforms; edit the part and check both instances update; save/load round trip.

Acceptance criteria:
- Create two parts (e.g. a shaft and a plate with a hole) -> new assembly -> insert both -> add a joint -> move -> save -> reopen -> still correct.
- Change the shaft diameter in Model -> assembly shows the updated shaft.
- STEP export of the assembly works (as an assembly structure if the kernel supports it, otherwise as a compound; document which).

**Stop after Phase 2 and wait for confirmation.**

---

## Phase 3: BOM and balloons

1. **BOM generation** from the assembly: columns **Item, Part number, Name, Material, Qty** (and optionally Mass). Identical parts are merged with the quantity counted.
2. **BOM table on the drawing sheet** as ordinary drawing entities (so it exports to DXF), placed by the user, with position/ordering following the rules: item numbers 1..N in assembly order unless the user reorders.
3. **Balloons** (position numbers): click on a view of an assembly -> a balloon with the item number is created, attached to a leader. Reuse the existing callout/leader tools if they fit.
4. **Assembly drawing**: base view + section views from an assembly (all components visible, different components distinguishable by hatch direction in sections if feasible, otherwise document as a limitation).
5. **Update BOM** command to refresh after the assembly changes.
6. Export BOM to **CSV** (and to XLSX only if the repo already has an XLSX writer; do not add a heavy dependency).
7. Tests: BOM of an assembly with repeated parts; CSV output; table placement.

Acceptance criteria:
- Assembly with 3 different parts and 2 identical bolts -> assembly drawing with views, balloons and a BOM table with correct quantities -> DXF export keeps the table readable.

**Stop after Phase 3 and wait for confirmation.**

---

## Phase 4: Final checks

1. `python3 tools/verify.py --previews` and summarize results (before vs after TASK-2).
2. Update `README.md` (short sections: "Drawings from models", "Components and BOM").
3. Add `docs/DRAWING-FROM-MODEL.md`, `docs/ASSEMBLY-COMPONENTS.md`, `docs/BOM.md` (data model, limitations, tests).
4. Rebuild `Kestrel-CAD.html` with `python3 tools/build.py` and confirm it opens by double-click without the server (existing drawings fully working; new kernel-dependent commands report "kernel unavailable").

---

## Out of scope

- Full associative dimensioning across model changes (only best-effort in stage A/B).
- FEA/simulation, CAM, rendering.
- A large parts library of standard fasteners (separate task).
- Changing how existing 2D drafting tools or DXF/DWG import work.

## Reporting format after each phase

- What was done (short list).
- Files added/changed.
- How to test by hand (exact commands/clicks).
- Test results (before vs after).
- Anything skipped or uncertain.
