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

## Compatibility aliases

Temporary aliases are marked `TODO: remove after migration`:

- JavaScript global `Kestrel` → `Axion`, instance `kestrel` → `axion`.
- `X-Kestrel-Client` header → `X-Axion-Client`.
- `KESTREL_*` env vars → `AXION_*`; legacy `X-Kestrel`/`KESTREL_` still read.
- `kestrel.*` localStorage keys → `axion.*`, old values read once.
- Legacy generated label `KESTREL_EVAL_`, `/src/` + `/styles/` server aliases.
