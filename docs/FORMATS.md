# Axion File Formats

This document is the normative specification for Axion document files.
Implementation status is tracked in `AXION_MIGRATION.md`.

## 1. Native documents

Every native Axion document is a ZIP archive with at least two entries:

```
manifest.json       required
document.json       required
thumbnail.png       optional, 256x256 or 512x512
```

Unknown entries and unknown fields inside the JSON files must be ignored on
load so that a newer application can add data without breaking older readers.
A `schemaVersion` greater than the reader supports is a hard error with a
clear message; it must never be silently downgraded.

### 1.1 `manifest.json`

```json
{
  "format": "axion",
  "type": "part",
  "schemaVersion": 1,
  "uuid": "550e8400-e29b-41d4-a716-446655440000",
  "units": "mm",
  "created": "2026-12-03T10:00:00Z",
  "modified": "2026-12-03T12:30:00Z",
  "application": "Axion",
  "applicationVersion": "0.1.0"
}
```

| Field | Type | Notes |
|-------|------|-------|
| `format` | string | Always `"axion"`. |
| `type` | `"part"` \| `"assembly"` \| `"drawing"` | Must match `document.json`. |
| `schemaVersion` | integer | Starts at 1. |
| `uuid` | string | RFC 4122 UUID of the document. |
| `units` | string | Document length unit, for example `"mm"`. |
| `created`, `modified` | string | ISO 8601 UTC timestamps. |
| `application`, `applicationVersion` | string | Producer information. |

### 1.2 `document.json`

Contains the full serializable state of the document. Its shape depends on
`manifest.type` and is versioned by `manifest.schemaVersion`.

Every document shares these fields:

```json
{
  "uuid": "550e8400-e29b-41d4-a716-446655440000",
  "name": "Bracket",
  "units": "mm",
  "metadata": { "title": "", "author": "", "description": "", "custom": {} },
  "schemaVersion": 1
}
```

Part documents add the feature history, sketches, parameters and cached
display/solid bodies. Assembly documents add component instances and
constraints. Drawing documents add sheets, views and annotations.

### 1.3 Extensions

| Extension | Document type | Contents |
|-----------|---------------|----------|
| `.axprt` | Part | Feature history, sketches, parameters, solid bodies |
| `.axasm` | Assembly | Component instances, assembly constraints |
| `.axdrw` | Drawing | Sheets, projected/section views, annotations |

The extension is a hint, not the source of truth: `manifest.type` decides how
a file is opened.

## 2. Editor save/load behaviour

The editor saves native formats by default. A new Part is written as `.axprt`,
an Assembly as `.axasm`, and a Drawing as `.axdrw`. The ZIP container is built
by `web/src/native-format.js`, which mirrors `axion.core.formats.common`; the
Python core remains the authority for the schema, and files written by either
side are readable by the other (see `tests/native-format.test.js` and
`tests/core/test_native_frontend.py`).

Opening `.kcad` files is still supported through `migrate_kcad()`. Saving an
opened legacy document uses the matching native extension. A legacy `.kcad`
export remains available as an explicit `Save legacy .kcad` command during the
transition; it is never the default.

## 3. Legacy `.kcad` documents

The editor's original format is `.kcad` JSON (versions 1–4) with
`format: "kestrel-cad"`. This identifier is part of the on-disk contract and
**must remain unchanged** so existing files keep loading during the migration.

Rules for the transition:

1. All `.kcad` versions 1–4 remain readable.
2. Opening a `.kcad` file runs `migrate_kcad()` and produces an in-memory Axion
   document.
3. The first save of a migrated document offers (or automatically uses) the
   matching new extension and native ZIP layout.
4. Export back to `.kcad` may be kept during the transition and removed only
   after the new formats are proven in production.

The detailed mapping from `.kcad` fields to the new schemas belongs in
`docs/MIGRATION.md` and will be written together with `migrate_kcad()` in
Phase 1.
