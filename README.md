# Axion

![AxionCad](./previews/fusion-interface-light.png)
![AxionCad](./previews/fusion-interface-dark.png)

A fork of [wieslawsoltes/KestrelCAD](https://github.com/wieslawsoltes/KestrelCAD).

Local-first 2D drafting and 3D modeling in plain HTML, CSS and JavaScript. A custom WebGPU renderer with an automatic Canvas fallback, CAD ribbon, command line, layers, selection, grips and atomic undo/redo. No JavaScript framework, no CDN, no account, no remote drawing service.

Branch builds are not the live site: changes merge into `main` before GitHub Pages publishes them. This is an original Axion application, not an Autodesk product or a feature-complete AutoCAD replacement — the honest boundaries are stated in each section below.

**Current highlights:** parametric part modeling with an editable feature timeline, parametric and assembly constraints, configurable blocks, native B-rep modeling, rich MTEXT/fields/search, source-faithful DXF exchange, and a manufacturing annotation toolset — dimension text symbols, ISO 286 tolerance classes with numeric limit deviations, GOST-style roughness symbols, numbered position callouts, rotate-by-reference points and right-click command repeat. Each addition keeps native `.kcad` persistence, atomic undo/redo, clipboard support and static DXF export.

## Quick start

No runtime dependencies. The application needs only a browser; the server is pure Python standard library.

**Windows (new machine):**

```text
1. Install Python 3.10+ with "Add to PATH" ticked.
2. Run install.bat          (one-time: creates .venv, installs dev/test
                             deps, optionally downloads the LibreDWG
                             DWG codec and adds it to your user PATH)
3. Run start.bat            (serves the app and opens http://localhost:8000)
```

**macOS / Linux / any platform:**

```sh
python3 tools/serve.py --open   # or: ./start.sh
```

Open `http://localhost:8000/`. The server binds to localhost only.

`install.bat` and the venv are tooling-only (tests, build, DWG codec). The application itself runs without any pip/npm package; `python3 tools/serve.py` alone is enough. The optional local B-rep kernel is installed separately, with `requirements-kernel.txt` — see [Native B-rep modeling](#native-b-rep-modeling).

The standalone `Axion.html` is built with `python3 tools/build.py` and can also be served by a static HTTPS host. WebGPU is used only if its adapter and pipelines initialize; otherwise Canvas rendering takes over, and the status bar shows the active renderer.

## Headless Python core

The `axion` package contains a pure-Python document model that works without a browser, a server or the CAD kernel:

```python
from axion.core import PartDocument, load, save

part = PartDocument(name="Bracket", units="mm")
save(part, "bracket.axprt")
document = load("bracket.axprt")
```

Native documents are ZIP archives with `manifest.json` and `document.json`; extensions are `.axprt` (part), `.axasm` (assembly) and `.axdrw` (drawing). Legacy `.kcad` files (versions 1–4) are opened through `migrate_kcad()` and keep their original record for later translation. See [docs/FORMATS.md](docs/FORMATS.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Core tests run with `python3 -m pytest`.

The local server also exposes a localhost-only JSON API for document create/open/save, command dispatch, geometry and rebuild; the browser client is `web/src/api-client.js`. See [docs/API.md](docs/API.md).

## Fusion-inspired interface

The workspace uses a flat, system-font UI with light-gray as the default theme. Settings (file menu or `SETTINGS`) switches between light and dark; `THEME` toggles quickly, and the choice is stored locally.

![Light workspace](previews/fusion-interface-light.png)

- **Ribbon:** `SOLID`, `PART`, `SURFACE`, `MESH`, `SKETCH`, `DRAFTING`, `ASSEMBLY`, `UTILITIES` tabs with `CREATE` / `MODIFY` / `CONSTRUCT` / `INSPECT` style groups, large labelled icons and small-command dropdowns. Hovering shows the command name, description and the exact command-line name. While a sketch tool is active, a contextual `FINISH SKETCH` tab appears. All legacy command locations remain registered, and no command was removed.
- **Browser:** collapsible model tree (Document Settings, Named Views, Origin reference views, Bodies, Sketches by layer, Components, Constraints) with eye visibility toggles, isolate/rename/delete/properties context menu, and selection that highlights real drawing objects. The Layers and Objects tabs remain available in the same panel.
- **ViewCube and navigation:** click faces, edges or corners for standard and isometric views, use the rotation arrows or Home; the bottom bar adds Look At, display settings and grid/snaps to Orbit/Pan/Zoom/Fit.
- **Timeline:** for ordinary documents a bottom strip built from real undo/redo history (click an operation to select its objects; double-click for an honest details dialog). For part documents the same widget shows the parametric feature list with suppress, rollback marker, error badges, drag reorder and double-click editing.
- **Right-click marking menu:** a radial wheel with Repeat, Undo, Move, Erase, Appearance and more, shown beside the classic text list.
- **Right-side command panel:** Extrude parameters (profile, direction, distance, operation) and the parametric part feature panels dock on the right with a debounced live viewport preview; the Properties panel continues to edit the selected object.

![Dark workspace](previews/fusion-interface-dark.png)

These screenshots are captured from the real offline standalone app with the Canvas compatibility renderer, not from a design mock-up. The interface is original to Axion and is not an Autodesk product.

## Workspaces

The selector at the left of the ribbon tabs switches between **Model**, **Drawing** and **Assembly**. Each workspace shows only its own ribbon tabs (see [docs/WORKSPACES.md](docs/WORKSPACES.md)); `UTILITIES` and the contextual `FINISH SKETCH` tab stay available. The choice is stored in local preferences and restored on startup; the first run opens Drawing, or Model for a project with 3D bodies, feature history or assembly constraints. Switching workspaces changes only the ribbon: commands typed at the command line or found with Ctrl+K still run in every workspace, and undo history and drawing data are untouched.

## Parametric part modeling

The `PART` ribbon tab adds an Inventor/Fusion-style workflow on top of the existing editor. `PART NEW` starts a part; `PART SKETCH` opens a dedicated sketch editor (rectangle/circle/line/point entities, constraints, named `dN` dimensions, Solve with the existing planar solver); `PART EDIT SKETCH` reopens it. Select closed profiles in the drawing and `PART EXTRUDE` turns them into a feature, or extrude a saved sketch directly. Sketches can live on XY/XZ/YZ, a work plane or a planar face — right-click a face for New Sketch / Work Plane from Face.

Features: extrude, revolve, sweep (`PART SWEEP`), loft (`PART LOFT`), hole (simple/counterbored/countersunk), fillet, chamfer, shell, rectangular and circular pattern, mirror, work plane and work axis. Later solids choose `new/join/cut/intersect`; the first solid has no boolean choice, and a cut lands in the body the tool actually meets. Rebuilds run in the local Python worker on exact OCCT B-rep topology: an early dimension edit or a feature inserted earlier in the tree rebinds fillets and sketch-on-face references via geometric fingerprints with owner and role, rather than raw indices; a failed feature is reported and skipped without destroying the model. A chained feature-list hash caches built states and rebuilds only from the first changed feature. Sweep sweeps a closed profile along a path sketch; loft builds through at least two ordered sketch profiles with `ruled`/`closed` options. Both reuse the same parameter expressions and `new/join/cut/intersect` operation as other native part features.

The existing bottom timeline becomes a feature list for part documents (drag to reorder, suppress, delete, double-click to edit, error badges, rollback marker) while other documents keep their undo-history timeline. `PART PARAMETERS` edits named expressions; `PART UNDO/REDO` covers feature-list edits. Face-level highlight and body/face/edge/vertex filters work on rebuilt native part bodies. Parts are saved in `.kcad` version 3 and older projects still load.

This needs the optional local kernel (`tools/serve.py` plus `requirements-kernel.txt`) to rebuild; without it a saved part opens read-only with its cached display mesh. STEP/IGES/BREP/STL export uses the existing native-solid commands on rebuilt bodies. The sketch editor does not yet add ARC entities (the rebuild engine supports them), and there is no sheet-metal, threads, CAM or FEA. See [docs/PART-MODELING.md](docs/PART-MODELING.md) for the workflow, naming strategy and honest limits.

## Everyday drafting (2D)

- **Geometry:** lines, polylines, rectangles, polygons, circles, arcs, ellipses, control-point splines, points, text, aligned dimensions, hatches.
- **Modify:** move/copy/rotate/scale/mirror/offset, trim/extend, fillet/chamfer, rectangular and polar arrays, join/explode, groups, and property editing — including assigning a layer from the ribbon layer select when a selection is active (like AutoCAD's layer control).
- **Command line:** `LINE 0,0 100,0 @0,80 ENTER`, `RECTANGLE 150,0 250,80`, `CIRCLE 200,40 20`, `FIT`. Ctrl+K searches commands; Ctrl+N/O/S create/open/save; Ctrl+Z/Y undo/redo; Enter finishes a path, Escape cancels.
- **View and snapping:** wheel zoom, middle-drag pan, Shift+middle-drag orbit; left-to-right selection contains, right-to-left crosses; F3/F7/F8/F9/F10 toggle object snap, grid, ortho, grid snap and polar tracking.

Example drawings (architectural and mechanical) ship in the app.

## Production drafting v2

The **Drafting** ribbon tab adds shared blocks and attributes, extra dimension modes and styles, associative hatch islands, leaders, editable tables, stretch/break/align, local reference snapshots, UCS, layouts and scaled output. Native project version 2 persists this metadata and still reads version 1 projects.

- `BLOCK` / `BINSERT` / `BEDIT` / `BCLOSE` author, place and edit shared geometry; `ATTEDIT` edits attribute definitions and per-instance values.
- Copy/paste across drawing tabs carries referenced definitions, layers and dimension styles.
- `DIMLINEAR` measures projected X/Y distance and can stay associated with selected line endpoints; `HATCHISLANDS` builds even-odd fills with nested holes and islands.
- `LAYOUT` stores paper dimensions in millimeters and viewport scale denominators; `PLOT` downloads SVG with physical page dimensions or opens a print preview (top-view output, not full paper-space editing; browser print scale must be 100%).

See [command-by-command review](docs/V2-REVIEW.md) for boundaries and known gaps.

## Manufacturing drafting

The **Drafting** ribbon tab adds machine-drawing annotations: dimension tolerances (`TOLERANCE`), four standard roughness symbols (`Ra 1.6` / `Ra 3.2` / `Ra 6.3` / `Ra 12.5`), numbered position callouts (`POSITION`) with circle/shelf and arrow/dot options, rotation by reference points (`ROTATEP`), and **Repeat: …** as the first item of the right-click menu (`REPEAT`).

The `TOLERANCE` dialog on a selected dimension now also edits the text around the measured value: quick buttons insert **⌀ Ø R □** before and **± °** after (any other affix can be typed directly). Enter an ISO 286 class such as `H7` or `g6` and enable **Show numeric limit deviations** to append the calculated limits, for example `⌀40 H7 (+0.025/0)`. The letter/grade stays at the full dimension text height; only the numeric deviations are drawn at 60%. Limits are computed from the measured nominal size and the drawing units via `src/iso286.js` (tables ported from [weiniuyun/fit-calculator](https://github.com/weiniuyun/fit-calculator), ISO 286); angular dimensions and unsupported classes simply omit the numbers. The same switch is available in the Properties panel as **Numeric deviations**.

Tolerances display to the right of the dimension or in parentheses, follow associative geometry, and participate in FIND/REPLACE; roughness marks use GOST-style proportions, orient by the surface normal and can be mirrored; callout numbers auto-increment and can host associative fields. All objects persist in `.kcad`, undo atomically, copy through the clipboard, edit in the Properties panel and export to DXF as static geometry. [Workflows and limits](docs/MANUFACTURING.md).

## Rich annotations: MTEXT, fields, search

- **MTEXT** creates native rich annotations (formatting fractions, paragraphs, masks, native columns, bidirectional runs) that persist through saves and undo; single-column DXF export stays genuine MTEXT. [MTEXT commands](docs/MTEXT.md).
- **FIELD** binds TEXT/MTEXT, leaders, position callouts, table cells and INSERT attributes to measurements, drawing/Custom properties, named parameters, aggregates and safe formulas; source edits update labels in the same undo step. Native-body quantity fields cover validated volume/area with unit conversion, and `FIELDTABLE` builds linked schedules. [Field authoring and schema](docs/FIELDS.md).
- **`FIND` / `REPLACE` / Ctrl+F** search visible annotation content (including dimension tolerances), preserve rich MTEXT controls during replacement, protect linked fields and locked objects, and group changes into one undo step. [Scopes and safety](docs/TEXT-SEARCH.md).

## Parametric sketching

The **Parametric** ribbon adds named expressions and maintained planar geometric/dimensional constraints. `PARAMDEMO` creates a fully constrained rectangle; edit `Width` in **Parameters** and `Height = Width * 0.6` follows. `SHOWCONSTRAINTS` toggles constraint bars; `CONSTRAINTS`, `PARAMETERS`, `SOLVE` and `CONSTRAINTMODE` manage the system.

A bounded **planar nonlinear solver**, not a 3D assembly engine: one saved plane per drawing, a fixed set of supported entity types, and stated variable/record limits. Equations persist in `.kcad`; ordinary DXF exchange carries evaluated geometry only. [Details and limits](docs/PARAMETRIC.md).

## Part modeling: sketches, planes, profiles

TASK-3 adds Inventor-style part sketching on top of the `PART` workflow. A part shows an **Origin** (XY/XZ/YZ planes, X/Y/Z axes, center point; XY→+Z, YZ→+X, XZ→+Y; hideable), a **model browser** (Origin, Sketches, Features, Work features), and a **Create Sketch** command that picks an origin plane, work plane or **planar face**, animates **Look At** to the plane, and enters a contextual **PART SKETCH** mode (Finish Sketch; `S` create, `F6` look-at, `Esc` cancel; one undo per sketch action). In-sketch drawing reuses 2D geometry; **snaps/inference** work on arbitrary planes (endpoint/midpoint/center/intersection/nearest/perpendicular/tangent/quadrant/origin + alignment + dynamic input); **construction** geometry is dashed and ignored for profiles. 

Sketch geometry uses the existing bounded **2D constraint solver** (`src/constraints.js`): geometric + dimensional constraints, **Smooth (G2)**, **`D` General Dimension** with driving + **driven (reference)** + expressions/`dN`, sketch status **Fully constrained / Under-constrained N DOF**, drag-with-solver (conflicts rejected before commit), and **Project Geometry / Project Cut Edges** as linked reference. **Profiles**: closed regions, nested holes, and **regions between crossing lines** (kernel planar decomposition); construction/reference ignored. **Extrude** (multi-profile, direction one/both/symmetric/two-distances, output new/join/cut/intersect, taper, extents), **Revolve**, **Hole**, **Fillet**, **Chamfer**, **Shell**, **Pattern/Mirror** reuse the feature history; editing a sketch recomputes dependents in one undo; a missing profile is an error, not silently deleted. **Sketch on face** uses fingerprints with honest **no-persistent-topological-naming** limits. 

**No Drawing-workspace changes.** Sketching, planes, constraints and dimensions work **offline**; **creating solids needs the optional native kernel** (`python3 tools/serve.py`, `requirements-kernel.txt`) else a clear **kernel unavailable** message; saved bodies stay viewable; `.kcad` v1/v2/v3 load; `Axion.html` opens by double-click. `Ctrl+K` lists commands. See [docs/SKETCH-WORKFLOW.md](docs/SKETCH-WORKFLOW.md) and [docs/SKETCH-SHORTCUTS.md](docs/SKETCH-SHORTCUTS.md).

## Configurable blocks

The **Blocks** ribbon adds typed instance parameters, safe derived expressions, lookup tables, visibility states, flip/move/stretch/rotate/scale and rectangular-array actions. `DYNAMICDEMO` opens two configurable fabrication plates; `BRESET`, `BDEFINE` and `BACTION` author behavior; `BLOOKUPMATCH` matches a lookup row; polar array actions sweep arbitrary 3D axes. `BEDIT`-time polar stretch is covered by [POLAR-STRETCH.md](docs/POLAR-STRETCH.md).

Members render with their own layer/color/line properties plus ByBlock inheritance. DXF exports evaluated static variants, **not** proprietary AutoCAD dynamic-block actions. [Workflows and limits](docs/DYNAMIC-BLOCKS.md), and [polar blocks and lookup matching](docs/POLAR-BLOCKS.md).

## Native B-rep modeling

The **Solids** ribbon adds an optional local **OpenCascade** kernel through CadQuery (`requirements-kernel.txt`, Python 3.11+). It is not ACIS and does not read/write SAT/SAB — for planar SAT/SAB exchange see [ACIS exchange](#planar-acis-exchange).

```sh
python3 -m pip install -r requirements-kernel.txt
python3 tools/serve.py --open
```

Box/cylinder/cone/sphere/torus, extrude (including inner wires), revolve, loft and sweep, boolean union/subtract/intersect, fillet/chamfer, shell, section and affine transforms operate on real B-rep topology, with STEP/IGES/BREP exchange. Invalid results reject before an undoable change is committed; existing meshes are never silently upgraded to exact solids.

`XEDGES`, `SECTIONCURVES` and `INTERFERE`/`CLEARANCE` extend workflows: [native curves](docs/NATIVE-CURVES.md) and [material interference](docs/NATIVE-ANALYSIS.md).

Projects retain native BREP bytes and transformations; the display mesh renders on GitHub Pages without the engine, while native computation and exchange require the local server. `SOLIDINFO` reports native topology and mass properties; `SOLIDDETACH` converts a native object to a plain editable mesh; undo restores it. See [native modeling details](docs/NATIVE-SOLIDS.md).

## Assembly constraints

The **Assembly** ribbon adds world-XYZ geometric and dimensional constraints and rigid poses for meshes, native B-rep bodies and block references. Hinge, slider, coaxial, plane and fastened mates coexist with the planar solver on disjoint geometry; `3DASSEMBLY` opens a parameter-driven lift example, `JOINTLIMITS`/`DRIVEJOINT` add travel limits and drivers with transactional rollback. Failed solves roll back atomically. This is a bounded numerical solver, not a general deformable/contact engine. [Spatial constraints](docs/SPATIAL-CONSTRAINTS.md), [joint limits](docs/JOINT-LIMITS.md).

## File exchange and fidelity

- **Native `.kcad` projects** retain supported editable objects and production metadata (not undo history). The Exchange ribbon (`SOURCEORIGINAL`, `SOURCEINFO`, `DXFSAVE`, `DXFEXPORT`, `DXFBINARY`) opens DXF files with the entire original preserved — including unknown records and LibreDWG-style `999` comments — alongside editable supported geometry. Guarded DXF saves patch supported edits while keeping other records; unsupported changes refuse rather than silently discard content. [Source documents](docs/SOURCE-DOCUMENTS.md).
- **DXF:** reads ASCII and binary DXF; compatibility export writes the supported AC1015/R2000 subset. New table/leader and non-linear dimension modes export as display geometry; UCS, associations and layouts are native-only; unsupported imports are reported.
- **DWG** requires separately installed GNU LibreDWG `dwg2dxf`/`dxf2dwg` and the local server (`install.bat` can set this up). The bridge is not available on GitHub Pages; codecs are never bundled; the supported DXF subset remains the fidelity bottleneck even with a codec.
- **Output:** PNG viewport capture, SVG vector and layout pages, PLOT previews.
- **Fonts:** user-provided SHX/SHP stroke fonts render as real stroke geometry; text referencing fonts missing from the file (including Cyrillic SHX styles) falls back to a clearly reported substitute font instead of dropping content; outline fonts use browser text shaping. Font files are neither bundled nor uploaded, and missing glyphs are reported. [Font workflows](docs/FONTS.md).

Baseline 3D tools produce **polygon meshes** (primitives, extrude/revolve, BSP mesh booleans, sections), not exact analytic models — check exported parts independently before manufacturing.

## Limits

- **Document types (Task 1):** every document has doc.type: part, ssembly, drawing, or drawing2d (legacy). File > New > Part (Ctrl+N,P) / Assembly / Drawing / 2D Drawing (legacy). Each document keeps its own undo-stack, camera and timeline; switching tabs does not lose them. The ribbon depends on document type; unavailable buttons are disabled with a Недоступно в <Type> tooltip, never removed. Legacy NEW / PARTNEW commands are unchanged.
- **.kcad:** writes **version 4** with documentType; version 1, 2, 3 files still open and are migrated (feature history → part, assembly constraints → ssembly, otherwise drawing2d). Unknown fields are ignored; unknown documentType falls back safely. Native (non-part) documents carry no part.
- **Undo:** per-document, 80 snapshots / 32 MB, not persisted. Parametric parts additionally expose feature-list history and End of part.
- **Camera:** one active viewport camera; per-document snapshot saved/restored on tab switch and in .kcad.
- **No frameworks / no CDN; WebGPU + Canvas fallback renderer is unchanged.**

## Tests and build

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m playwright install chromium
python3 tools/verify.py --previews
```

- Set `CHROMIUM_PATH` when Chromium is not at `/usr/bin/chromium`, and `AXION_TEST_URL=http://localhost:8642/` to test a served application instead of the standalone HTML. Fresh results land in `tests/results/`; `build-info.json` is generated during verification.
- Playwright and ezdxf are test-only; CadQuery is an optional local modeling dependency, never downloaded by the browser.
- Plain-Node suites (`tests/*.test.js`, run with `node tests/<name>.test.js`) cover fonts, mtext, constraints, blocks, manufacturing annotations, ISO 286 limit deviations and the 60% tolerance text height (`tests/tolerance-height.test.js`), and more; `tests/*.browser.py` drive the real UI through Playwright, and ezdxf audit scripts independently verify DXF exchange. The native browser suite exercises the actual localhost worker.

## Source layout

| Path | Role |
| --- | --- |
| `src/math.js`, `geometry.js`, `model.js`, `csg.js`, `exchange.js`, `renderer.js` | Core geometry, persistence, rendering |
| `src/production.js` (+ `-ui.js`) | Persistent drafting objects (v2) |
| `src/iso286.js` | ISO 286 standard tolerance and limit-deviation tables used by dimension tolerances |
| `src/kernel.js`, `native-*.js` (optional) | Local B-rep kernel bridge and ACIS adapters |
| `src/constraints.js`, `spatial-constraints.js`, `dynamic-blocks.js` | Solver and block engines |
| `src/part-document.js`, `part-sketches.js`, `part-sketch-ui.js`, `part-ui.js`; `tools/part_model.py`, `part_sketch.py`, `part_worker.py` | Parametric part documents, sketch editor, rebuild engine and local worker |
| `src/part-sketch-mode.js`, `part-sketch-draw.js`, `part-sketch-constrain.js`, `part-sketch-features.js` | TASK-3 Inventor-style part sketching: Origin + plane picking + sketch mode + Look At; snaps/inference + construction + dynamic input; constraints + `D` + driven + DOF + project; profiles + Extrude/Revolve + sketch-feature link |
| `src/fonts.js`, `mtext.js`, `fields.js`, `source-document.js`, `text-search.js` | Fonts, rich text, fields, source fidelity |
| `src/ui.js`, `app.js` | UI and editing workflows |
| `tools/serve.py` | Local server and optional DWG codec bridge |
| `tools/build.py` | Standalone `Axion.html` build |
| `tests/` | Core, browser (Playwright), node and ezdxf audit suites |

## Documentation index

Core workflows: [V2 review](docs/V2-REVIEW.md) · [Manufacturing](docs/MANUFACTURING.md) · [Parametric](docs/PARAMETRIC.md) · [Parametric part modeling](docs/PART-MODELING.md) · [Part modeling plan](docs/PART-MODELING-PLAN.md) · [Dynamic blocks](docs/DYNAMIC-BLOCKS.md) · [Polar blocks](docs/POLAR-BLOCKS.md) · [Polar stretch](docs/POLAR-STRETCH.md) · [Native solids](docs/NATIVE-SOLIDS.md) · [Native curves](docs/NATIVE-CURVES.md) · [Native analysis](docs/NATIVE-ANALYSIS.md) · [Native editing](docs/NATIVE-EDITING.md) · [Spatial constraints](docs/SPATIAL-CONSTRAINTS.md) · [Joint limits](docs/JOINT-LIMITS.md) · [Part sketching (TASK-3)](docs/SKETCH-WORKFLOW.md) · [Sketch shortcuts](docs/SKETCH-SHORTCUTS.md) · [Sketch workflow analysis](docs/SKETCH-WORKFLOW-ANALYSIS.md)

Data and fidelity: [Source documents](docs/SOURCE-DOCUMENTS.md) · [Exchange fidelity](docs/EXCHANGE-FIDELITY.md) · [ACIS exchange](docs/ACIS-EXCHANGE.md) · [MTEXT](docs/MTEXT.md) · [Fields](docs/FIELDS.md) · [Insert fields](docs/INSERT-FIELDS.md) · [Text search](docs/TEXT-SEARCH.md) · [Fonts](docs/FONTS.md) · [Feature matrix](docs/FEATURE-MATRIX.md) · [Productivity](docs/PRODUCTIVITY.md) · [Productivity integration](docs/PRODUCTIVITY-INTEGRATION.md)

## License

The application source is MIT licensed. Optional third-party tools (CadQuery/OpenCascade, GNU LibreDWG) keep their own licenses and are never downloaded or bundled by the application. The ISO 286 tolerance tables in `src/iso286.js` are ported from [weiniuyun/fit-calculator](https://github.com/weiniuyun/fit-calculator). The persistent-naming, prefix-cache and failure-containment ideas in the parametric part engine are adapted from [Artis-98/inventcraft](https://github.com/Artis-98/inventcraft) (MIT, Copyright (c) 2026 SIA IITEG) — see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
