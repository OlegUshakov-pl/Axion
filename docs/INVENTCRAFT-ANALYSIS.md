# InventCraft analysis (Phase 0)

Analysis date: 2026-12-01. Reference source: `inventcraft/` in this workspace
(`OlegUshakov-pl/inventcraft`, a fork of `Artis-98/inventcraft`), commit
`20ebd53b` (2026-11-30, "perf: reduce drawing lag on large CAD drawings").
This phase produced **only this file**; no code was changed. The vendored inventcraft/ reference tree is no longer shipped in the repo; this document and THIRD-PARTY-NOTICES.md retain the analysis and MIT attribution.

> Historical document: it describes the pre-migration KestrelCAD codebase,
> now named Axion. Paths such as `src/` refer to the former frontend location,
> now `web/src/`.

All line references below are relative to `inventcraft/` unless a path starts
with `src/`, `tools/`, `tests/`, or `docs/` (the pre-migration frontend side).

---

## 1. License — may code be copied into an MIT project?

- `inventcraft/LICENSE:1-21` is the standard **MIT License**,
  "Copyright (c) 2026 SIA IITEG". MIT code **may** be adapted into this MIT
  project. **The copyright notice and permission notice must be included in
  copies or substantial portions** — keep a short attribution comment on every
  adapted function/module, e.g.
  `# Adapted from InventCraft (MIT), Copyright (c) 2026 SIA IITEG, <path>.`
- `inventcraft/THIRD-PARTY-NOTICES.md:3-15`: the program uses PySide6/Qt
  (LGPL-3.0), OpenCASCADE via `cadquery-ocp` (LGPL-2.1 with OCCT exception),
  VTK (BSD-3, transitive), NumPy (BSD-3), `cryptography` (Apache-2.0/BSD-3),
  MCP SDK (MIT), Python (PSF). KestrelCAD already depends on CadQuery 2.8.0 /
  OCCT (`requirements-kernel.txt`), so this adds no new licensing obligation.
- **Do not copy `inventcraft/datum/stdlib/**` CSV tables.** Those are data from
  FreeCAD Fasteners Workbench and FreeCAD BIM profiles (LGPL-2.1-or-later) and
  cq_warehouse (Apache-2.0); see `datum/stdlib/README.md:62-86` and
  `THIRD-PARTY-NOTICES.md:41-56`. This is out of scope anyway (parts library).
- No AGPL or other copyleft licence appears in Python sources. There are no
  per-file licence headers in `datum/**/*.py`; the repository MIT licence
  covers them.
- Conclusion: **PORT items may be copied/adapted with attribution. GUI, drawing
  and stdlib data must not be copied** (drawing is also excluded by hard rule 1).

## 2. Stack

| Item | InventCraft | KestrelCAD |
|---|---|---|
| OCCT binding | **Raw `OCP` (cadquery-ocp wheel, OCCT 7.9) directly**; no `import cadquery` anywhere. `datum/core/kernel.py:16-54` imports `OCP.BRep`, `BRepAlgoAPI`, `BRepBuilderAPI`, `BRepFilletAPI`, `BRepPrimAPI`, `BRepOffsetAPI`, `TopoDS`, `gp`, etc. | `tools/kernel.py`, `tools/part_model.py` use **CadQuery 2.8.0 + OCP** high-level wrappers (`cq.Workplane`, `cq.importers/exporters`, OCP classes). |
| Python | 3.14 (`README.md:756-760`, CI `linux.yml:45`, `macos.yml:37`); no `pyproject.toml`/`requirements.txt`. | 3.10+ for `tools/`, kernel path currently runs on 3.14 in this workspace. |
| GUI | PySide6/Qt (`datum/app.py:10`, `datum/ui/*`, ~59k lines); native OCCT V3d viewport. | Plain JavaScript + Canvas/WebGPU, no framework, offline standalone HTML. |
| Other deps | NumPy (sketch/3D solvers), optional `hidapi`/`comtypes` (SpaceMouse), `mcp==2.3.0`, `cryptography`, PyInstaller. | `cadquery==2.8.0`, `ezdxf==1.4.4` (kernel), Playwright (tests). |
| CI | Linux + macOS workflows only; no Windows workflow. | Windows + Linux browser/native suites in CI. |

InventionCraft's Python kernel code is therefore close enough to port small
functions: both sides already import OCP objects directly.

## 3. Module map (top-level packages/modules, approximate lines)

Counts are from the current checkout (`Get-Content | Measure-Object -Line`);
"lines" is approximate and includes blank/comment lines.

### Root

| Module | Role | Lines |
|---|---|---:|
| `datum.py` | Launcher (`from datum.app import main`). | 18 |
| `datum.bat` | Windows launcher via `.venv/Scripts/pythonw.exe`. | 5 |
| `datum/__init__.py` | Package init, name/version ("InventCraft, formerly DATUM"). | 11 |
| `datum/app.py` | Startup and wiring of the Qt shell. | 351 |

### `datum/core/` — ~48k lines, 72 files ("kernel-facing model code")

| File | Role | Lines |
|---|---|---:|
| `features.py` | Ordered feature operations that build the solid; `FEATURE_TYPES` registry (31 classes). | 4164 |
| `kernel.py` | Validated OCP wrapper: primitives, booleans, fillet/chamfer/shell, sweeps, curves, STEP/IGES. | 3211 |
| `sheetmetal.py` | Sheet-metal rules, flanges, flat pattern. | 2340 |
| `drawing.py` | Drawing document: sheets, views, annotations, `cache.json`. | 2207 |
| `frames.py` | Frame generator: skeleton, members, corners. | 1997 |
| `views.py` | Generate drawing views from models. | 2001 |
| `sketch.py` | 2D sketch entities, constraints, LM solver. | 1821 |
| `document.py` | Part document: parameters + feature tree, rebuild, undo, save. | 1773 |
| `assembly.py` | Assembly documents, occurrences, constraints, rebuild. | 1386 |
| `cam3d.py` / `cam.py` / `toolpath.py` | 3-axis milling, CAM sheet, cutter compensation. | 1174/646/357 |
| `constraints3d.py` | 3D mate solver, frames, placement, DOF. | 808 |
| `rules.py` | icLogic rules that drive documents. | 913 |
| `modelparams.py` | Model parameters as handles onto feature fields/dimensions. | 558 |
| `naming.py` | Persistent `ShapeRef` fingerprints for faces/edges. | 438 |
| `provenance.py` | Semantic face roles (`<feature id>:role`). | 505 |
| `bodycache.py` | On-disk BREP + mesh cache keyed by file SHA-256. | 254 |
| `fileformat.py` | ZIP container, manifest, migration, assembly refs. | 421 |
| `fileio.py` | STEP/IGES/STL/BREP import/export and caches. | 190 |
| `params.py` | Named expression parameters and safe evaluator. | 333 |
| `history.py` | File versions/branches in `.icversions` (not feature history). | 252 |
| `project.py` / `oldversions.py` | `.icproj` recents / backup copies. | 232/81 |
| `hlr.py` / `mesh.py` / `edgequery.py` | Hidden-line projection, parallel meshing, rule-based edge picks. | 722/373/156 |
| `requirements.py` / `explode.py` / `bom.py` / `annotations.py` | Requirements & clearance, exploded views, BOM, MBD. | 391/422/333/306 |
| Other ~35 files | Units, materials, standards, frames analysis, piping, sheet recognition, threaded/cosmetic parts, preferences, updates, Windows shell helpers, etc. | 100–650 each |

### `datum/bridge/` — ~17k lines, 28 files (headless JSON-RPC ops over `core`)

| File | Role | Lines |
|---|---|---:|
| `import_ops.py` | Recognise/parametrise a dumb solid into a feature tree. | 1800 |
| `drawing_ops.py` | Drawing creation, views, dimensions, export (**skip**). | 1726 |
| `ops.py` | Full op catalogue as plain Python over `core`. | 1445 |
| `build.py` | Apply a list of feature ops in order; validates dependencies. | 1319 |
| `assembly_ops.py` | Place/constrain/check/BOM; interference scan. | 1225 |
| `design_ops.py` | Sheet metal, frames, skeleton, `derive_part`. | 1153 |
| `explore_ops.py` | Variant evaluation/optimisation on worker pool. | 943 |
| `refs.py` / `sketchir.py` / `ir.py` | Geometry reference grammar, sketch IR, feature-tree ⇄ ops IR. | 839/554/324 |
| `workspace.py` / `host.py` / `client.py` / `gui_client.py` | Document handles, stdio JSON-RPC host, process/pipe clients. | 137/119/171/287 |
| `script.py` / `safemode.py` / `codepolicy.py` | Agent script host and AST allowlists. | 270/117/96 |
| Other files | Errors, selection, render, shade, measure, pairing, versions, state ops, project ops, safety. | 120–475 each |

### `datum/ui/` — ~59k lines, 61 files (all PySide6/Qt)

| File | Role | Lines |
|---|---|---:|
| `main_window.py` | Application shell, ribbon, feature dialogs wiring. | 7046 |
| `sketcher.py` | Interactive sketch editing. | 4666 |
| `viewport.py` | Native OCCT V3d view, AIS overlays. | 4396 |
| `drawing_ui.py` / `drawing_tools.py` / `sheetpaint.py` / `sheet_canvas.py` | Drawing workspace (**skip**). | 3847/1503/1492/972 |
| `dialogs.py` | Non-modal feature dialogs. | 3743 |
| `assembly_ui.py` / `assembly_browser.py` | Placement, constraint dialogs, drag (**skip GUI**). | 2219/863 |
| `rules_ui.py`, `frames_ui.py`, `cam_ui.py`, `mill_ui.py`, `machine_ui.py` | Domain-specific GUIs (**skip**). | 700–1500 |
| `ribbon.py` / `theme.py` / `icons.py` / `i18n.py` | Inventor-style ribbon, palette, runtime-painted icons, translations (**skip**). | 638/768/1548/337 |
| Other ~40 files | Browsers, panels, preferences, title block, BOM, updater, shortcuts, etc. | 90–950 each |

### `datum/mcp/` — ~5k lines, 8 files

`server.py` 2392 (MCP tools), `guides.py` 1004 (resource prose/tables),
`prompts.py` 380, `safety.py` 243, `skills.py` 159, `selftest.py` 141,
`__init__.py`/`__main__.py` (7/4). Plus 19 generated Markdown guides under
`mcp/skills/inventcraft/`. **Skip** — KestrelCAD has no MCP surface.

### Other top-level directories

| Directory | Role | Size |
|---|---|---|
| `datum/stdlib/` | Standard-parts CSV data (127 fasteners, 25 profiles, 2 bearings, 1 fittings) + `README.md`, `LICENSES/`. | 158 files; **licence caveat, skip**. |
| `datum/templates/` | 5 `.icdraw` drawing templates. | 5 files; skip. |
| `tools/` | 29 files: stdlib CSV builder, PyInstaller/deploy/release scripts, icon renderers, benchmarks, API endpoints. | 100–1158 lines each; skip. |
| `tests/` | 294 files: core regression tests, batch suites, replay fixtures, screenshot scripts, `tier2/` runner. | Up to ~2.6k lines each; use as reference only. |
| `docs/`, `examples/`, `site/` | Documentation, example projects, website. | Reference only. |

## 4. Feature/history engine

There are **three different "histories"**; only the first is the modelling
timeline:

1. **Feature tree** — `Document.features: List[Feature]`, an ordered list
   rebuilt from the start (`datum/core/document.py:522`, `:594-600`).
2. **File version history** — `core/history.py` check-ins/branches in
   `.icversions/<file>/index.json`; unrelated to modelling.
3. **OCCT face history** — transient `class History` in `core/kernel.py:626-690`
   (`Generated`/`Modified`/`IsDeleted`), folded into `provenance.FaceTags`.

Feature representation:

- `@dataclass Feature` at `core/features.py:489-505`:
  `id, name, suppressed, error, type_name, icon, param_names, param_comments,
  solids`. Interface: `build(ctx)`, `depends_on()`, `field_dict()`,
  `load_fields()`, `to_dict()`, `from_dict()` (`:507-568`).
- Features are plain dicts on disk; `FEATURE_TYPES` at `features.py:4670-4683`
  maps type strings to 31 concrete classes (`SketchFeature`, `ExtrudeFeature`,
  `FilletFeature`, `PatternFeature`, `CodeFeature`, sheet-metal/frame/pipe
  features). E.g. `ExtrudeFeature` fields include `sketch_id`, `profiles`,
  `distance`, `distance2`, `extent`, `operation`, `reversed`, `taper`,
  `to_plane/from_plane`, `thin/thickness` (`features.py:1351-1386`).
- `BuildContext` (`features.py:105-136`) carries `bodies`, `sketches`, `planes`,
  `axes`, `tools`, `edge_ops`; `ctx.apply(tool, op, feature_id, ...)`
  implements join/cut/intersect/new (`:342-410`).
- Editing: `Document.add_feature(..., index=)` (`:657-673`),
  `remove_feature()` (`:964-976`), `move_feature(id, delta)` (`:990-999`),
  `rename_feature()` in UI rewrites dependent plane references
  (`ui/main_window.py:4497-4517`), `suppressed` flag skips a feature but keeps
  the fingerprint chain (`document.py:1276-1278`), and `rollback_index`
  implements a draggable End-of-Part marker (`:1124-1125`, `:1230-1231`).
- Backend validation in `bridge/build.py`: `op_move` refuses an order violating
  dependencies (`BAD_ORDER`, `:1155-1184`), `op_remove` refuses deleting a
  feature with dependents unless explicitly requested (`:1125-1153`).

Recompute after a parameter edit:

- `Document.set_parameter()` (`document.py:952-957`) → `evaluate_all()` →
  `MainWindow.rebuild()` (`ui/main_window.py:3765`) → `Document.rebuild()`
  (`document.py:1014-1036`) → `_rebuild_tree()` (`:1038-1100`) →
  `_rebuild_here()` (`:1193-1361`).
- **Incremental**: a chained fingerprint per feature includes the feature dict,
  every parameter it reads, and imported-file size/mtime (`_definition()` at
  `:174-197`, `:1280-1283`). `Document._built` caches states; a matching key
  restores the cached `_Built` instead of rebuilding (`:1282-1291`); only the
  first changed feature and its suffix rebuild. `KEEP_RESULTS = 2` keeps the
  previous state for cheap undo (`:40-42`, `:1327-1336`).
- A failing feature records `feature.error` and the rebuild continues on the
  last good body (`:1292-1305`). Cold opens use a whole-tree result cache and
  `bodycache.py` keyed by file bytes.
- Undo is whole-document JSON snapshots (`snapshot()` at `:1711-1712`,
  `UNDO_DEPTH = 200`). `push_undo()` deduplicates (`:1716-1723`);
  `note_change()` makes a parameter-table edit one step (`:1725-1742`, test
  `tests/test_undo_steps.py:104-116`); `push_sketch_steps()` compresses sketch
  dragging into one step at Finish Sketch (`:1744-1774`); agent-side
  `ops.build()` applies all ops and appends exactly one undo step
  (`bridge/ops.py:664-772`).

Reference stability:

- `ShapeRef` (`core/naming.py:126-149`) stores `kind`, `index`, `centre`,
  `size`, `geom`, `local`, `resolved`, `roles`, `adjacent`, `via`, `fell_back`.
  Module docstring (`:1-17`): raw topology indices are what make history
  modellers brittle.
- `fingerprint()` (`:69-87`) records type + centre + size + curve/surface type;
  `resolve()` tries provenance roles first, then tolerant fingerprint matching
  (`POSITION_TOLERANCE = 5.0`, `SIZE_TOLERANCE = 0.35`, `:43-48`, `:248-295`,
  `:313-328`); the raw index is a **last resort** (`:362-368`). `rebind()`
  refreshes after a successful match (`:375-400`); `RefSet` handles ordered
  collections (`:431-508`).
- `provenance.py` assigns semantic names like `7:end`, `7:side:e12`, `9:wall:p3`
  (`:1-29`, `:53-113`) and carries them through OCCT history
  (`FaceTags.through/fold_into`, `:120-140`). Indices refer to deterministic
  `TopTools_IndexedMapOfShape` order from `kernel.explore()` (`kernel.py:117-129`).
  There is **no `Face1`/`Edge3` naming scheme** in InventCraft.

## 5. Sketch → feature flow

Common plumbing: `BuildContext.evaluate()` resolves every numeric field as an
expression (`features.py:138-142`), `ctx.apply()` performs the boolean
(`features.py:342-410`). `ProfileSelection` is a list of
`(sketch_id, centre_u, centre_v)` (`:1906-1968`); `resolve_profile()` matches
picked region centres to `kernel.sketch_regions_faces()` and merges touching
faces (`:1971-2045`). Bridge side: `ops.build()` (`bridge/ops.py:664-772`) →
`Build.run()` (`bridge/build.py:391-405`) → `Build.add()`/`Build.profiles()`
(`:230-274`, `:577-596`). UI: `MainWindow.new_feature()` (`ui/main_window.py:4247-4291`)
opens a dialog that live-rebuilds on every edit (`ui/dialogs.py:337-386`).

| Operation | Class / fields | Kernel operation |
|---|---|---|
| Extrude | `ExtrudeFeature` (`features.py:1350-1893`): `sketch_id, profiles, distance/distance2, extent ∈ distance/symmetric/asymmetric/through_all/to_plane/to_next/from_to, reversed, taper, thin, operation` | `kernel.extrude_h()` → `BRepPrimAPI_MakePrism` (`kernel.py:2000-2020`); taper = scaled loft (`:2023-2068`) |
| Revolve | `RevolveFeature` (`:2073-2171`): `angle`, `axis = X/Y/entity/axis:<work axis>` | `kernel.revolve_h()` → `BRepPrimAPI_MakeRevol` (`:2076-2089`); `CoilFeature` (`:2183-2277`) subclasses it |
| **Sweep** | `SweepFeature` (`:2280-2365`): profile sketch + `path_id` or clicked path curves; path must be another sketch | `kernel.chain_wire`/`sketch_path_wire` (`:1035`, `:1056`) → `kernel.sweep_h()` → `BRepOffsetAPI_MakePipe` (`:2092-2109`); mitred variant (`:2141-2173`) |
| **Loft** | `LoftFeature` (`:2367-2449`): ≥2 sections, `ruled`, `closed` | `kernel.loft_h()` → `BRepOffsetAPI_ThruSections` (`:2282-2312`) |
| Hole | `HoleFeature` (`:2451-2594`): point ids, `diameter`, `depth`, `through`, simple/counterbore/countersink, `flip` | `kernel.cylinder`/`cone` + `ctx.apply(..., 'cut')` (`:2481-2559`) |
| Fillet / Chamfer | `FilletFeature` (`:2844-2904`) / `ChamferFeature` (`:2907-2963`): `radius`/`distance`, edge `refs`, `all_edges` or `edgequery` rule | `kernel.fillet_h` (`:3140`) / `kernel.chamfer_h` (`:3174`) |
| Shell | `ShellFeature` (`:2966-2998`): `thickness`, open-face `refs` | `kernel.shell` (`:3191`) |
| Mirror | `MirrorFeature` (`:3047-3142`): plane/face, `scope` body/features, `parents` | `kernel.mirror` (`:3390`); feature scope replays `ctx.tools`/`edge_ops` |
| Pattern | `PatternFeature` (`:3381-3590`): rectangular/circular, `parents`, counts/spacings/directions, axis/angle, join/new | `kernel.translate`/`rotate` placements (`:3514-3545`) |
| Combine | `CombineFeature` (`:3175-3238`): base + tools, join/cut/intersect, `keep_tools` | `kernel.combine` (`:3042`) |

## 6. Parameters

- Every numeric feature field is an **expression string**, not a float
  (`core/params.py:1-8`). `Parameter(name, expression, unit, comment, value,
  error)` and `ParameterTable` (`:208-404`) provide topological evaluation,
  cycle detection and `scope()`; `evaluate()` uses a whitelisted AST, unit
  suffixes (mm/cm/m/in/deg/rad) and `eval(..., {"__builtins__": {}})`
  (`:92-202`).
- `core/modelparams.py:1-21`, `:165-235`: a `ModelParam` is a **handle** onto a
  sketch dimension or feature field (extrude `distance`/`taper`, revolve
  `angle`, hole fields, fillet `radius`, chamfer `distance`, shell `thickness`,
  pattern counts, etc.; catalogue at `:63-140`). `assign_names()` names
  dimensions `d1, d2, …` on every rebuild (`:295-355`); `evaluate_document()`
  resolves user + model parameters in one graph (`:362-422`); `rewrite()` keeps
  expressions valid on rename (`:505-570`).
- Sketch constraints store `expression`, `value`, `name` (`dN`), `driving`
  (`core/sketch.py:237-292`, `:805-846`); `SketchFeature.build()` solves the
  sketch with the current scope (`features.py:855-873`). Numpy least squares:
  forward-difference Jacobian and LM with pivoted solve, SVD rank for DOF
  (`core/lstsq.py:27-125`).
- Editing path: parameter table change → `doc.set_parameter()` → `changed` →
  `MainWindow.rebuild()` (`ui/panels.py:360-412`, `ui/main_window.py:5831-5845`).
- Assembly parameters use qualified names `<prefix>_<param>`; cross-part
  expressions are stored as `drivers` and applied into parts by
  `core/assembly_params.py:262-323`.

## 7. Assemblies

- `AssemblyDocument` (`core/assembly.py:370-429`): `occurrences`, `constraints`,
  `drivers`, `component_values`, `params`, `adaptive`, `exploded`, `rules`,
  `frame`, `bom_columns`, `view`, `library`. It **contains no geometry of its
  own**: `Occurrence` (`:109-200`) references a part file and caches a placed
  `TopoDS_Shape`; first placed component is grounded (`:562-585`).
- `AssemblyConstraint` (`:245-305`): `id, kind, name, a, b, offset` (**expression
  string**), `flip, suppressed, error`. Six kinds in `core/constraints3d.py:54-68`:
  `mate`, `flush`, `angle`, `tangent`, `insert`, `parallel`. `Attachment`
  (`assembly.py:203-242`) binds a face/edge via `ShapeRef` plus frame/named
  geometry. `Placement` = position[3] + rotation vector[3]
  (`constraints3d.py:201-263`); `Frame` kinds plane/axis/circle/point with
  derived geometry via `frame_from_shape()` (`:271-406`).
- Solver: 6 unknowns per free rigid body, damped least squares through
  `core/lstsq.py`, two passes, connected components solved separately
  (`constraints3d.py:608-810`); DOF/redundancy via Jacobian SVD (`:856-970`).
  Drag support at `assembly.py:818-852`.
- **There are no revolute/slider joints, joint limits or joint drives** —
  explicitly documented in `datum/mcp/guides.py:699-700` and
  `datum/mcp/prompts.py:205-207`. "Driven dimension" refers to sketch/part
  parameters, not mates.
- Interference: `bridge/assembly_ops.py:1014-1116` uses AABB prefilter then
  `kernel.boolean(..., 'intersect')`, min-volume threshold (default 0.01 mm³),
  intended-overlap allow-list and time budget; `assembly_check()` at
  `:1119-1199` combines DOF, failed constraints and interference. Clearance is
  a distance measurement (`bridge/measure.py:67-90`) or a design requirement
  (`core/requirements.py:129-131`).

## 8. Persistence

- Project documents are a **ZIP archive** (`core/fileformat.py:1-64`):
  `manifest.json` (`format="DATUM"`, `version`, `type ∈ part/assembly/drawing/cam`,
  `units`, timestamps, optional references), `geometry.json` (the authoring
  tree), `thumbnail.png`, plus optional `cache.json` for drawings and
  `images/*` blobs. Extensions `.icpart/.icasm/.icdraw/.iccam`; legacy
  `.pdat/.adat/.ddat/.cdat` retained on save. Writes are atomic via
  `<path>.saving` + `os.replace` (`:238-274`). `SCHEMA_VERSION = 1`; opening a
  newer schema raises `UnsupportedVersionError` (`:315-319`).
- **BREP and triangles are not stored in the document.** Bodies are rebuilt
  from the feature tree; the exact BREP + mesh + face-role index map is cached
  beside user settings under SHA-256 of the file bytes (`core/bodycache.py:1-27`,
  `:42-117`, `:148-231`, cache version 5). STEP/IGES/STL live in separate files
  (`core/fileio.py:63-88`, `:147-228`).
- `Document.to_dict()` (`document.py:1806-1843`) writes `units`, properties,
  rules, material, `next_id`, `rollback`, visibility sets, `parameters`,
  `features`, `model_states`, `view`, `sheet_metal`, optional annotations/
  requirements; loader at `:1845-1907`; in-memory undo snapshots at
  `:1711-1774`. Assembly serialization at `assembly.py:1320-1402`.
- `.icproj` is a plain JSON recents list (`core/project.py:27-31`, `:95-128`);
  `.icversions/` holds versioned copies (`core/history.py:32`, `:87-160`);
  `OldVersions/` holds one backup per save (`core/oldversions.py:24-72`).

## 9. Comparison with KestrelCAD — classification

Important context found in *this* checkout (differs from `TASK.md` wording):

- `docs/NATIVE-SOLIDS.md`, `docs/PARAMETRIC.md`, `docs/SPATIAL-CONSTRAINTS.md`
  **do not exist** in HEAD; they were deleted in commit `47cbabd` ("fix") but
  are available from `f71bed9` and their content is reflected in
  `src/kernel.js`, `src/constraints.js`, `src/spatial-constraints.js`,
  `docs/PART-MODELING.md` and `README.md`. They were read from git history for
  this analysis (read-only). `docs/PART-MODELING-PLAN.md:7,13,23` gives the
  recovery commands.
- `.kcad` is currently written as **version 3** (`src/model.js:160`); versions
  1 and 2 still load (`src/model.js:20-21`). The optional `part` field carries
  the whole feature history (`src/part-document.js:16,108`).
- KestrelCAD **already has** an incremental feature engine
  (`tools/part_model.py`), named parameters with a Python mirror of the JS
  expression parser (`tools/part_model.py:60-190`), face/edge fingerprints with
  id → fingerprint → index rebinding (`:230-350`), a timeline UI driven by
  `part.features` (`src/part-ui.js:266-279`), a `/api/part/rebuild` endpoint and
  tests. InventCraft ideas for naming, prefix caching and failure containment
  are already credited in KestrelCAD's `THIRD-PARTY-NOTICES.md`.

Legend: **PORT** = copy/adapt code (MIT + attribution); **IDEA ONLY** =
re-implement in KestrelCAD's own way or already covered; **SKIP** = not needed.

| InventCraft module | Class | Reason / KestrelCAD counterpart |
|---|---|---|
| `core/features.py` (extrude/revolve/hole/fillet/chamfer/shell/pattern/mirror/boolean) | IDEA ONLY | All covered by `tools/part_model.py:381-634` + `docs/PART-MODELING.md:19-24`. |
| `core/features.py` `SweepFeature`, `LoftFeature` | **PORT** | Missing in KestrelCAD (`docs/PART-MODELING.md:76`); port small OCP algorithms from `kernel.py:2092-2109` and `:2282-2312`. |
| `core/features.py` extrude extents (symmetric/to-plane/from-to/thin/taper) | IDEA ONLY | Useful ideas; KestrelCAD currently has simple distance. Add selectively after sweep/loft, reusing existing param system. |
| `core/kernel.py` primitives/booleans/fillet/chamfer/shell | IDEA ONLY | `tools/kernel.py` + `tools/part_model.py` already do this with CadQuery/OCP. |
| `core/naming.py`, `core/provenance.py` | IDEA ONLY (already done) | `tools/part_model.py:230-350` implements fingerprints, roles/owner and last-resort index; document equivalence. |
| `core/document.py` incremental rebuild + cache | IDEA ONLY (already done) | `tools/part_model.py:671-850` chained hashes + `StateCache`; keep KestrelCAD's approach. |
| `core/bodycache.py` | IDEA ONLY (already done) | `part_model.StateCache` plus `.kcad` display mesh. |
| `core/params.py`, `core/modelparams.py` | IDEA ONLY (already done) | `src/constraints.js` + `src/part-document.js` + `tools/part_model.py` mirror the grammar and `dN` naming; reuse, do not create a second system. |
| `core/sketch.py`, `core/lstsq.py` | SKIP | KestrelCAD's JS solver is established and better integrated (`src/constraints.js`, `src/part-sketches.js`). |
| `core/assembly.py`, `core/constraints3d.py`, `core/assembly_params.py` | IDEA ONLY | KestrelCAD has `src/spatial-constraints.js` (23 mate types, joint limits/drives) — **better** than InventCraft's six static constraints. Revisit only for OCP frame extraction. |
| `core/fileformat.py`, `fileio.py`, `project.py`, `history.py`, `oldversions.py` | SKIP | `.kcad` JSON with optional fields is the contract; must stay compatible. Do not introduce a ZIP format. |
| `core/edgequery.py` | IDEA ONLY | KestrelCAD has face/edge picking by fingerprint and nearest displayed edge; rule-based naming could be a future idea only. |
| `core/drawing.py`, `views.py`, `hlr.py`, `dxf.py`, `dxfread.py`, `sheet.py`, `templates.py`, `annotations.py`, `retrieve.py` | SKIP | Drawing is explicitly out of scope (hard rule 1) and KestrelCAD's drawing tools are in daily use. |
| `core/sheetmetal.py`, `frames.py`, `beams.py`, `frame_analysis.py`, `cam*.py`, `toolpath.py`, `machine.py`, `piping*.py`, `rules.py`, `update.py`, `swap.py`, `shellreg.py`, `materials.py`, `bom.py`, `modelstates.py`, `standard_parts.py`, `fastener_parts.py`, `threads.py`, `explode.py`, `manual.py`, `partial.py`, `adaptive.py`, `viewsetup.py`, `rescale.py`, `requirements.py` | SKIP | Out of scope for this task or already covered by KestrelCAD/other tasks. |
| `bridge/build.py`, `bridge/ops.py`, `bridge/ir.py`, `bridge/sketchir.py` | IDEA ONLY | KestrelCAD's feature list and `/api/part/rebuild` already define an allowlist and validation; no need for a second IR. |
| `bridge/assembly_ops.py` interference / clearance | IDEA ONLY | `tools/native_analysis.py` + `kernel.py` op `interference` already provide native checks. |
| `bridge/import_ops.py`, `design_ops.py`, `explore_ops.py`, `make_ops.py`, `state_ops.py`, `project_ops.py`, `branch_ops.py`, `drawing_ops.py`, `render.py`, `shade.py`, `script.py`, `safemode.py`, `codepolicy.py` | SKIP | Not needed for Model-workspace feature history; drawing/module-specific or agent-only. |
| `bridge/refs.py` reference grammar | IDEA ONLY | Adopt the idea of typed refs in docs/tests only; KestrelCAD stores ids/fingerprints in feature JSON. |
| All `datum/ui/**`, `datum/mcp/**`, root launchers, `tools/**`, `datum/stdlib/**`, `datum/templates/**` | SKIP | Qt GUI, MCP and third-party data; KestrelCAD is plain JS and has its own UI/theme. |

## 10. Risks and open questions

1. **Task/repo drift:** the task references three docs absent from HEAD and
   says `.kcad v2`; reality is deleted docs (recoverable from `f71bed9`) and
   `.kcad v3` with backward-compatible v1/v2 loading. Phase 1/2 must work with
   the current names (`SOLID`, `PART`, `DRAFTING`, etc.), not the legacy tab
   names in the task table. **Needs user awareness, not a decision for Phase 0.**
2. **Kernel availability:** in this workspace the system `python3` (3.15.2)
   has no CadQuery; `.venv` (3.14.8) has CadQuery 2.8.0. Verification must use
   `.venv`. Any ported kernel code must fail with the existing clear
   "Optional OpenCascade engine is not installed" message.
3. **Verification environment:** `tools/verify.py` requires
   `CHROMIUM_PATH=<playwright chrome.exe>` on Windows (default is
   `/usr/bin/chromium`) and `PYTHONUTF8=1` (the standalone HTML contains bytes
   that Windows cp1252 cannot decode when the browser test reads it). With
   those variables the baseline passes; one earlier run hit a transient
   Windows `ConnectionAbortedError(10053)` in `tests/server.test.py` (host
   firewall/proxy), so treat isolated server failures as environmental.
4. **Python version floor:** InventCraft targets 3.14 and uses raw OCP;
   KestrelCAD `tools/` must remain importable on 3.10+, so ported code must
   keep 3.10-compatible syntax outside the kernel worker and import OCP lazily.
5. **Licence hygiene:** any copied function needs attribution; never copy
   `datum/stdlib` CSVs. OCCT's LGPL+exception is already satisfied by the
   CadQuery wheel used by KestrelCAD.
6. **Undo atomicity:** a feature edit must use the existing
   `doc.transaction(...)` / `partSnapshot()` pattern (`src/part-ui.js:112-116`,
   `:399-411`); recompute must be validated before committing. Never push a
   second undo entry for a preview rebuild.
7. **Reference stability:** the current id → fingerprint → index fallback is
   already good, but sweep/loft paths and new extents create new reference
   kinds (path sketch, section sketches); tests must cover reorder/resize.
8. **Persistence:** no format bump is planned. Add only optional fields inside
   the existing `part` object; v2 files must still load and the mesh must stay
   viewable without the kernel.
9. **Command-line commands vs workspaces (Phase 1):** `App.run()` and
   `executeCommand()` do not consult the ribbon tab, so hiding tabs cannot
   block typed commands; preserve that property.
10. **Open question for Phase 1:** the task says "default Drawing unless the
    opened file is a pure 3D project" — there is no existing "pure 3D project"
    flag. Likely rule: default to `MODEL` when the document has `part` with
    features or native `solid` entities, otherwise `DRAFTING`.

## 11. Proposed port plan for Phase 2 (small, independently testable steps)

Ordered after Phase 1; each step stops for confirmation. Estimates include
tests and docs.

1. **Feature tree/timeline UI in the Model workspace** (~150–250 lines JS +
   ~60 lines browser tests + `docs/FEATURE-HISTORY.md` skeleton): expose the
   already-serialised `part.features` as a tree with select, rename,
   suppress/unsuppress, delete and safe reorder; reuse `src/part-ui.js` timeline
   and `doc.transaction()`. No kernel changes; kernel-less mode still shows the
   cached body.
2. **Named parameters and expressions in feature editing** (~100–150 lines JS
   + ~80 lines tests): reuse `K.Expressions`, `PART PARAMETERS` and `dN`
   dimension names; add missing hoisting of feature numeric fields into named
   model parameters in `tools/part_model.py` if tests show gaps. Python parser
   already mirrors JS (`tools/part_model.py:60-190`).
3. **Sweep and loft in the part engine** (~250–400 lines Python in a new
   `tools/part_features.py` + ~150 lines JS UI + ~200 lines tests): adapt only
   `kernel.sweep_h` / `kernel.loft_h` ideas (`inventcraft/datum/core/kernel.py:
   2092-2109, 2282-2312`) using CadQuery/OCP; inputs = profile sketch + path
   sketch / ≥2 section sketches; validate closed profiles and path before
   committing. Skip tests with a clear message if CadQuery is absent.
4. **Extra extrude/hole extents** (~150–250 lines Python + JS + tests), only if
   step 3 confirms the engine is stable: symmetric / to-plane / from-to / thin
   / taper and counterbore/countersink variants already partly exist; add the
   missing ones with the same parameter grammar.
5. **Reference-stability coverage and documentation** (~50–100 lines tests +
   docs): plate resize, insert-feature-earlier, sweep path rebinding;
   update `docs/PART-MODELING.md` and create `docs/FEATURE-HISTORY.md` with data
   model, recompute rules and limitations. No format change.
6. **Endpoint and persistence audit** (~0–50 lines + docs): keep using
   `/api/part/rebuild` with the existing JSON conventions, localhost binding,
   `403/413/422/429/504` behaviour and optional-field JSON; document that
   `.kcad` v1/v2/v3 continue to load. No new server endpoint unless step 3
   genuinely needs one.
7. **Final verification** (Phase 3): `python3 tools/verify.py --previews`,
   README/changelog updates, `python3 tools/build.py`, standalone double-click
   check.

---

## 12. How KestrelCAD defines its ribbon tabs (input for Phase 1)

- **Command registry**: `src/ui.js:9-28` — `U.commands` is an array of
  `[id, label, alias, description, iconPath]` tuples turned into objects;
  `U.get(id)` looks them up. Buttons are registered by modules pushing rows,
  e.g. `src/kernel-ui.js:5-13`, `src/part-ui.js:6-29`, `src/spatial-ui.js:4-5`.
- **Group registry**: `src/ui.js:29-36` — `U.groups` is a plain object
  `tabName → [group, ...]`. A group is
  `{name, large?: commandId[], columns?: commandId[][], custom?: 'layers'|'properties'|'local', dialog?: commandId}`.
  Modules assign or append to it, e.g. `U.groups.Parametric = [...]`
  (`src/constraints-ui.js:8`), `U.groups.Solids = [...]` (`src/kernel-ui.js:14-18`),
  `U.groups.Assembly = [...]` (`src/spatial-ui.js:6`), `U.groups.Exchange = [...]`
  (`src/source-ui.js:14-15`).
- **Visible tab order**: `src/fusion-ui.js:93` —
  `U.tabOrder = ['SOLID','PART','SURFACE','MESH','SKETCH','DRAFTING','ASSEMBLY','UTILITIES']`.
  `fusion-ui.js:34-79` maps legacy groups into these visible tabs; `:80-85`
  defines `PART`; `:86-91` defines contextual `FINISH SKETCH`; `:95-102` adds a
  `MORE COMMANDS` safety-net group if a legacy command would vanish (currently
  none). There is **no tab-registration function** — adding a tab means adding
  a key to `U.groups` and a name to `U.tabOrder`.
- **Rendering**: `src/ui.js:39-47` — `button()` emits
  `<button class="ribbon-large|ribbon-small" data-action="<id>">`;
  `ribbon(tab)` de-duplicates ids and renders `large`, `columns` and `custom`
  controls. `src/app.js:92` builds the tab strip into `#ribbon-tab-list`;
  clicking `[data-ribbon]` calls `setRibbon()` (`src/app.js:167-171`), which
  sets `this.ribbonTab` and assigns `$('ribbon').innerHTML = U.ribbon(tab)`
  (`src/app.js:639`). Default tab: `SKETCH` (`src/app.js:113`).
- **Icons/theme**: inline SVG paths in `src/ui.js:5-8`, extras in
  `src/fusion-ui.js:7-23`; CSS variables and `.active`/`.contextual` styles in
  `src/style.css:2-7,35-46`. A workspace switcher should reuse these classes.
- **Commands are independent of the ribbon**: Ctrl+K → `invoke('palette')`
  (`src/app.js:4094-4099`), palette filters `U.commands` (`src/app.js:4162-4163`,
  `index.html:49`), command line resolves aliases and calls `this.run(id)`
  (`src/app.js:3943-3955`, `:3983-4037`); `async run(id, ...args)` at
  `src/app.js:974` contains no tab check. Phase 1 must keep it that way.
- **UI persistence**: direct `localStorage` with try/catch. Preferences key
  `kestrel.preferences` `{theme, settings, defaults}` at `src/app.js:98-111`,
  written by `savePreferences()` (`:710-713`); document autosave key
  `kestrel.workspace.v1` at `:118-132`, written by `autosave()` (`:715-729`).
  The existing `"2d"/"3d"` `workspace-select` (`index.html:17`,
  `src/app.js:236,642-656`) is a *view mode*, not the workspace set of this
  task; the new workspace id can be added to `kestrel.preferences` or a new
  key with try/catch.
- **Visible tabs and their content** (post-`fusion-ui.js` renaming):
  `SOLID` (primitives, profiles, booleans, edges/sections, exchange, interference),
  `PART` (sketch/workplane, extrude/revolve/hole/pattern/mirror, fillet/chamfer/
  shell/rebuild, selection), `SURFACE` (profiles, edges, surfaces, display),
  `MESH` (primitives, construct, booleans, modify, display, navigate),
  `SKETCH` (create/modify/annotate, layers, properties, constraints, dimensions,
  inspect, demo), `DRAFTING` (blocks, annotation, dimensions, text, hatch,
  layers, layouts/plot, roughness/position/tolerance, fields, dynamic blocks,
  productivity), `ASSEMBLY` (add/mate/distance/fix/solve, parameters/manage/
  joints/report/example, inspection), `UTILITIES` (layers, units, audit, save/
  undo/redo, help/theme, view/navigation, exchange DWG/DXF/SVG, local info),
  plus contextual `FINISH SKETCH`. Legacy keys still registered but hidden:
  `Home`, `Insert`, `Annotate`, `Model`, `View`, `Manage`, `Solids`,
  `Parametric`, `Blocks`, `Text`, `Exchange`, `Productivity`, `Drafting`,
  `Assembly`. Phase 1 should use the **visible** names above.
- **Tests to extend**: `tests/browser.test.py` already tests ribbon tabs and
  contextual tab (`:77-103`), palette (`:386-388`) and undo/timeline
  (`:205-213`); helpers `state()`, `command()`, `action()`, `fresh()`,
  `count()` at `:42-74`. It loads the generated `Kestrel-CAD.html` via
  `page.set_content` (`:23-26`), so `tools/build.py` must be run first
  (`tools/verify.py:61` does that automatically). Undo stack can be compared
  exactly with `JSON.stringify([kestrel.doc.undoStack, kestrel.doc.redoStack])`
  (as in `tests/acis.browser.py:79,91`). A pure mapping test can live next to
  `tests/part-ui.test.js:8-18`.
- **Build**: `index.html:52-67` loads `src/*.js` in order; `tools/build.py:11-25`
  inlines CSS and all scripts into `Kestrel-CAD.html`.
- **Preliminary mapping for Phase 1** (to confirm then, not implement now):
  Model → `SOLID`, `PART`, `SURFACE`, `MESH`, `SKETCH`, `UTILITIES` (plus
  `FINISH SKETCH`); Drawing → `DRAFTING`, `SKETCH` (needed for geometry),
  `UTILITIES`; Assembly → `ASSEMBLY`, `SOLID`/`MESH` (selection/inspection),
  `UTILITIES`. `UTILITIES` is genuinely shared.

## 13. Baseline verification (before any phase)

Command used (Windows, PowerShell):

```powershell
$env:CHROMIUM_PATH="$env:LOCALAPPDATA\ms-playwright\chromium-1255\chrome-win64\chrome.exe"
$env:PYTHONUTF8="1"
.\.venv\Scripts\python.exe tools/verify.py
```

Result: **1739 passed; 0 failed across 88 suites** (identical to the committed
`VERIFICATION.md` baseline). Generated tracked files touched by the runner
(`build-info.json`, `tests/fixtures/external.dxf`,
`tests/fixtures/font-external.dxf`) were restored to HEAD; the pre-existing
user changes in `examples/courtyard.kcad`, `examples/fixture.kcad`, `TASK.md`,
`a2.dwg` and `inventcraft/` were left untouched. This same command must be run
after each later phase and compared against 1739/0/88.
