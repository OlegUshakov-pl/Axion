# ViewCube study and design

## Step 0 — what was there, and why it was static

1. Before this change the ViewCube was only markup: `index.html` held a fixed SVG with
   three hard-coded face polygons (TOP/FRONT/RIGHT), three `cube-hit` polygons and three
   `cube-corner` circles, all with `data-view="iso"`; `src/style.css` styled them with theme
   tokens. It was static because no JavaScript ever read the camera — `src/app.js` only
   delegated `[data-view]` clicks to `setView()` and `[data-rotate]` to `rotateView()`.
2. The committed cube used no canvas and no second WebGL/WebGPU scene: it was plain DOM/SVG
   painted at a permanent isometric angle, so orbiting the model never changed a single
   coordinate in it.
3. The real camera is `K.Camera` in `src/math.js:132-174`. Orientation is **spherical
   yaw/pitch** (radians), not a quaternion: `direction n = [cos(yaw)cos(pitch),
   sin(yaw)cos(pitch), sin(pitch)]`, `right = [-sin(yaw), cos(yaw), 0]`, `up = n × right`.
4. The project is **Z-up**: `pitch = +90°` looks down the +Z axis (Top), `pitch = 0` and
   `yaw = -90°` is Front (-Y), `yaw = 0` is Right (+X). `Camera.setView()` in
   `src/math.js:145` is the authoritative list of presets, including `iso: [-48°, 32°]`.
5. There is no camera event emitter and no continuous render loop. The observable signal is
   the monotonically increasing `camera.revision` bumped by every `Camera.update()`
   (`src/math.js:134`), plus the on-demand `App.invalidate()` rAF in `src/app.js:656-670`.
   All orbit, pan, zoom, preset, bottom-bar, Look At, project-load and layout paths already
   call `update()` and `invalidate()`.
6. Undo/redo snapshots store camera data but do not restore it into the live camera, so no
   cube work was needed there; the cube simply follows whatever the live camera reports.
7. The new `src/viewcube.js` projects a unit cube (six faces, twelve edges, eight corners)
   through the live camera basis (`right`, `up`, `direction`). Because the cube stays fixed
   in world space while the camera moves, the image is the inverse of the camera rotation.
8. `ViewCube.sync()` runs only from `refresh()`/`invalidate()` and bails out when
   `camera.revision` has not changed, so there is no idle loop; SVG scales with HiDPI and
   needs no resize handler.
9. Clicking a face/edge/corner converts its world direction to a camera frame and animates
   with quaternion slerp (shortest path, ease-in-out, ~320 ms). Since `K.Camera` stores
   yaw/pitch, each slerped frame is converted back to yaw from the interpolated right vector
   and pitch from the interpolated eye direction — no roll flip or pole singularity.
10. Dragging the cube uses the same yaw/pitch deltas as mouse orbit, with a 4 px threshold
    so a drag never turns into a face-snap click. Double-click toggles the existing
    orthographic/perspective support, and the widget is hidden on the Sheet (drawing)
    layout. Colors come exclusively from the existing CSS theme tokens.

## Interaction summary

- Faces: TOP, BOTTOM, FRONT, BACK, LEFT, RIGHT. Edges: 45° between two faces. Corners:
  isometric-style diagonal views. Labels rotate to stay upright and are never mirrored.
- Roll arrows: 90° yaw step (a true view roll in Top/Bottom, a next-face step elsewhere).
- Home: default isometric view fitted to extents. WCS: isometric preset.
- Keyboard: faces are focusable; Enter/Space activates the focused face.
- No listeners are added to `document` or `window`; `ViewCube.destroy()` removes all of its
  listeners, cancels a running animation and clears the generated SVG nodes.
