# Part-sketch shortcuts (TASK-3 Phase 5)

UI stays English. **Existing KestrelCAD shortcuts are not changed.** These are
**additive** and only fire when not typing in an input and no modal/palette is
open. Inventor-style keys where they do **not** collide.

## Global / Model

| Key | Command | Notes |
|---|---|---|
| `S` | `part-create-sketch` **Create Sketch** | If an origin plane / work plane / planar face is selected it is used; otherwise prompts **Select a plane or planar face**. (Previously `s` put `s` in the command input; command `S` alias registered.) |
| `F6` | `part-look-at` **Look At** | Re-align view to the sketch plane (also on ViewCube; "F6-style"). |
| `E` | `part-extrude` **Extrude** | Extrude a profile. |
| `Esc` | cancel | `app.cancel()`; **Esc cancels current command; Esc on idle clears selection**; doesn't exit sketch mode unless finishing. |
| `Ctrl+K` | command palette | Lists all commands under workspace; `part-*` → **Model** (`K.Workspaces.commandWorkspace`). |

## Sketch mode (PART SKETCH contextual tab)

| Key | Command | Notes |
|---|---|---|
| `L` | `part-sketch-line` **Line** | Line chain. (In Drawing, `L` = line command; in part-sketch mode this targets the part sketch.) |
| `C` | `part-sketch-circle` **Circle** | Center circle. (In Drawing, `C` = circle; in part-sketch mode targets the part sketch.) |
| `D` | `part-dimension` **Dimension** | General Dimension; type from selection; driving/driven; expression. (Only in sketch mode.) |
| `Esc` | cancel command / clear selection | |
| `Finish Sketch` | `part-finish-sketch` | Large green check; restores view; **no undo change**. |

## Creating solids

| Command | Notes |
|---|---|
| `E` / `part-extrude` / `part-extrude-sketch` | `PART EXTRUDE`; needs **kernel** else **kernel unavailable**. |

## Existing shortcuts kept (not changed)

`Ctrl+Z/Y/K/S/O/N/P/A/C/X/V`, `F1 help F2 history F3 OSNAP F7 grid F8 ORTHO
F9 SNAP F10 POLAR`, `F6` (added for Look At; previously unbound), `Enter/Space`
finish tool, `Esc`, `Delete`, `Ctrl+K`. `part-create-sketch` alias `S`,
`part-dimension` `D`, `part-sketch-line` `L`, `part-sketch-circle` `C`,
`part-extrude` `E`, `part-look-at` `F6`. `D` does **not** shadow Drawing `D`
in non-sketch contexts; `L`/`C` in part-sketch mode target the part sketch.

## Right-click context menu (`part-sketch-shortcuts`)

Simple list (existing app menu + additions); contextual:

- **Model idle**: Create Sketch, Extrude, Hole, Fillet, Work plane, Filter face/edge.
- **Sketch mode**: Line, Circle, Rectangle, Dimension, Construction, Add constraint, Finish Sketch, Look At, Edit Sketch.
- **During command**: Cancel, Finish tool, Look At.

## `K.PartSketchShortcuts`

`installPartSketchShortcuts`, `SKETCH_CMDS`, `CTX`. Additive `keyDown` wrapper.
