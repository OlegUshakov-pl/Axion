# Feature history (Phase 2)

## Data model

KestrelCAD keeps a single parametric part history inside the `.kcad` document;
it does not create a second history for this feature. A `PartDocument`
(`src/part-document.js`) serializes `part.version`, `name`, `parameters`,
`sketches`, `features`, and `rollbackIndex`. Rebuilt display `MESH` bodies and
their OCCT BREP (`entity.solid`) are derived artifacts stored beside the
history; if the local kernel is absent the saved display mesh is still shown.

Feature rows are plain JSON objects:

```json
{ "id": "f1", "type": "extrude", "name": "Base extrude",
  "suppressed": false, "params": { "sketch": "sk1", "distance": "w/2", "operation": "new" } }
```

`id` is stable and never edited. `name` is display text. `params` uses strings
or numbers; numeric-looking strings are evaluated with `K.Expressions` using
`part.parameters` (`[{name, expression}]`). Sketch/profile references live in
`params`; face/edge references are `{id, fingerprint}` or raw-index fallback,
see `docs/PART-MODELING.md` persistent naming. Feature `id` is stable across
rename, reorder, suppress, rollback; owner/role uses `id`, never display name.

**Named parameters are not a second system.** `PART PARAMETERS`
(`partParameterDialog()`) edits `part.parameters` and adds new named expressions
using `PartDocument.setParameter()`; `PartDocument.scope()` evaluates
`K.Expressions.parameters`. Feature numeric fields accept the same bounded
expression grammar (`w`, `w/2`, `d1 + 1`, `sin(pi/2)`, `sin(30*deg)`, …); numeric
strings stay strings in JSON and are resolved on the Python side by
`tools/part_model.resolve()`, exactly as `K.Expressions` evaluates them in the
browser. `PartDocument.dimension()` keeps hoisting sketch dimensions to `dN`.
Editing a feature parameter uses `partSnapshot()` + one `doc.transaction`, and
`tools/part_model.py` rebuilds following features before commit.

Supported feature types currently mirror `tools/part_model.py`:
`box`, `extrude`, `cut`, `revolve`, `sweep`, `loft`, `fillet`, `chamfer`,
`shell`, `sketch`, `workplane`, `workaxis`, `hole`, `pattern`, `mirror`.

## Timeline / tree

The Model workspace `PART` feature timeline is driven by `part.features`
(`src/part-ui.js`). A row shows name, type/error status and edit/rename/
suppress/delete buttons. Clicking a row selects the feature and selects the
current part body; double-click edits feature params. Drag reorder uses
`PartDocument.move()`; rollback uses `rollbackIndex`. Suppressed features are
kept but not built.

## Recompute rules

1. The browser edits JSON only; `tools/part_model.py` rebuilds on
   `POST /api/part/rebuild` (`tools/serve.py`, localhost-only).
2. Per-feature chained SHA-256 hashes include feature JSON, relevant parameters
   and sketch state. Only the suffix from the first changed feature is rebuilt;
   a rename changes the chain key but not geometry. `suppressed` features still
   advance the chain. `rollbackIndex` truncates what is built.
3. A feature failure records `status='error'` and is skipped; later features
   continue on the last good body. **Invalid kernel results are rejected before
   `doc.transaction('Rebuild part', ...)` commits**, so no undoable change is
   made. Live preview (`previewOnly`) does not mutate the document.
4. Editing a feature parameter recomputes following features and replaces the
   resulting native body in **one undo step** (`doc.transaction` + part-level
   snapshot). Without the local kernel, no rebuild is attempted and cached
   bodies remain visible; parametric edits report the unavailable kernel.

## Persistence

`.kcad` version 3 includes optional `part`; version 1/2 still load without a
part. No format bump is required for feature history. Without the local kernel,
the saved display mesh stays viewable and STEP export of saved native bodies is
not available until rebuild.

## Limitations (current Phase 2 step 1)

Sweep/loft are implemented for sketch profiles (`PART SWEEP`, `PART LOFT`); other
InventCraft-specific extents remain separate steps. Face/edge references are
id/fingerprint with tolerant rematching and index only as last resort; reorder/
resize stress tests cover common cases but arbitrary topological renaming is
not a formal OCC persistent-name solution. Sweep/loft store stable **sketch**
references (`sketch`, `pathSketch`, `sections`, `profile`) and re-resolve
profiles from saved sketch geometry; tests cover resize and feature insertion
before sweep/loft. Reordering a feature can still change the geometry it is
built on — references rematch if possible and a lost reference is an explicit
error, not a silent wrong index.
