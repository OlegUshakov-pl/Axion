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
        const hit = app.hit(point);
        if (!hit) {
            if (!add) { app.doc.selection.clear(); app.partSelectedRef = null; clearHover(app); app.selectionChanged(); }
            return null;
        }
        clearHover(app);
        const kind = kindOf(app);
        app.partSelectedRef = null;
        if (app.doc.part && hit.e.solid && SUBENTITY.has(kind)) {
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
        if (add) {
            if (app.doc.selection.has(hit.e.id)) app.doc.selection.delete(hit.e.id);
            else app.doc.selection.add(hit.e.id);
        } else app.doc.selection = new Set(ids);
        app.selectionChanged();
        return hit;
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
    function contextMenuItems(app, state = {}) {
        const doc = app.doc;
        const part = state.part ?? !!(doc && doc.part);
        const sketch = state.sketchMode ?? !!(app.sketchMode && app.sketchMode().active);
        const feature = state.feature ?? null;
        const face = state.face ?? app.partSelectedRef ?? null;
        const idle = state.idle ?? !app.tool;
        const items = [];
        const add = (id, label, icon, enabled = true, reason = '') => items.push({ id, label, icon, enabled, reason });
        /* Menu entries the Part modules register at load time. */
        const known = new Set(['part-create-sketch', 'part-edit-sketch', 'part-finish-sketch', 'part-look-at',
            'sketch.start', 'sketch.finish', 'sketch.edit', 'part-feature-edit', 'part-feature-suppress',
            'part-feature-rollback', 'part-feature-delete']);

        if (feature) {
            add('part-feature-edit', 'Edit feature', 'history');
            add('part-feature-suppress', feature.suppressed ? 'Unsuppress feature' : 'Suppress feature', 'eye');
            add('part-feature-rollback', 'End of part here', 'finish');
            add('part-feature-delete', 'Delete feature', 'erase');
            return items;
        }
        if (sketch) {
            add('sketch.finish', 'Finish Sketch', 'check');
            add('part-look-at', 'Look At', 'lookat');
            add('sketch.edit', 'Edit Sketch', 'sketch', !!(app.sketchMode && app.sketchMode().sketchId), 'No sketch is being edited.');
            return items;
        }
        if (face && face.kind === FACE) {
            add('part-create-sketch', 'New Sketch on this Face', 'sketch');
            add('part-workplane', 'Work Plane from this Face', 'surface');
            add('part-extrude', 'Extrude from this Face', 'extrude');
            add('part-revolve', 'Revolve from this Face', 'revolve', false, 'Pick an axis for the revolve first.');
            add('part-fillet', 'Fillet', 'fillet', false, 'Select the edges to fillet.');
            add('part-chamfer', 'Chamfer', 'chamfer', false, 'Select the edges to chamfer.');
            add('part-hole', 'Hole', 'position', false, 'Pick hole centres on a face first.');
            add('hide', 'Hide', 'eyeoff');
            add('properties', 'Properties', 'properties');
            return items;
        }
        if (idle) {
            add('repeat-last', 'Repeat: ' + (app.lastCommand ? app.lastCommand.label : 'last command'), 'copy', !!app.lastCommand, 'No command to repeat yet.');
            if (part) {
                if (known.has('part-create-sketch')) add('part-create-sketch', 'Create Sketch', 'sketch');
                add('new-part', 'New Part', 'solid');
                add('new-assembly', 'New Assembly', 'assembly');
                add('new-drawing', 'New Drawing', 'drawing');
            }
            add('copy-clipboard', 'Copy to internal clipboard', 'copy');
            add('paste', 'Paste objects', 'insert', !!(app.clipboard && app.clipboard.length), 'The internal clipboard is empty.');
            add('move', 'Move', 'move');
            add('erase', 'Erase', 'erase');
            add('fit', 'Zoom extents', 'fit');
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
        const tip = item.enabled ? '' : ` data-menu-disabled="1" title="${item.reason}" disabled`;
        const action = VENDORED.has(item.id) ? item.id : (ALIASES[item.id] || item.id);
        return `<button class="menu-item" data-action="${action}"${tip}>${K.UI.icon(item.icon)}<span>${item.label}</span></button>`;
    }

    /* Single right-click entry point for the whole application. */
    function showContextMenu(app, x, y, event = null) {
        const doc = root.document;
        const menu = doc.getElementById ? doc.getElementById('context-menu') : null;
        if (!menu) return;
        const featureId = event?.target?.closest?.('[data-feature]')?.dataset?.feature || null;
        const feature = featureId && app.ensurePart ? app.ensurePart().feature(featureId) : null;
        app.contextFeature = feature ? featureId : null;
        const state = { part: !!(app.doc && app.doc.part), sketchMode: !!(app.sketchMode && app.sketchMode().active),
            feature, face: app.partSelectedRef ?? null, idle: !app.tool };
        const items = contextMenuItems(app, state);
        const title = feature ? 'FEATURE' : state.sketchMode ? 'SKETCH' : state.face?.kind === FACE ? 'FACE'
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

        /* The document selection is the single source of truth: Browser and
           Timeline selections drop a stale sub-entity reference. */
        const baseChanged = proto.selectionChanged;
        proto.selectionChanged = function () {
            if (this.doc && !this.doc.selection.size) this.partSelectedRef = null;
            return baseChanged.call(this);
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