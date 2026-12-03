# Axion

![Axion](./previews/axion-2d-light.png)
![Axion](./previews/axion-2d-dark.png)

A fork of [wieslawsoltes/KestrelCAD](https://github.com/wieslawsoltes/KestrelCAD).

Local-first 2D drafting and 3D modeling in plain HTML, CSS and JavaScript. A custom WebGPU renderer with automatic Canvas fallback, a CAD ribbon, command line, layers, selection, grips and atomic undo/redo. No JavaScript framework, no CDN, no account, no remote drawing service. Axion is an original application, not an Autodesk product or a feature-complete AutoCAD replacement — honest boundaries are noted in [docs](docs/) and [changelog](changelog.md).

## Quick start

No runtime dependencies. The application needs only a browser; the server is pure Python standard library.

**Windows:** `install.bat` (one-time setup) then `start.bat`.
**macOS / Linux:** `./install.sh` (one-command dev setup) then `./start.sh`.
**Any platform, already set up:** `python3 tools/serve.py --open` → open `http://localhost:8000/`. The server binds to localhost only.

The application itself runs without any pip/npm package; `python3 tools/serve.py` alone is enough. The optional local **OpenCascade** B-rep kernel is installed separately with `requirements-kernel.txt`. The standalone `Axion.html` is built with `python3 tools/build.py` and opens by double-click. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Headless Python core

The `axion` package is a pure-Python document model that works without a browser, server or CAD kernel:

```python
from axion.core import PartDocument, AssemblyDocument, DrawingDocument, load, save, migrate_kcad

part = PartDocument(name="Bracket", units="mm")
save(part, "bracket.axprt")
document = load("bracket.axprt")
```

Native documents are ZIP archives with `manifest.json` + `document.json`; extensions are `.axprt` (part), `.axasm` (assembly), `.axdrw` (drawing). Legacy `.kcad` v1–v4 open through `migrate_kcad()`. Core tests run with `python3 -m pytest`. See [docs/FORMATS.md](docs/FORMATS.md), [docs/MIGRATION.md](docs/MIGRATION.md).

The local server exposes a localhost-only JSON API (`/api/health`, `/api/geometry`, `/api/document/new|open|save`, `/api/command`, `/api/rebuild`, `/api/view/project`, `/api/view/section`); the browser client is `web/src/api-client.js`. See [docs/API.md](docs/API.md).

## Highlights

- **Fusion-inspired UI:** contextual ribbon, Browser tree, ViewCube, Timeline (undo history / parametric feature list), Properties, marking menu, **single command dispatcher** (`Axion.Commands`). Light/dark. See [docs/WORKSPACES.md](docs/WORKSPACES.md), [docs/VIEWCUBE.md](docs/VIEWCUBE.md).
- **Parametric part modeling:** `PART` workflow — sketch on origin/work-plane/planar face, Extrude, Revolve, Hole, Fillet, Chamfer, Shell, Pattern/Mirror, Sweep, Loft, work planes/axes, named expressions, feature timeline, `new/join/cut/intersect`, feature-list rollback. Rebuild uses exact OCCT B-rep when the optional kernel is installed; failed features are reported without destroying the model. See [docs/PART-MODELING.md](docs/PART-MODELING.md), [docs/FEATURE-HISTORY.md](docs/FEATURE-HISTORY.md), [docs/SKETCH-WORKFLOW.md](docs/SKETCH-WORKFLOW.md), [docs/SKETCH-SHORTCUTS.md](docs/SKETCH-SHORTCUTS.md).
- **2D drafting:** lines, polylines, rectangles, polygons, circles, arcs, ellipses, splines, points, text, dimensions, hatches; move/copy/rotate/scale/mirror/offset, trim/extend, fillet/chamfer, arrays, groups; command line (`LINE 0,0 100,0 @0,80 ENTER`); snapping/ortho/polar; UCS, layouts, shared blocks/dynamic blocks.
- **Manufacturing:** ISO 286 tolerances with numeric limit deviations, GOST-style roughness, numbered position callouts, `TOLERANCE`, `ROTATEP`, `REPEAT`.
- **Rich annotations:** native MTEXT, fields, `FIND`/`REPLACE`, linked schedules.
- **Native B-rep modeling:** optional OpenCascade; STEP/IGES/BREP/STL export; source-faithful DXF exchange (ASCII + binary); DWG via separate GNU LibreDWG. `.kcad` v1–v4.
- **Assembly constraints:** world-XYZ mates, hinge/slider/coaxial/plane/fastened, joint limits + drivers, transactional rollback.
- **Drawing:** sheets, projected/section views, OCCT HLR, BOM + numbered balloons.

## Tests and build

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m playwright install chromium
python3 tools/verify.py --previews          # full suite + rebuild + evidence
python3 -m pytest tests/core                # headless core only
python3 tools/build.py                       # standalone Axion.html
python3 tools/serve.py --open                # local server
```

`verify.py` runs every `tests/*.test.js`, `*.test.py`, `*.browser.py`, `*_interop.py`, `tests/core` pytest, and rebuilds. `CHROMIUM_PATH` and `AXION_TEST_URL` are honored. Results in `tests/results/`; `build-info.json` is generated. `install.sh`/`install.bat` provide one-command setup.

## Source layout

- `axion/core/` — pure-Python headless core (documents, features, sketch solver, kernel, formats)
- `axion/server/` — local-only JSON API (`security`, `api`, `app`)
- `web/` — thin frontend (`index.html`, `src/`, `styles/`), `api-client.js`, `commands.js`, `document-state.js`, …
- `tools/` — build, local server, native workers, verification
- `tests/`, `docs/`, `examples/`, `third_party/`, `previews/`
- `docs/FORMATS.md`, `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/MIGRATION.md`, `AXION_MIGRATION.md`, `changelog.md`

## Documentation

- **Architecture & formats:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/FORMATS.md](docs/FORMATS.md), [docs/MIGRATION.md](docs/MIGRATION.md), [docs/API.md](docs/API.md)
- **Modeling:** [docs/PART-MODELING.md](docs/PART-MODELING.md), [docs/PART-MODELING-PLAN.md](docs/PART-MODELING-PLAN.md), [docs/SKETCH-WORKFLOW.md](docs/SKETCH-WORKFLOW.md), [docs/SKETCH-SHORTCUTS.md](docs/SKETCH-SHORTCUTS.md), [docs/FEATURE-HISTORY.md](docs/FEATURE-HISTORY.md)
- **Production drafting:** [docs/V2-REVIEW.md](docs/V2-REVIEW.md), [docs/SKETCH-WORKFLOW-ANALYSIS.md](docs/SKETCH-WORKFLOW-ANALYSIS.md)
- **Analysis (historical):** [docs/DRAWING-ASSEMBLY-ANALYSIS.md](docs/DRAWING-ASSEMBLY-ANALYSIS.md), [docs/INVENTCRAFT-ANALYSIS.md](docs/INVENTCRAFT-ANALYSIS.md)
- **Changelog:** [changelog.md](changelog.md)
- **Full history:** `docs/`, `AXION_MIGRATION.md`

## License

MIT licensed source. Optional third-party tools (CadQuery/OpenCascade, GNU LibreDWG) keep their own licenses and are never downloaded or bundled. ISO 286 tables in `web/src/iso286.js` are ported from [weiniuyun/fit-calculator](https://github.com/weiniuyun/fit-calculator); part-engine ideas adapted from [Artis-98/inventcraft](https://github.com/Artis-98/inventcraft). See [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
