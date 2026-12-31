/* Axion — single selection source for faces, edges and bodies, plus the one
   context menu dispatcher. Fusion-style workflow, Step 1 (BUG-5a / BUG-5b).

   Additive module. It does not change Drawing behaviour: for non-part
   documents every helper falls through to the legacy handlers. Face picking
   maps a display triangle to its B-rep face id, and degrades to the display
   mesh (face index only) when the native kernel is absent. */
(function (root) {
    'use strict';
    const K = root.Axion || (root.Axion = {});

    const FACE = 'face', EDGE = 'edge', VERTEX = 'vertex', BODY = 'body';
    const SUBENTITY = new Set([FACE, EDGE, VERTEX]);

    function kindOf(app) { return app.selectionKind || BODY; }

    /* ---- picking ------------------------------------------------------ */

    /* Depth of a projected triangle at a screen point, or null. */
    function triangleDepth(triangle, point, project) {
        const face = triangle.points.map(project);
        if (!K.Math.inside(point, face)) return null;
        const [a, b, c] = face, den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
        if (Math.abs(den) < 1e-10) return null;
        const u = ((b[1] - c[1]) * (point[0] - c[0]) + (c[0] - b[0]) * (point[1] - c[1])) / den;
        const v = ((c[1] - a[1]) * (point[0] - c[0]) + (a[0] - c[0]) * (point[1] - c[1])) / den;
        const z = u * a[2] + v * b[2] + (1 - u - v) * c[2];
        return z < 0 || z > 1 ? null : z;
    }

    /* Resolve the front-most triangle under `point` to a face reference.
       `hit` comes from App.prototype.hit and carries the display triangles.
       A camera means a perspective depth test; without one the last drawn
       triangle wins, which is what a painter's-algorithm display mesh shows. */
    function pickFace(app, point, hit) {
        if (!hit || !hit.e || !hit.e.solid) return null;
        if (app.renderer?.style === 'wireframe') return null;
        const entity = hit.e, map = entity.solid.triangleFaces;
        const triangles = hit.triangles || app.doc.geometry(entity).triangles;
        if (!Array.isArray(map) || map.length !== triangles.length || !triangles.length) return null;
        let best = null;
        for (let index = 0; index < triangles.length; index++) {
            let depth;
            if (app.camera) {
                const face = triangles[index].points.map(p => app.camera.project(p));
                if (!K.Math.inside(point, face)) continue;
                const [a, b, c] = face, den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
                if (Math.abs(den) < 1e-10) continue;
                const u = ((b[1] - c[1]) * (point[0] - c[0]) + (c[0] - b[0]) * (point[1] - c[1])) / den;
                const v = ((c[1] - a[1]) * (point[0] - c[0]) + (a[0] - c[0]) * (point[1] - c[1])) / den;
                depth = u * a[2] + v * b[2] + (1 - u - v) * c[2];
                if (depth < 0 || depth > 1) continue;
                /* Front-most wins: in projected space a nearer surface has
                   greater depth, so keep the maximum. */
                if (best && depth <= best.depth) continue;
            } else {
                const face = triangles[index].points;
                if (!K.Math.inside(point, face)) continue;
                depth = index;
                if (best && depth <= best.depth) continue;
            }
            const faceIndex = map[index], row = entity.solid.faces?.[faceIndex];
            best = { kind: FACE, entity: entity.id, index: faceIndex, triangle: index, depth,
                id: row?.id ?? null, fingerprint: row?.fingerprint ?? null, type: row?.type ?? null };
        }
        return best;
    }

    /* ---- one selection state ------------------------------------------ */

    function clearHover(app) { app.hoverFace = null; app.hoverBodyId = null; }

    function updateHover(app, point) {
        const hit = app.hit(point);
        app.hoverId = hit?.e.id || null;
        if (kindOf(app) !== FACE || !hit) { clearHover(app); return null; }
        const face = pickFace(app, point, hit);
        app.hoverFace = face ? face.index : null;
        app.hoverBodyId = face ? hit.e.id : null;
        return face;
    }

    /* Hover for a real pointer event (keeps the app's coordinate bookkeeping). */
    function hoverAt(app, event) {
        const point = app.eventPoint(event);
        app.pointer.x = point[0]; app.pointer.y = point[1]; app.pointer.inside = true;
        app.pointer.world = app.snapPoint(point);
        const update = updateHover(app, point);
        app.updateDynamic();
        app.invalidate();
        return update;
    }

    /* Click in the model viewport. Faces/edges keep a sub-entity reference in
       `partSelectedRef`; the document selection stays the single source of
       truth every panel reads. */
    function selectModelRef(app, point, add = false) {
        if (app.tool) return app.selectAt(point, add);
        let hit = app.hit(point);
        if (!hit) {
            if (!add) { app.doc.selection.clear(); app.partSelectedRef = null; clearHover(app); app.selectionChanged(); }
            return null;
        }
        clearHover(app);
        const kind = kindOf(app);
        /* Sub-entity filters (edge/face/vertex) target the sub-entity of a
           solid body; 2D sketch/drawing entities must not steal the click
           from the solid under the cursor. */
        if (SUBENTITY.has(kind) && hit && !hit.e.solid) {
            const solidHit = app.hit(point, entity => entity && entity.solid);
            if (solidHit) hit = solidHit;
        }
        app.partSelectedRef = null;
        if (app.doc.part && hit.e.solid && SUBENTITY.has(kind)) {
            // If a sub-entity (face/edge/vertex) is requested but the solid
            // has no OCCT-generated data (i.e. OCCT kernel is not available),
            // show a clear message instead of silently selecting the whole body.
            const solid = hit.e.solid;
            let occtDataMissing = false;
            if (kind === FACE) occtDataMissing = !Array.isArray(solid.triangleFaces);
            else if (kind === EDGE) occtDataMissing = !Array.isArray(solid.edgePolylines);
            else if (kind === VERTEX) occtDataMissing = !Array.isArray(hit.e.vertices) || hit.e.vertices.length === 0;
            if (occtDataMissing) {
                const msg = 'kernel unavailable: selecting faces and edges requires the native OpenCascade kernel; ' +
                    'run python3 tools/serve.py (install requirements-kernel.txt).';
                app.toast?.(msg, true);
                app.doc.selection.clear();
                app.partSelectedRef = null;
                app.selectionChanged();
                return hit;
            }
            if (kind === FACE) {
                const face = pickFace(app, point, hit) || (hit.face != null ? { kind: FACE, entity: hit.e.id, index: hit.face } : null);
                if (face) {
                    const row = hit.e.solid.faces?.[face.index];
                    app.partSelectedRef = { kind: FACE, entity: hit.e.id, index: face.index,
                        id: face.id ?? row?.id ?? null, fingerprint: face.fingerprint ?? row?.fingerprint ?? null };
                }
            } else app.partSelectedRef = app.partNearestRef(point, hit.e, kind);
        }
        const ids = [hit.e.id];
        if (hit.e.group && !hit.e.solid && app.sketchMode) {
            try { const m = app.sketchMode(); const part = m && m.part ? m.part() : null; const sk = part && part.sketch ? part.sketch(m.sketchId) : null;
                if (sk) for (const e of sk.entities) if (e.group === hit.e.group && !ids.includes(e.id)) ids.push(e.id); } catch { /* best-effort group expansion */ }
        }
        if (app.partSelectedRef) {
            // Sub-entity selection: keep only the picked face/edge/vertex ref;
            // don't select the whole body or every face gets highlighted.
            if (!add) app.doc.selection.clear();
            // Ensure the body holding the picked sub-entity stays selected;
            // otherwise selectionChanged would clear partSelectedRef.
            app.doc.selection.add(hit.e.id);
        } else if (add) {
            if (app.doc.selection.has(hit.e.id)) app.doc.selection.delete(hit.e.id);
            else app.doc.selection.add(hit.e.id);
        } else app.doc.selection = new Set(ids);
        app.selectionChanged();
        return hit;
    }

    /* Selected face outline. Hover uses the renderer's yellow pre-highlight;
       a committed face selection gets its own overlay so it stays visible on
       both the WebGPU backend and the Canvas fallback. */
    function drawSelectedFace(app, ctx) {
        const ref = app.partSelectedRef;
        if (!ctx || !ref || ref.kind !== FACE || !app.doc || !app.doc.byId) return;
        if (app.sketchMode && app.sketchMode().active) return;
        const body = app.doc.byId.get(ref.entity);
        const map = body && body.solid && body.solid.triangleFaces;
        if (!Array.isArray(map) || !body) return;
        let triangles;
        try { triangles = app.doc.geometry(body).triangles; } catch { return; }
        if (!transformsToScreen(app)) return;
        const project = point => app.camera.project(point);
        ctx.save();
        ctx.beginPath();
        let drawn = false;
        for (let index = 0; index < triangles.length && index < map.length; index++) {
            if (map[index] !== ref.index) continue;
            const points = triangles[index].points.map(project);
            if (points.some(point => point[2] < 0 || point[2] > 1)) continue;
            ctx.moveTo(points[0][0], points[0][1]);
            ctx.lineTo(points[1][0], points[1][1]);
            ctx.lineTo(points[2][0], points[2][1]);
            ctx.closePath();
            drawn = true;
        }
        if (drawn) {
            ctx.fillStyle = 'rgba(99,215,235,0.14)';
            ctx.fill();
            ctx.strokeStyle = '#63d7eb';
            ctx.lineWidth = 2.4;
            ctx.setLineDash([]);
            ctx.stroke();
        }
        ctx.restore();
    }
    function transformsToScreen(app) {
        return !!(app.camera && typeof app.camera.project === 'function');
    }

    /* Selected edge outline. Mirrors drawSelectedFace but strokes the edge
       polyline instead of filling a face. */
    function drawSelectedEdge(app, ctx) {
        const ref = app.partSelectedRef;
        if (!ctx || !ref || ref.kind !== EDGE || !app.doc || !app.doc.byId) return;
        if (app.sketchMode && app.sketchMode().active) return;
        const body = app.doc.byId.get(ref.entity);
        const solid = body && body.solid;
        if (!solid || !Array.isArray(solid.edgePolylines)) return;
        const line = solid.edgePolylines[ref.index];
        if (!Array.isArray(line) || line.length < 2) return;
        if (!transformsToScreen(app)) return;
        const transform = solid.transform || K.Math.M.identity();
        const project = point => app.camera.project(K.Math.M.point(transform, point));
        ctx.save();
        ctx.beginPath();
        let drawn = false;
        for (let i = 0; i < line.length; i++) {
            const screen = project(line[i]);
            if (screen[2] < 0 || screen[2] > 1) continue;
            if (i === 0) ctx.moveTo(screen[0], screen[1]);
            else ctx.lineTo(screen[0], screen[1]);
            drawn = true;
        }
        if (drawn) {
            ctx.strokeStyle = '#63d7eb';
            ctx.lineWidth = 3.2;
            ctx.setLineDash([]);
            ctx.stroke();
        }
        ctx.restore();
    }

    /* Selected vertex marker. */
    function drawSelectedVertex(app, ctx) {
        const ref = app.partSelectedRef;
        if (!ctx || !ref || ref.kind !== VERTEX || !app.doc || !app.doc.byId) return;
        if (app.sketchMode && app.sketchMode().active) return;
        const body = app.doc.byId.get(ref.entity);
        if (!body || !Array.isArray(body.vertices)) return;
        const point = body.vertices[ref.index];
        if (!point) return;
        if (!transformsToScreen(app)) return;
        const screen = app.camera.project(point);
        if (screen[2] < 0 || screen[2] > 1) return;
        ctx.save();
        ctx.beginPath();
        ctx.arc(screen[0], screen[1], 5, 0, Math.PI * 2);
        ctx.fillStyle = '#63d7eb';
        ctx.fill();
        ctx.strokeStyle = '#0b1a26';
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.restore();
    }

    /* Status text for the current face/edge selection (Browser + status bar). */
    function selectedFaceLabel(app) {
        const ref = app.partSelectedRef;
        if (!ref || !SUBENTITY.has(ref.kind)) return '';
        if (ref.kind === FACE) {
            const type = ref.type || ref.fingerprint?.type || 'Planar';
            const area = ref.fingerprint?.area;
            /* Name the B-rep face id when the kernel provides one. */
            const named = ref.id ? ' ' + ref.id : (ref.type || type === 'Planar' ? ' Planar' : '');
            return 'Face: ' + type + named + (area != null ? ', Area ' + (Math.round(area * 100) / 100) : '') +
                ' #' + (ref.index != null ? ref.index + 1 : '?') + (ref.id ? '' : ' (mesh only)');
        }
        if (ref.kind === EDGE) return 'Edge #' + (ref.index != null ? ref.index + 1 : '?');
        return 'Vertex #' + (ref.index != null ? ref.index + 1 : '?');
    }

    /* ---- one context menu --------------------------------------------- */

    /* Build the item list for the current state. `state` is derived from the
       app, so the viewport, Browser and Timeline always share one menu. */
    /* Resolve the part sketch a menu target refers to. Timeline/browser
       feature rows carry a feature id; the sketch itself lives in
       feature.params.sketch (or sketchId on older files). */
    function sketchIdFromFeature(feature) {
        if (!feature || feature.type !== 'sketch') return null;
        return (feature.params && (feature.params.sketch || feature.params.sketchId)) || null;
    }

    function contextMenuItems(app, state = {}) {
        const doc = app.doc;
        const part = state.part ?? !!(doc && doc.part);
        const sketch = state.sketchMode ?? !!(app.sketchMode && app.sketchMode().active);
        const feature = state.feature ?? null;
        const sketchId = state.sketchId ?? null;
        const face = state.face ?? app.partSelectedRef ?? null;
        const idle = state.idle ?? !app.tool;
        const items = [];
        const add = (id, label, icon, enabled = true, reason = '') => items.push({ id, label, icon, enabled, reason });
        /* Geometric constraints (gc-*) work on plain drawing entities too,
           not only inside a part sketch: the pick flow targets doc.entities
           whenever no sketch mode is active. */
        const CONSTRAINT_ITEMS = [['gc-horizontal', 'Horizontal'], ['gc-vertical', 'Vertical'], ['gc-coincident', 'Coincident'],
            ['gc-parallel', 'Parallel'], ['gc-perpendicular', 'Perpendicular'], ['gc-tangent', 'Tangent'],
            ['gc-concentric', 'Concentric'], ['gc-equal', 'Equal'], ['gc-fixed', 'Fixed']];
        const addConstraints = (constrainable = true) => {
            const has = id => !!(K.UI && Array.isArray(K.UI.commands) && K.UI.commands.some(c => c.id === id));
            for (const [id, label] of CONSTRAINT_ITEMS)
                add(id, label, 'ortho', has(id) && constrainable,
                    has(id) ? 'Draw a line, polyline, circle, arc or point first.' : 'Constraint command is not available.');
        };

        /* A sketch row in the Browser/Timeline has its own menu, independent
           of the feature menu, so Rename/Delete act on the sketch. */
        if (sketchId) {
            add('sketch.edit', 'Edit Sketch', 'sketch', !!sketchId);
            add('part-sketch-show', 'Show/Hide Sketch', 'eye', !!sketchId);
            add('part-sketch-rename', 'Rename', 'text', !!sketchId);
            add('part-sketch-delete', 'Delete', 'erase', !!sketchId);
            return items;
        }
        if (feature) {
            add('part-feature-edit', 'Edit Feature', 'history');
            add('part-feature-suppress', 'Suppress/Unsuppress', 'eye');
            add('part-feature-rollback', 'Move/Rollback here', 'finish');
            add('part-feature-delete', 'Delete', 'erase');
            return items;
        }
        if (sketch) {
            add('sketch.finish', 'Finish Sketch', 'check');
            /* sketch tools */
            add('part-sketch-line', 'Line', 'line');
            add('part-sketch-rectangle', 'Rectangle', 'rectangle');
            add('part-sketch-circle', 'Circle', 'circle');
            add('arc', 'Arc', 'arc', false, 'Arc tool is not available in this step.');
            /* dimension + constraints */
            add('part-dimension', 'Dimension', 'dimension');
            addConstraints(true);
            add('part-look-at', 'Look At', 'lookat');
            return items;
        }
        if (face && face.kind === FACE) {
            /* Face sketching belongs to the next task. It is disabled with a
               reason, never hidden, so the workflow is discoverable. */
            add('part-create-sketch', 'Create Sketch', 'sketch', false, 'Face sketch — next task');
            add('part-extrude', 'Extrude', 'extrude');
            add('part-toggle-body', 'Hide/Show', 'eye');
            return items;
        }
        if (idle) {
            add('repeat-last', 'Repeat: ' + (app.lastCommand ? app.lastCommand.label : 'last command'), 'copy', !!app.lastCommand, 'No command to repeat yet.');
            /* Object-specific actions used to live in the viewport menu before
               the single dispatcher; keep them for the selected drafting object. */
            const selected = app.doc?.selected?.(true) || [], one = selected.length === 1 ? selected[0] : null;
            if (one?.type === 'DIMENSION') add('dimension-tolerance', 'Tolerance…', 'tolerance');
            else if (one?.type === 'ROUGHNESS') add('roughness-settings', 'Surface finish settings…', 'roughness');
            else if (one?.type === 'POSITION') add('position-settings', 'Callout settings…', 'position');
            /* Constraints on drawing geometry: enabled once the document has
               a line, polyline, point, circle or arc to pick. */
            const constrainable = (app.doc?.entities || []).some(e => ['LINE', 'POLYLINE', 'POINT', 'CIRCLE', 'ARC'].includes(e.type));
            addConstraints(constrainable);
            add('group', 'Group', 'group', selected.length >= 2, 'Select at least two objects to group.');
            add('ungroup', 'Ungroup', 'ungroup', selected.some(e => e.type === 'INSERT'), 'Select a grouped (block) object first.');
            if (part) {
                add('part-create-sketch', 'Create Sketch', 'sketch');
                add('new-part', 'New Part', 'solid');
                add('new-assembly', 'New Assembly', 'assembly');
                add('new-drawing', 'New Drawing', 'drawing');
            }
            add('copy-clipboard', 'Copy to internal clipboard', 'copy');
            add('paste', 'Paste objects', 'insert', !!(app.clipboard && app.clipboard.length), 'The internal clipboard is empty.');
            add('move', 'Move', 'move');
            add('erase', 'Erase', 'erase');
            add('fit', 'Zoom Extents', 'fit');
            add('view-home', 'Home View', 'home');
            add('palette', 'Command palette', 'search');
            return items;
        }
        add('finish-tool', 'Enter / finish', 'check');
        add('close-tool', 'Close polyline', 'polyline', app.tool?.id === 'polyline', 'Only a polyline can be closed.');
        add('cancel-tool', 'Cancel command', 'close');
        return items;
    }

    /* Legacy aliases the base command handler does not know; kept for the
       browser tests that drive the menu by command id. */
    const ALIASES = { hide: 'erase', properties: 'layers' };
    /* Ids the menu renders but that no command handler claims. */
    const VENDORED = new Set(['hide']);

    function menuButton(item) {
        const esc = (K.UI && K.UI.escape) || (value => String(value));
        const tip = item.enabled ? '' : ` data-menu-disabled="1" title="${esc(item.reason)}" disabled`;
        const action = VENDORED.has(item.id) ? item.id : (ALIASES[item.id] || item.id);
        return `<button class="menu-item" data-action="${action}"${tip}>${K.UI.icon(item.icon)}<span>${esc(item.label)}</span></button>`;
    }

    /* Single right-click entry point for the whole application. */
    function showContextMenu(app, x, y, event = null) {
        const doc = root.document;
        const menu = doc.getElementById ? doc.getElementById('context-menu') : null;
        if (!menu) return;
        const target = event && event.target;
        const featureId = target?.closest?.('[data-feature]')?.dataset?.feature || null;
        const feature = featureId && app.ensurePart ? app.ensurePart().feature(featureId) : null;
        /* Browser sketch rows are identified by data-sketch-edit; a Timeline
           sketch feature row is identified by its feature type. Both open the
           same sketch menu. */
        const rowSketch = target?.closest?.('[data-sketch-edit]')?.dataset?.sketchEdit || null;
        const sketchId = rowSketch || sketchIdFromFeature(feature);
        const featureForMenu = feature && feature.type !== 'sketch' ? feature : null;
        app.contextSketch = sketchId || null;
        app.contextFeature = featureForMenu ? featureId : null;
        const state = { part: !!(app.doc && app.doc.part), sketchMode: !!(app.sketchMode && app.sketchMode().active),
            feature: featureForMenu, sketchId, face: app.partSelectedRef ?? null, idle: !app.tool };
        const items = contextMenuItems(app, state);
        const title = sketchId ? 'SKETCH' : featureForMenu ? 'FEATURE'
            : state.sketchMode ? 'SKETCH' : state.face?.kind === FACE ? 'FACE'
            : state.idle ? (state.part ? 'MODEL' : 'MODEL SPACE') : String(app.tool?.id || '').toUpperCase();
        menu.innerHTML = '<div class="popover-title">' + title + '</div>' + items.map(menuButton).join('');
        menu.hidden = false;
        const width = root.innerWidth || 1600, height = root.innerHeight || 1000;
        menu.style.left = Math.max(5, Math.min(x, width - menu.offsetWidth - 5)) + 'px';
        menu.style.top = Math.max(5, Math.min(y, height - menu.offsetHeight - 5)) + 'px';
        const wheel = doc.getElementById ? doc.getElementById('marking-menu') : null;
        if (wheel) wheel.hidden = true;
    }

    /* One context menu for viewport, Browser and Timeline. The native browser
       menu is suppressed for the whole application root. The listener closes
       over the application instance, so only the live app opens the menu. */
    function installMenuDispatcher(app) {
        if (!root.document?.addEventListener) return;
        const doc = root.document;
        if (doc._axionMenuDispatcher) {
            doc.removeEventListener?.('contextmenu', doc._axionMenuDispatcher);
            doc._axionMenuDispatcher = null;
        }
        const handler = event => {
            if (typeof event.preventDefault === 'function') event.preventDefault();
            if (root.axion !== app) return;
            const inside = event.target?.closest?.('#shell,#file-menu,#context-menu,#marking-menu,dialog,#toast-stack');
            if (!inside) return;
            const host = event.target.closest('#timeline-items,#explorer-list,#viewport') || doc.getElementById('viewport');
            if (!host) return;
            const menu = doc.getElementById('context-menu');
            if (menu) menu.hidden = true;
            showContextMenu(app, event.clientX, event.clientY, event);
        };
        doc._axionMenuDispatcher = handler;
        doc.addEventListener('contextmenu', handler);
    }

    /* ---- sketch/body commands the menu exposes ------------------------- */

    const CONTEXT_COMMANDS = [
        ['part-sketch-show', 'Show/Hide Sketch', 'SKETCHVIS', 'eye', 'Toggle sketch visibility'],
        ['part-sketch-rename', 'Rename Sketch', 'SKETCHRENAME', 'text', 'Rename the selected sketch'],
        ['part-sketch-delete', 'Delete Sketch', 'SKETCHDELETE', 'erase', 'Delete the selected sketch and its feature'],
        ['part-toggle-body', 'Show/Hide Body', 'BODYVIS', 'eye', 'Toggle body visibility']
    ];
    let commandsInstalled = false;

    function sketchIdFor(app, args) {
        return args[0] || app.contextSketch
            || (app.sketchMode && app.sketchMode().sketchId) || null;
    }

    function installContextCommands() {
        if (commandsInstalled) return;
        const U = K.UI;
        if (U && Array.isArray(U.commands)) for (const [id, label, alias, icon, description] of CONTEXT_COMMANDS)
            if (!U.commands.some(command => command.id === id)) U.commands.push({ id, label, alias, icon, description });
        if (!K.Commands || typeof K.Commands.register !== 'function') return;
        K.Commands.register(async function (id, ...args) {
            if (id === 'part-sketch-show') {
                const part = this.ensurePart ? this.ensurePart() : null;
                const sketchId = sketchIdFor(this, args);
                const sketch = part && sketchId ? part.sketch(sketchId) : null;
                if (!sketch) { this.toast?.('Sketch not found.', true); return; }
                this.partSnapshot?.();
                sketch.hidden = !sketch.hidden;
                if (this.doc) this.doc.part = part.serialize();
                this.refresh?.(); this.invalidate?.();
                return;
            }
            if (id === 'part-sketch-rename') {
                const part = this.ensurePart ? this.ensurePart() : null;
                const sketchId = sketchIdFor(this, args);
                const sketch = part && sketchId ? part.sketch(sketchId) : null;
                if (!sketch) { this.toast?.('Sketch not found.', true); return; }
                if (typeof this.dialog !== 'function') return;
                const esc = (U && U.escape) || (value => String(value));
                this.dialog({ title: 'Rename sketch',
                    html: `<div class="form-grid"><div class="form-field full"><label>Name</label><input name="name" maxlength="80" required value="${esc(sketch.name || sketch.id)}"></div></div>`,
                    submit: 'Rename',
                    onSubmit: form => {
                        const name = String(form.name || '').trim();
                        if (!name) throw Error('A name is required.');
                        this.partSnapshot?.();
                        sketch.name = name;
                        const feature = part.features.find(item => item.type === 'sketch'
                            && (item.params?.sketch === sketchId || item.params?.sketchId === sketchId));
                        if (feature) feature.name = name;
                        if (this.doc) this.doc.part = part.serialize();
                        this.refresh?.(); this.invalidate?.();
                    } });
                return;
            }
            if (id === 'part-sketch-delete') {
                const part = this.ensurePart ? this.ensurePart() : null;
                const sketchId = sketchIdFor(this, args);
                const sketch = part && sketchId ? part.sketch(sketchId) : null;
                if (!sketch) { this.toast?.('Sketch not found.', true); return; }
                this.partSnapshot?.();
                const apply = () => {
                    part.sketches = part.sketches.filter(item => item.id !== sketchId);
                    for (const feature of part.features.filter(item => item.type === 'sketch'
                        && (item.params?.sketch === sketchId || item.params?.sketchId === sketchId)))
                        try { part.remove(feature.id); } catch { /* already gone */ }
                    if (this.doc) this.doc.part = part.serialize();
                };
                if (this.doc && typeof this.doc.transaction === 'function') this.doc.transaction('Delete sketch', apply);
                else apply();
                if (typeof this.partRebuild === 'function') await this.partRebuild().then(() => this.refresh?.());
                else this.refresh?.();
                return;
            }
            if (id === 'part-toggle-body') {
                const bodyId = args[0] || this.partSelectedRef?.entity;
                const body = bodyId && this.doc?.byId ? this.doc.byId.get(bodyId) : null;
                if (!body) { this.toast?.('Select a body first.', true); return; }
                const apply = () => this.doc.replace(bodyId, { ...body, hidden: !body.hidden });
                if (typeof this.doc.transaction === 'function') this.doc.transaction('Show/hide body', apply);
                else apply();
                this.selectionChanged?.(); this.invalidate?.();
                return;
            }
            return K.Commands.next(this, id, ...args);
        });
        commandsInstalled = true;
    }

    /* ---- installation -------------------------------------------------- */

    function install(App) {
        const proto = App.prototype;

        proto.pickFace = function (point, hit) { return pickFace(this, point, hit); };
        proto.updateHover = function (point) { return updateHover(this, point); };
        proto.selectModelRef = function (point, add) { return selectModelRef(this, point, add); };
        proto.selectedFaceLabel = function () { return selectedFaceLabel(this); };
        proto.contextMenuItems = function (state) { return contextMenuItems(this, state); };
        proto.showContextMenu = function (x, y, event) { return showContextMenu(this, x, y, event); };
        proto.installContextMenu = function () { return installMenuDispatcher(this); };

        installContextCommands();

        /* Selected face gets its own overlay on both renderer backends. */
        const baseOverlay = proto.drawOverlay;
        if (typeof baseOverlay === 'function') proto.drawOverlay = function (ctx) {
            const result = baseOverlay.call(this, ctx);
            try { drawSelectedFace(this, ctx); } catch { /* overlay best-effort */ }
            try { drawSelectedEdge(this, ctx); } catch { /* overlay best-effort */ }
            try { drawSelectedVertex(this, ctx); } catch { /* overlay best-effort */ }
            return result;
        };
        else proto.drawOverlay = function (ctx) { drawSelectedFace(this, ctx); drawSelectedEdge(this, ctx); drawSelectedVertex(this, ctx); };

        /* The document selection is the single source of truth: Browser and
           Timeline selections drop a stale sub-entity reference. */
        const baseChanged = proto.selectionChanged;
        proto.selectionChanged = function () {
            if (this.doc && this.partSelectedRef && !this.doc.selection.has(this.partSelectedRef.entity))
                this.partSelectedRef = null;
            if (this.doc && !this.doc.selection.size) this.partSelectedRef = null;
            return baseChanged.call(this);
        };

        /* When a sub-entity (face/edge/vertex) is selected, the renderer must
           not paint the whole body in selection colour; only the overlay
           draws the picked sub-entity. */
        const baseInvalidate = proto.invalidate;
        if (typeof baseInvalidate === 'function') proto.invalidate = function () {
            if (this.renderer) this.renderer.skipBodySelection = () => !!this.partSelectedRef;
            return baseInvalidate.call(this);
        };

        /* Hover highlight, routed through the shared picking helper. */
        const baseMove = proto.pointerMove;
        proto.pointerMove = function (event) {
            const skip = event?.target?.closest?.('#dynamic-input, button, select, input, #viewcube');
            if (!this.drag && !skip && (!this.tool || this.tool.stage === 'pick' || this.tool.stage === 'selection')) {
                this.shift = event.shiftKey; this.ctrl = event.ctrlKey || event.metaKey;
                return hoverAt(this, event);
            }
            return baseMove.call(this, event);
        };

        /* Clicks in the model viewport go through one selection path. */
        const baseUp = proto.pointerUp;
        proto.pointerUp = function (event) {
            const drag = this.drag;
            if (drag && drag.mode === 'pending' && !drag.moved && !this.tool) {
                const point = this.eventPoint(event);
                try { selectModelRef(this, point, drag.shift || drag.ctrl); }
                catch (error) { this.fail(error); }
                this.endDrag();
                this.updateToolPrompt();
                this.invalidate();
                return;
            }
            return baseUp.call(this, event);
        };

        /* The app installs the dispatcher during bind(); installing again
           replaces the previous handler instead of stacking a second menu. */
        const baseBind = proto.bind;
        if (typeof baseBind === 'function') proto.bind = function () {
            const result = baseBind.call(this);
            this.installContextMenu();
            return result;
        };
        else proto.bind = function () { this.installContextMenu(); };
    }

    K.PartPicking = { install, pickFace, updateHover, selectModelRef, selectedFaceLabel, contextMenuItems, showContextMenu };
    K.installPartPicking = install;
})(typeof window !== 'undefined' ? window : globalThis);