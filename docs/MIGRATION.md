# Migration

This document explains how legacy documents become Axion documents.

## `.kcad` → native Axion formats

Legacy `.kcad` projects (versions 1–4, `format: "kestrel-cad"`) are opened
through `axion.core.migrate_kcad()`. Migration is structural and
non-destructive:

- **Read:** the legacy JSON record is parsed and validated; `version` must be
  1–4. Unknown legacy fields are ignored for the in-memory model.
- **Type:** `documentType` / `type` selects `part`, `assembly` or `drawing`;
  `drawing2d` counts as a drawing. When absent, part history
  (`part.features`) or spatial constraints imply `part` / `assembly`.
- **Mapping:**
  - Part: `part.features`, `part.sketches`, `part.parameters`,
    `part.workFeatures`, cached solid bodies and `sourceDocument`.
  - Assembly: component instances, `production.spatial.constraints`,
    `production` parameters and spatial entities.
  - Drawing: `entities`, `layers`, `production`, sheets/layouts, views,
    annotation entities and `sourceDocument`.
- **Nothing is lost:** the complete original record is retained in
  `data.legacy`, so a later phase can translate fields precisely. Unit, name
  and camera are carried over.
- **Save:** a migrated document saves as a native ZIP `.axprt` / `.axasm` /
  `.axdrw`. The legacy identifier `kestrel-cad` is kept inside `data.legacy`
  for compatibility; it is not rewritten.

The on-disk `.kcad` contract (`format: "kestrel-cad"`, versions 1–4) is **not**
changed by this migration, so existing files keep loading in the current
editor during the transition.

## Compatibility

Phase 5 removed the temporary shims. The remaining intentional compatibility is
about **on-disk data**, not API names:

- Legacy `.kcad` projects (versions 1-4, `format: "kestrel-cad"`) still load;
  `kestrel-cad` is a format identifier, not a brand.
- Legacy generated label `KESTREL_EVAL_` is retained inside saved
  dynamic-block data.
- `/src/` + `/styles/` static aliases and `/` -> `/web/index.html` remain stable
  routes on the local server.
- `axion.*` localStorage keys are used; legacy `kestrel.*` values are not read
  after migration.
