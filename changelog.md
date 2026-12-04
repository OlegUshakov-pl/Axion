# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/). English only.

## Unreleased — KestrelCAD → Axion

### Added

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
