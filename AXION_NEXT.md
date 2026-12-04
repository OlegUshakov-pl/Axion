# Axion — Next Major Development Specification

**Date:** 2026-12-03  
**Status:** Active development target  
**Language:** English only (code, UI strings, comments, commits, docs)

---

## 0. Goal

Turn Axion into a usable Fusion/Inventor-style modeller with:

1. Correct **Sketch → Finish Sketch → Feature** workflow
2. No visible AutoCAD-style command line (hidden by default)
3. Proper movable **Timeline** panel
4. Real **Assemblies + Constraints**
5. Correct **Help → About** with version taken from `pyproject.toml`
6. **Native formats by default** — save as `.axprt` / `.axasm` / `.axdrw` instead of `.kcad`
7. **Context-sensitive UI** — only show relevant tabs for the current document type

All work must keep the existing Python core (`axion.core`), native formats (`.axprt`, `.axasm`, `.axdrw`), and must not break drawings.

---

## 1. Correct Sketch Cycle (Highest Priority)

### Desired workflow (like InventCraft / Fusion / Inventor)

1. User selects a plane (Origin XY/YZ/XZ, Work Plane, or planar face)
2. Clicks **Start Sketch** / **Create Sketch**
3. Enters **Sketch Mode**
4. Draws geometry (lines, rectangles, circles, arcs, constraints, dimensions)
5. Clicks **Finish Sketch** (or right-click → Finish / OK)
6. Sketch becomes a normal feature in the Browser + Timeline
7. User immediately runs **Extrude**, **Revolve**, **Hole**, etc. on that sketch
8. Later the sketch can be edited (double-click or Edit Sketch) and the model updates

### Required behaviour

- Clear visual distinction between **Sketch Mode** and **Model Mode**
- While in Sketch Mode:
  - Only sketch tools are primary
  - Finish Sketch is always easily reachable (ribbon + right-click menu)
- After Finish Sketch:
  - Sketch appears in the feature tree
  - It can be suppressed, reordered (within limits), edited, deleted
  - Consumed sketches may be nested under the feature that uses them (Inventor style) or stay visible — choose one consistent rule and document it
- Starting a sketch on a face must create the correct sketch plane
- Undo must work sensibly inside an active sketch and after Finish Sketch

### Implementation notes

- Prefer moving sketch session state into the Python core where possible
- Frontend should send clear commands: `sketch.start`, `sketch.finish`, `sketch.edit`, …
- Do not leave the old “draw anywhere then somehow turn into feature” path as the main workflow
- Keep current 2D drawing power; just put it inside a proper sketch lifecycle

### Acceptance criteria

- User can create a simple bracket: plane → sketch rectangle → Finish Sketch → Extrude → save → reopen
- Finish Sketch is obvious and reliable
- Editing the sketch later updates the extrude
- No need to use the command line for this workflow

---

## 2. Hide / Remove the Command Line

### Goal

Remove the AutoCAD-style command line from the default UI.

### Rules

- Command line is **hidden by default**
- It may exist as an optional power-user panel (View menu or settings toggle: “Show Command Line”)
- All common actions must be available through:
  - Ribbon
  - Browser / Timeline context menus
  - Right-click menus
  - Shortcuts
  - Heads-up / property inputs
- Do not break MCP or future scripting — internal command dispatch (`Axion.Commands`) stays
- Only the visible command-line UI goes away (or becomes optional)

### Acceptance criteria

- Fresh start of Axion shows no command line
- User can create sketches, features and basic geometry without ever opening the command line
- Optional “Show Command Line” still works if kept

---

## 3. Timeline as a Separate Vertical Panel

### Goal

Make the Timeline a proper, independent, movable vertical panel (Fusion-like).

### Requirements

- Timeline is a **separate panel**, not just a strip mixed with other UI
- It is **vertical**
- User can:
  - Resize it
  - Move / dock it (at least left/right, ideally also bottom)
  - Collapse / expand it
- Shows feature history for Part documents clearly
- Supports:
  - Click to select feature
  - Rollback marker (End of Part) if already present or easy to add
  - Suppress / Unsuppress
  - Right-click menu (Edit, Suppress, Delete, etc.)
- Must stay in sync with the Browser tree
- Should work for Part first; Assembly timeline can be simpler initially

### Acceptance criteria

- Timeline can be moved and resized by the user
- It clearly shows the feature sequence
- Selecting a feature in Timeline selects it in Browser and vice versa
- Layout preference is remembered across sessions

---

## 4. Assemblies and Constraints

### Goal

Make Assemblies actually usable.

### Minimum viable assembly workflow

1. Create new Assembly (`.axasm`)
2. Place existing parts (`.axprt`) into the assembly
3. Move / rotate components
4. Apply basic constraints:
   - Mate / Flush
   - Coincident
   - Concentric
   - Angle
   - Fixed / Ground
5. Update Browser to show components and constraints
6. Save / reload assembly with correct relative paths to parts

### Technical requirements

- Use `AssemblyDocument` in `axion.core`
- Store component references with relative paths
- Constraints must be stored in the document and restored on open
- Solving can start simple (even partially) but data model must be clean
- Do not break existing part and drawing workflows

### Acceptance criteria

- User can create an assembly, insert two parts, constrain them, save, close, reopen — constraints and positions are restored
- Browser shows the assembly structure
- Broken links are reported clearly

---

## 5. Version in Help → About

### Goal

Show the real program version in the UI.

### Requirements

- In the ribbon / menu category **Utilities** create a **Help** tab (or section)
- Inside Help add **About**
- About dialog (or panel) must show:
  - Application name: **Axion**
  - Version (read from `pyproject.toml`)
  - Optional: license (MIT), short description, link to repository
- Version must be read from `pyproject.toml` (single source of truth)
- Do not hardcode the version in multiple places

### Implementation hints

- At build time or startup, read version from `pyproject.toml`
- Expose it to the frontend (for example via `/api/health` or a small config endpoint, or embed at build time into `Axion.html`)
- Prefer one clean way so the version cannot get out of sync

### Acceptance criteria

- Opening Utilities → Help → About shows the same version that is in `pyproject.toml`
- Changing version in `pyproject.toml` and rebuilding updates the About dialog

---

## 6. Native Formats by Default (Save as .axprt / .axasm / .axdrw)

### Problem

Currently the application still saves everything as legacy `.kcad` files.  
Native formats already exist in the core and are documented in `docs/FORMATS.md`, but the UI / save path still defaults to `.kcad`.

### Goal

Make the new native formats the default and primary way of saving.

### Required behaviour

| Document type | Default extension | Format |
|---------------|-------------------|--------|
| Part          | `.axprt`          | ZIP + manifest.json + document.json |
| Assembly      | `.axasm`          | ZIP + manifest.json + document.json |
| Drawing       | `.axdrw`          | ZIP + manifest.json + document.json |

Rules:

1. **New documents** must save directly to the correct native extension (`.axprt` / `.axasm` / `.axdrw`).
2. **Opening a legacy `.kcad`** still works (via `migrate_kcad()`).
3. On first **Save** or **Save As** of a migrated `.kcad` document, the application must use (or clearly offer) the matching new extension.
4. File dialogs (Save / Save As / Open) must list the native extensions by default.
5. `.kcad` may remain available as a legacy export option during transition, but must **not** be the default.
6. The core already supports the native formats — the main work is in the frontend save/load path and file dialogs.

### Acceptance criteria

- Creating a new Part and pressing Save produces a `.axprt` file by default.
- Creating a new Assembly → `.axasm`.
- Creating a new Drawing → `.axdrw`.
- Opening an old `.kcad` and saving it results in the correct new extension (or a clear choice).
- Round-trip (save → close → open) works for all three native formats.
- Documentation (`docs/FORMATS.md`, `changelog.md`) reflects that native formats are now the default.

---

## 7. Context-Sensitive Tabs and Menu Cleanup

### Goal

Show only the tools that make sense for the current document type. Clean up the File / New menu.

### Tab visibility rules

| Current document | Visible tabs | Hidden tabs |
|------------------|--------------|-------------|
| **Part** (`.axprt`) | Model (+ its sub-tabs) | Drawing, Assembly |
| **Drawing** (`.axdrw`) | Drawing (+ its sub-tabs) | Model, Assembly |
| **Assembly** (`.axasm`) | Assembly (+ its sub-tabs) | Model, Drawing |

- When the user creates or opens a document, the ribbon/tabs must switch to the correct set immediately.
- Switching between open documents of different types must update the visible tabs.

### Menu cleanup (File / New area)

1. Remove the menu items:
   - **2D Drawing (legacy)**
   - **New Drawing** (old entry, if it still exists separately)
2. Keep a single clean **Drawing** entry.
3. Place **Drawing** at the **top** of the New / document-type list in the menu.

Suggested order in the New menu (top to bottom):

1. Drawing
2. Part
3. Assembly
4. (any other items)

### Acceptance criteria

- Creating a new Part shows only Model tab(s); Drawing and Assembly tabs are hidden.
- Creating a new Drawing shows only Drawing tab(s); Model and Assembly tabs are hidden.
- Creating a new Assembly shows only Assembly tab(s); Model and Drawing tabs are hidden.
- Menu no longer contains “2D Drawing (legacy)” or a duplicate “New Drawing”.
- “Drawing” appears at the top of the New menu.

---

## 8. Global Rules for All Work

- English only
- Keep the application runnable after every meaningful change
- Do not break `.kcad` loading or existing `.axprt/.axasm/.axdrw` files
- Prefer small, focused commits
- Core logic stays in `axion.core` whenever possible
- Frontend should not contain geometry kernel logic
- Update documentation when behaviour changes (`docs/`, `changelog.md`)
- Add or update tests for new core behaviour
- Respect the existing security model of the local server

---

## 9. Suggested Implementation Order

1. **Native formats by default** (Save as `.axprt` / `.axasm` / `.axdrw`)
2. **Context-sensitive tabs + menu cleanup** (this section)
3. **Help → About + Version**
4. **Hide command line by default**
5. **Proper Sketch → Finish Sketch cycle** (main modelling value)
6. **Timeline as movable vertical panel**
7. **Assemblies + basic constraints**

---

## 10. Out of Scope for This Specification

- Full MCP server (can be done later on top of the improved core)
- Switching the HTTP server to FastAPI
- Complete rewrite of `app.js` in one step (break it down while implementing the features above)
- Advanced assembly solver, animation, drawing improvements beyond what is needed for the above

---

## 11. Definition of Done

- New documents save as `.axprt` / `.axasm` / `.axdrw` by default
- Only relevant tabs are shown for Part / Drawing / Assembly
- Menu is cleaned: no “2D Drawing (legacy)”, Drawing is at the top
- Sketch → Finish Sketch → Extrude workflow feels natural
- Command line is hidden by default
- Timeline is a separate movable vertical panel
- Basic assemblies with constraints work and persist
- Help → About shows the correct version from `pyproject.toml`
- Existing tests still pass; new behaviour is covered
- Documentation reflects the new UI, formats and workflows

---

**End of Specification**
```
