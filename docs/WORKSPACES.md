# Workspaces

Workspaces are a top-level filter over the ribbon. They change **which ribbon
tabs are visible**, and nothing else: no command is removed, the command
palette (Ctrl+K) and typed command line work in every workspace, and switching
does not touch the document, the camera or undo history.

The switcher is the three-button control at the left of the ribbon tab strip
(`#workspace-switcher` in `index.html`, populated in `src/app.js`). It reuses
the existing ribbon colors, uppercase labels and active-tab underline.

## Tab mapping

The single configuration object lives in `src/workspaces.js`:

| Workspace | Visible ribbon tabs | Default tab |
|---|---|---|
| **Model** | `SOLID`, `PART`, `SURFACE`, `MESH`, `SKETCH`, `UTILITIES`, `HELP` | `SOLID` |
| **Drawing** | `SKETCH`, `DRAFTING`, `UTILITIES`, `HELP` | `DRAFTING` |
| **Assembly** | `ASSEMBLY`, `SOLID`, `MESH`, `UTILITIES`, `HELP` | `ASSEMBLY` |

`HELP` is shared by every workspace and document type; it contains **About**
(application name, version read from `pyproject.toml`, license, link to
repository) plus shortcuts.

`FINISH SKETCH` is contextual: it appears whenever a sketch tool is active, in
any workspace. `UTILITIES` is shared because file, view and exchange commands
are needed everywhere. In real Axion names this means: Model keeps
`SOLID` (including native Exchange STEP/IGES/BREP/STL) plus parametric sketch
constraints in `SKETCH`; Drawing keeps `DRAFTING` (Drafting, Text, Blocks,
layouts/plot, DXF/DWG output) plus `SKETCH`; Assembly keeps `ASSEMBLY`
(mates, joint limits/drives, 3D constraints, `native-interference`,
`native-clearance`) plus part-selection/move tools from `SOLID`/`MESH`. A tab
may appear in more than one workspace; the arrays above are the only place
that decides this.

Legacy ribbon names used by older commands (`Home`, `Model`, `Blocks`,
`Parametric`, `Solids`, `Exchange`, `Text`, etc.) are resolved through the
`aliases` object in `src/workspaces.js`, so a call such as
`axion.setRibbon('Model')` still shows a valid tab in the active workspace.

## How to change the mapping

1. Edit `config` in `src/workspaces.js`. Only `tabs` (visible tab names) and
   `defaultTab` need to change; the tab groups themselves stay defined in
   `src/ui.js` and `src/fusion-ui.js`.
2. If a command needs to reveal its workspace when typed on the command line,
   extend `commandWorkspace()` in the same file. This is optional: every
   command runs regardless of the active workspace.
3. Run `python3 tools/build.py` (or `python3 tools/verify.py`) so browser tests
   see the updated standalone HTML.
4. Update the expected list in `tests/browser.test.py` and this table.

## Persistence and first start

- The active workspace is saved in `localStorage['axion.preferences']` as
  `workspace`, together with theme, settings and defaults, inside the existing
  try/catch. No new storage key was introduced.
- On first start (no saved value), the workspace is **Drawing**. It becomes
  **Model** when the opened document has a non-empty `part.features` list,
  non-empty `production.spatial.constraints`, a native `solid` body, or the
  `?demo=3d` URL was used.
- The separate `2d / 3d` selector in the ribbon is the *view mode* (camera and
  renderer style). Changing it does not change the workspace.

## Commands and undo

- `App.setRibbon(tab)` resolves legacy tab names, hides tabs outside the active
  workspace and re-renders the ribbon. It never changes document data.
- `App.setRibbonWorkspace(id, { tab, silent })` switches workspace, saves the
  preference and logs a status message. It deliberately does not call
  `setWorkspace()` (view mode), `fit()` or `doc.transaction()`.
- Typed commands resolve through the existing alias map and `App.run()`; a
  typed command belonging to another workspace may reveal that workspace as a
  convenience, but is never blocked. Palette and ribbon clicks are unaffected.
- A workspace switch is not an undoable action. The drawing content,
  `undoStack` and `redoStack` are identical before and after a switch.

## Tests

`tests/browser.test.py` checks that each workspace shows exactly its own tabs,
that switching leaves drawing content and undo history unchanged, that a
command line works in all three workspaces, and that a typed command from
another workspace still runs. Native and feature-specific browser suites that
click now-hidden tabs switch workspace explicitly first (`setRibbonWorkspace`).
