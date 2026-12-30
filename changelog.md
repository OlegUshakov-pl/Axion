# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/). English only.

## Unreleased — Version tracking

### Added

- **VERSION.md**: single-line `Version X.YY` file tracking the project version;
  `tools/bump_version.py` increments it by 0.01 on every commit via a
  `pre-commit` hook (`tools/hooks/pre-commit`, wired through `core.hooksPath`),
  staging the updated file with the commit.

## Unreleased — KestrelCAD → Axion

### Added

- **Timeline panel**: separate vertical Timeline (feature history) with
  `toggle-timeline`, persisted `timelineLayout`; synced selection with Browser.
- **Correct Sketch → Finish Sketch → Feature**: canonical `sketch.start`,
  `sketch.finish`, `sketch.edit`; creating a sketch adds a `{type:'sketch'}`
  construction feature in the same undo step; **Finish Sketch** (ribbon,
  right-click, F6) rebuilds dependents and marks lost profiles; consumed
  sketches stay visible and referenced by id; `axion.core.sketch.SketchSession`.
- **Assemblies**: `AssemblyDocument` component `path` stored as a relative
  POSIX path with absolute-path/`..` rejection, duplicate-id and
  constraint-reference validation, `resolve_paths`/`normalize_paths`, broken
  links reported; `.axasm` `load_assembly`/`save_assembly_document`; basic
  constraints **Mate** (`assembly-mate`, plane-mate), **Flush**
  (`assembly-flush`, same-direction), **Coincident** (`assembly-coincident`),
  **Concentric** (`assembly-concentric`, coaxial), **Angle**
  (`assembly-angle`), **Fixed / Ground** (`assembly-ground`, fixed-entity);
  Browser components + constraints.
- **Command line hidden by default**: the AutoCAD-style command line is an
  optional power-user panel; toggle it via **Show Command Line**
  (`toggle-command-line`, COMMANDLINE) in UTILITIES/HELP ▸ Command line or
  Settings, persisted in `axion.preferences`; internal command dispatch
  (`Axion.Commands`) and `Ctrl+K` are unaffected.
- **Context-sensitive ribbon + menu cleanup**: only tabs relevant to the active
  document type are shown (Part→Model, Drawing→Drawing, Assembly→Assembly) plus
  a shared **HELP** tab; File ▸ New lists **Drawing, Part, Assembly** in that
  order; removed “2D Drawing (legacy)” and duplicate legacy entries; disabled
  controls now show English tooltips.
- **Help ▸ About**: Utilities/HELP ▸ **About** shows application name, version,
  MIT license and repository link; **version is read from `pyproject.toml` as
  the single source of truth** (`axion.__version__`, `GET /api/health`, and
  build-time injection `window.AXION_VERSION` in `tools/build.py`); no
  hardcoded version duplicates remain.
- **Native formats are now the default in the editor**: Save writes `.axprt`,
  `.axasm` or `.axdrw` according to the active document type; native files can
  be reopened directly. `.kcad` is available only as an explicit legacy export.
  The client container (`web/src/native-format.js`) is schema-compatible with
  `axion.core.formats` and covered by round-trip tests on both sides.
- Project renamed **KestrelCAD → Axion**; `Kestrel CAD`/`KESTREL CAD` UI strings,
  the `Kestrel` JS namespace, `kestrel.*` localStorage keys, `X-Kestrel-Client`,
  `KESTREL_*` env vars and `Kestrel-CAD.html` replaced with `Axion`, `axion.*`,
  `X-Axion-Client`, `AXION_*` and `Axion.html`.
- **Pure-Python `axion.core`** package: `Document`, `PartDocument`,
  `AssemblyDocument`, `DrawingDocument`, `save`, `load`, `migrate_kcad`, kernel
  wrapper and graceful no-kernel degradation.
- **Native formats** `.axprt` / `.axasm` / `.axdrw`: ZIP with `manifest.json`
  (`format`, `type`, `schemaVersion`, `uuid`, `units`, timestamps, app/version),
  `document.json`, optional `thumbnail.png`; `schemaVersion` handling; unknown
  fields ignored; newer schema → hard error; round-trip tests.
- **Legacy `.kcad` migration** v1–v4; `kestrel-cad` identifier retained; full
  legacy record preserved in `data.legacy`; saves to native formats.
- **Part feature history** in core + rebuild (`axion.core.part.features`,
  `feature_objects`, `rebuild`): `Extrude`, `Revolve`, `Hole`, `Fillet`,
  `Chamfer`, `Shell`, `Pattern`, `Mirror`, `Sweep`, `Loft`, `Box`, `Cut`,
  construction; typed `ExtrudeFeature`, `RevolveFeature`, `HoleFeature`,
  `FilletFeature`, `ChamferFeature`, `ShellFeature`.
- **Sketch model + pure-Python constraint solver** (`axion.core.sketch`):
  `Sketch`, `SketchEntity`, safe expression evaluator, parameter resolution,
  bounded Levenberg–Marquardt, rank/DOF, conflicts, atomic apply.
- **Work features** `WorkPlane`, `WorkAxis`, origin frames, `plane_from_face`.
- **Assembly constraints** model + validation (23 mate types, joints, refs).
- **Drawing views** + real OCCT HLR (`HLRBRep_Algo`) and planar section;
  `DrawingView`.
- **BOM + balloons** `BOM`, `BOMEntry`, `Balloon`, `build_bom`, `auto_number`.
- **Manufacturing annotations** `Annotation`, `DimensionAnnotation`, `Tolerance`,
  `RoughnessAnnotation`, `PositionCallout`, `LeaderAnnotation`, `MTextAnnotation`,
  `HatchAnnotation`.
- **Local JSON API** `axion.server`: `/api/health`, `/api/geometry`,
  `/api/document/new|open|save`, `/api/command`, `/api/rebuild`,
  `/api/view/project`, `/api/view/section`; localhost-only + security checks;
  `docs/API.md`. `X-Axion-Client`.
- **Frontend**: `web/` layout, single `K.Commands` dispatcher, `commands-base.js`,
  `document-state.js`, `document.js`, `browser.js`, `timeline.js`,
  `properties.js`, `ribbon.js`, `viewport.js`, `api-client.js`, `Axion.Api`.
- **One-command setup** `install.sh` (POSIX) / `install.bat` (Windows).
- **Tests**: `tests/core/` pytest suite (114), `tests/api.test.py`,
  `tests/api-client.test.js`, `tests/commands.test.js`,
  `tests/document-state.test.js`; `pytest` in `tools/verify.py`.
- **Docs**: `docs/FORMATS.md`, `docs/ARCHITECTURE.md`, `docs/API.md`,
  `docs/MIGRATION.md`, `pyproject.toml`.
- Regenerated `previews/` screenshots for the Axion branding.
- **TASK-3: 3-plane sketch picker** — after `New Part` the user explicitly picks one
  of three origin planes (`origin_xy`, `origin_yz`, `origin_xz`) via a single
  `PartPlanePicker` component used by ribbon, right-click, viewport and Browser.
  Plane choice is visible in sketch header / Browser / Properties and persisted
  in `document.json` (`plane.type`, `origin`, `normal`, `x_axis`, `y_axis`);
  Save → Close → Reopen restores the same plane. Changing the plane after
  geometry is disabled with a reason. Kernel OCCT (`cadquery==2.8.0`, `OCP
  7.9.3.1`) installed in `.venv` (Python 3.14.8); all 354 `pytest tests/core/`
  pass.

### Changed

- Frontend moved from root `src/` + `index.html` to `web/src/`, `web/index.html`,
  `web/styles/style.css`; build/server/tests/CI paths updated.
- `app.js` split into smaller modules; base command handler extracted.
- Server `tools/serve.py` evolved and refactored to use `axion.server.security`.

### Removed

- Vendored `inventcraft/` reference project (attribution kept in
  `THIRD-PARTY-NOTICES.md`).
- Temporary compatibility shims (`Kestrel`, `kestrel`, `X-Kestrel-Client`,
  `KESTREL_*`, legacy localStorage reads).
- Dead code from the audit (`installAdvancedUI`, `part-sketch-shortcuts.js`,
  duplicate exports, `font_engine.py` allowlist).
- Stray `null`, `image.png`, `verify_output.txt`, `audit.md`, generated caches.

### Compatibility (intentional)

- `.kcad` v1–v4 still open; `format: "kestrel-cad"` unchanged.
- `KESTREL_EVAL_` legacy label retained in saved dynamic-block data.
- `/src/`, `/styles/`, `/`→`/web/index.html` stable server aliases.
