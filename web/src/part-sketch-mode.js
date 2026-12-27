/* Axion — Inventor-style part sketch mode: origin, plane picking, view.
   Additive module. Does NOT change Drawing workspace behavior or the existing
   part-sketch modal editor; reuses K.PartDocument + K.Constraints. No kernel.
   All geometry math is local 2D <-> world 3D via an orthonormal plane frame. */
(function (root) {
    'use strict';
    const K = root.Axion || (root.Axion = {});
    const V = K.Math.V, M = K.Math.M;
    const clone = value => value == null ? value : JSON.parse(JSON.stringify(value));

    /* Origin (TASK-3 Phase 1.1). XY normal +Z, YZ normal +X, XZ normal +Y.
       `xz`: x=+X, local y=-Z so the right-handed normal is +Y. */
    const ORIGIN_PLANES = Object.freeze({
        xy: Object.freeze({ id: 'xy', label: 'XY', origin: [0, 0, 0], x: [1, 0, 0], y: [0, 1, 0], normal: [0, 0, 1] }),
        xz: Object.freeze({ id: 'xz', label: 'XZ', origin: [0, 0, 0], x: [1, 0, 0], y: [0, 0, -1], normal: [0, 1, 0] }),
        yz: Object.freeze({ id: 'yz', label: 'YZ', origin: [0, 0, 0], x: [0, 1, 0], y: [0, 0, 1], normal: [1, 0, 0] })
    });
    const ORIGIN_AXES = Object.freeze([
        Object.freeze({ id: 'x', label: 'X', origin: [0, 0, 0], direction: [1, 0, 0] }),
        Object.freeze({ id: 'y', label: 'Y', origin: [0, 0, 0], direction: [0, 1, 0] }),
        Object.freeze({ id: 'z', label: 'Z', origin: [0, 0, 0], direction: [0, 0, 1] })
    ]);
    const CENTER_POINT = Object.freeze({ id: 'center', label: 'Center', origin: [0, 0, 0] });

    function originFrames(origin) {
        const o = Array.isArray(origin) ? origin.slice(0, 3) : [0, 0, 0];
        const add = p => [p[0] + (o[0] || 0), p[1] + (o[1] || 0), p[2] + (o[2] || 0)];
        const planes = Object.keys(ORIGIN_PLANES).map(k => {
            const p = ORIGIN_PLANES[k];
            return { id: p.id, label: p.label, origin: add(p.origin), x: p.x.slice(), y: p.y.slice(), normal: p.normal.slice(), type: k };
        });
        const axes = ORIGIN_AXES.map(a => ({ id: a.id, label: a.label, origin: add(a.origin), direction: a.direction.slice() }));
        return { planes, axes, center: { id: CENTER_POINT.id, label: CENTER_POINT.label, origin: add(CENTER_POINT.origin) } };
    }

    /* Build a right-handed orthonormal frame {origin,x,y,normal}.
       Accepts a stored plane (origin + x/y or normal), an origin type, or a
       `workplane`/`explicit`. Mirrors part-sketches.explicitPlane + Python
       part_sketch.plane_frame for the non-face kinds. */
    function explicitFrame(plane) {
        if (!plane || typeof plane !== 'object') throw Error('Invalid sketch plane.');
        /* Step 3 (R2.7): canonical `origin_xy|origin_yz|origin_xz` + legacy `xy|yz|xz`. */
        const PLANE_ALIAS = { origin_xy: 'xy', origin_yz: 'yz', origin_xz: 'xz', xy: 'xy', yz: 'yz', xz: 'xz' };
        const planeKey = plane.type && (PLANE_ALIAS[plane.type] || ORIGIN_PLANES[plane.type] && plane.type);
        if (planeKey && ORIGIN_PLANES[planeKey]) {
            const p = ORIGIN_PLANES[planeKey];
            const origin = Array.isArray(plane.origin) ? plane.origin.slice(0, 3) : p.origin.slice();
            return { origin, x: p.x.slice(), y: p.y.slice(), normal: p.normal.slice(), type: p.type, label: p.label };
        }
        const origin = Array.isArray(plane.origin) ? plane.origin.slice(0, 3) : [0, 0, 0];
        let x = Array.isArray(plane.x) ? plane.x.slice(0, 3) : null;
        let y = Array.isArray(plane.y) ? plane.y.slice(0, 3) : null;
        let normal = Array.isArray(plane.normal) ? plane.normal.slice(0, 3) : null;
        if (!x || !y) {
            /* derive a basis from a normal if only normal was stored */
            const basis = K.Math.basis(normal || [0, 0, 1]);
            x = x || basis.x; y = y || basis.y; normal = normal || basis.n;
        }
        x = V.norm(x);
        /* re-orthonormalize y against x, right-handed */
        let yOrth = V.sub(y, V.mul(x, V.dot(x, y)));
        if (V.len(yOrth) < 1e-9) yOrth = V.cross((normal || [0, 0, 1]), x);
        y = V.norm(yOrth);
        normal = V.norm(V.cross(x, y));
        if (plane.reversed) { y = V.mul(y, -1); normal = V.mul(normal, -1); }
        return { origin, x, y, normal, type: plane.type || 'workplane', label: plane.label || plane.name || 'Work plane' };
    }

    /* Sketch-on-planar-face. `face` from a native body's solid.faces[] row
       (+ solid.edgePolylines or kernel fingerprint). Only `type==='PLANE'`
       is accepted; non-planar rejected honestly. `reversed` flips normal. */
    function planeFromFace(face, opts = {}) {
        if (!face || typeof face !== 'object') throw Error('Invalid face.');
        const type = String(face.type || face.geomType || (face.fingerprint && face.fingerprint.type) || '').toUpperCase();
        if (type && type !== 'PLANE') throw Error('That face is not flat - pick a planar face.');
        const origin = Array.isArray(face.origin) ? face.origin.slice(0, 3)
            : Array.isArray(face.center) ? face.center.slice(0, 3)
            : Array.isArray(face.fingerprint && face.fingerprint.center) ? face.fingerprint.center.slice(0, 3)
            : [0, 0, 0];
        let normal = Array.isArray(face.normal) ? face.normal.slice(0, 3)
            : Array.isArray(face.fingerprint && face.fingerprint.normal) ? face.fingerprint.normal.slice(0, 3)
            : [0, 0, 1];
        if (V.len(normal) < 1e-9) throw Error('Planar face has a zero normal.');
        normal = V.norm(normal);
        /* consistent up: use supplied xdir or a stable basis; optional hint axisX. */
        let x = Array.isArray(opts.xdir) ? opts.xdir.slice(0, 3)
            : Array.isArray(face.xdir) ? face.xdir.slice(0, 3)
            : null;
        let frame;
        if (x && V.len(V.sub(x, V.mul(normal, V.dot(x, normal)))) > 1e-6) {
            x = V.norm(V.sub(x, V.mul(normal, V.dot(x, normal))));
            frame = { x, y: V.norm(V.cross(normal, x)), n: normal };
        } else {
            frame = K.Math.basis(normal);
        }
        /* optional persistent face reference passthrough (no persistent naming guarantee). */
        const ref = face.id != null || (face.fingerprint != null) || face.index != null
            ? { id: face.id, index: face.index, fingerprint: clone(face.fingerprint), body: face.body || face.entity }
            : null;
        const result = { origin, x: frame.x, y: frame.y, normal, type: 'face', label: face.name || 'Planar face', ref };
        if (opts.reversed) { result.y = V.mul(result.y, -1); result.normal = V.mul(result.normal, -1); }
        return result;
    }

    /* ---- camera: look at plane, consistent up ------------------------- */
    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

    function planeCameraPose(frame) {
        const n = V.norm(frame.normal || V.cross(frame.x, frame.y) || [0, 0, 1]);
        const right = V.norm(frame.x || K.Math.basis(n).x);
        const up = V.norm(V.cross(n, right));
        /* Camera convention: direction=n; pitch=asin(n.z); yaw=atan2(n.y,n.x);
           right re-orthogonalized horizontal `right`. We also expose the
           local axes so callers can set an explicit `rightOverride`. */
        const pitch = Math.asin(clamp(n[2], -1, 1));
        const yaw = Math.atan2(n[1], n[0]);
        return { target: frame.origin.slice(), n, right, up, yaw, pitch };
    }

    function applyPlaneCamera(camera, frame) {
        const pose = planeCameraPose(frame);
        camera.target = pose.target.slice();
        camera.yaw = pose.yaw;
        camera.pitch = pose.pitch;
        /* `rightOverride` (additive; see math.js Camera.update) keeps local-X
           aligned and up == local-Y for a right-handed plane. */
        camera.rightOverride = pose.right.slice();
        camera.update();
        return pose;
    }

    function setViewToPlane(camera, frame, opts = {}) {
        const plane = frame.normal ? frame : explicitFrame(frame);
        const animate = opts.animate !== false && typeof root.requestAnimationFrame === 'function';
        const duration = opts.duration == null ? 200 : opts.duration;
        if (!animate || duration <= 0) return applyPlaneCamera(camera, plane);
        const start = { target: camera.target.slice(), yaw: camera.yaw, pitch: camera.pitch, right: (camera.rightOverride || [-Math.sin(camera.yaw), Math.cos(camera.yaw), 0]).slice() };
        const end = planeCameraPose(plane);
        const t0 = (typeof performance !== 'undefined' ? performance.now() : Date.now());
        return new Promise(resolve => {
            const step = now => {
                const t = duration <= 0 ? 1 : clamp((now - t0) / duration, 0, 1);
                const ease = t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
                camera.target = start.target.map((v, i) => v + (end.target[i] - v) * ease);
                camera.yaw = start.yaw + (end.yaw - start.yaw) * ease;
                camera.pitch = start.pitch + (end.pitch - start.pitch) * ease;
                camera.rightOverride = start.right.map((v, i) => v + (end.right[i] - v) * ease);
                camera.update();
                if (t < 1) root.requestAnimationFrame(step);
                else { applyPlaneCamera(camera, plane); resolve(end); }
            };
            root.requestAnimationFrame(step);
        });
    }

    /* ---- sketch mode controller -------------------------------------- */
    const FEATURE_KINDS = new Set(['box', 'extrude', 'cut', 'revolve', 'fillet', 'chamfer', 'shell', 'hole', 'pattern', 'mirror', 'sweep', 'loft', 'workplane', 'workaxis']);

    class SketchMode {
        constructor(app) { this.app = app; this.active = false; this.sketchId = null; this.plane = null; this.previousCamera = null; this.projectedPickable = true; }

        part() { return this.app.ensurePart ? this.app.ensurePart() : (this.app.part || (this.app.part = new K.PartDocument({ name: this.app.doc && this.app.doc.name }))); }

        /* Create Sketch. `plane` = origin type | {workplane} | {face}. ONE
           doc-level undo step. Does not itself draw anything (Phase 2). */
        createSketch(plane, name, opts = {}) {
            const app = this.app, part = this.part(), doc = app.doc;
            const chosen = typeof plane === 'string' ? { type: plane } : clone(plane || { type: 'xy' });
            /* validate planar/origin before committing */
            let frame;
            if (chosen.type === 'face') frame = planeFromFace(chosen.face || chosen, opts);
            else frame = explicitFrame(chosen);
            const label = name || opts.name || ('Sketch' + (part.sketches.length + 1));
            let sketchId = null;
            const stored = chosen.type === 'face'
                ? { type: 'face', body: chosen.body || (chosen.face && chosen.face.body) || null, face: clone(chosen.face || null), reversed: !!opts.reversed,
                    /* resolved snapshot frame for offline solving; kernel re-resolves on rebuild. */
                    origin: frame.origin.slice(), x: frame.x.slice(), y: frame.y.slice() }
                : (chosen.type === 'workplane' || chosen.type === 'explicit')
                    ? { type: 'workplane', origin: frame.origin.slice(), x: frame.x.slice(), y: frame.y.slice() }
                    : { type: chosen.type || 'xy' };
            const apply = () => {
                const snapshot = doc.snapshot ? doc.snapshot() : null; /* app uses doc.transaction below */
                sketchId = part.addSketch(stored, label);
                /* Sketch is a normal construction feature in history, in the same
                   undo step. Consumed sketches stay visible; consumers reference
                   them by id. */
                if (typeof part.add === 'function') {
                    try { part.add('sketch', { sketch: sketchId, sketchId }, label); } catch { }
                }
                doc.part = part.serialize();
                return { sketchId, snapshot };
            };
            if (doc.transaction) {
                doc.transaction('Create sketch', () => { apply(); });
            } else { apply(); }
            this.partBodiesRestore();
            this.enter(sketchId, { animate: opts.animate, frame });
            return sketchId;
        }

        partBodiesRestore() { /* app re-reads part; hook */ }

        enter(sketchId, opts = {}) {
            const part = this.part(), sketch = part.sketch(sketchId);
            if (!sketch) throw Error('Sketch not found: ' + sketchId);
            this.active = true; this.sketchId = sketchId;
            const frame = explicitFrame(sketch.plane);
            this.plane = frame;
            /* capture current camera once for restore; don't touch undo. */
            if (this.app.camera && !this.previousCamera) this.previousCamera = clone(this.app.camera.serialize());
            if (this.app.camera) setViewToPlane(this.app.camera, frame, { animate: opts.animate !== false });
            if (this.app.setRibbon) this.app.setRibbon('PART SKETCH');
            if (this.app.invalidate) this.app.invalidate();
            if (this.app.refresh) this.app.refresh();
            return this;
        }

        /* Finish Sketch: leave mode, restore view, rebuild dependents. */
        finish() {
            const app = this.app, id = this.sketchId;
            this.active = false; this.sketchId = null; this.plane = null;
            if (app.camera && this.previousCamera) { app.camera.restore(this.previousCamera); }
            this.previousCamera = null;
            if (app.camera) app.camera.rightOverride = null, app.camera.update();
            if (app.setRibbon) app.setRibbon('PART');
            if (id && K.PartSketchFeatures && typeof app.partRebuild === 'function') {
                try { const r = K.PartSketchFeatures.finishSketchRecompute(app, id, 'Finish sketch'); if (r && typeof r.catch === 'function') r.catch(() => { }); } catch { }
            }
            if (app.invalidate) app.invalidate();
            if (app.refresh) app.refresh();
            return this;
        }

        /* Edit Sketch: re-enter + restore view to plane. */
        edit(sketchId, opts = {}) { return this.enter(sketchId, opts); }

        lookAt(opts = {}) {
            if (!this.active || !this.plane || !this.app.camera) return null;
            return setViewToPlane(this.app.camera, this.plane, { animate: opts.animate !== false });
        }

        /* Create Sketch plane-pick mode: prompt + highlight valid targets.
           Step 3 (R2): open the ONE 3-plane picker (origin XY/YZ/XZ). No
           silent default plane; no sketch-on-face in this task. */
        requestPlanePick() {
            this.planePick = true;
            if (K.PartPlanePicker && typeof K.PartPlanePicker.open === 'function') {
                this.planePick = false; K.PartPlanePicker.open(this.app, this); return this;
            }
            if (this.app.toast) this.app.toast('Select a plane');
            return this;
        }

        /* picking filter while in sketch mode: only current sketch +
           projected reference + sketch plane; dim/non-pickable everything else. */
        pickable(entity) {
            if (!this.active) return true;
            if (entity == null) return true; /* allow plane/origin picks */
            if (entity.id && this.sketchId) {
                const part = this.part(), sketch = part.sketch(this.sketchId);
                if (sketch && sketch.entities.some(e => e.id === entity.id)) return true;
            }
            return false; /* everything not in sketch is non-pickable unless projected */
        }

        static isFeatureType(type) { return FEATURE_KINDS.has(type); }
    }

    /* ---- model browser Origin + partitioning (pure, testable) -------- */
    function partitionBrowser(part) {
        const p = part || {};
        return {
            origin: originFrames((p.origin && p.origin.origin) || [0, 0, 0]),
            originVisible: Object.assign({ planes: true, axes: true, center: true }, (p.origin && p.origin.visible) || {}),
            sketches: Array.isArray(p.sketches) ? p.sketches : [],
            features: Array.isArray(p.features) ? p.features : [],
            workFeatures: (Array.isArray(p.features) ? p.features : []).filter(f => f && (f.type === 'workplane' || f.type === 'workaxis' || f.type === 'workpoint')),
            nonWorkFeatures: (Array.isArray(p.features) ? p.features : []).filter(f => f && !(f.type === 'workplane' || f.type === 'workaxis' || f.type === 'workpoint'))
        };
    }

    /* Contextual Sketch ribbon spec (names reuse existing commands; new ones
       registered by installPartSketchMode). No Drawing changes. */
    const SKETCH_RIBBON = Object.freeze([
        { name: 'CREATE', columns: [['line', 'circle', 'arc', 'rectangle'], ['polygon', 'ellipse', 'spline', 'point']] },
        { name: 'MODIFY', columns: [['trim', 'extend', 'offset', 'mirror'], ['move', 'copy', 'rotate', 'scale']] },
        { name: 'CONSTRAIN', columns: [['gc-horizontal', 'gc-vertical', 'gc-coincident'], ['gc-parallel', 'gc-perpendicular', 'gc-tangent'], ['constraint-add', 'part-sketch-edit']] },
        { name: 'PATTERN', columns: [['array', 'mirror']] },
        { name: 'SELECT', columns: [['selectall', 'clear-selection'], ['group', 'ungroup']] },
        { name: 'FORMAT', columns: [['part-sketch-edit']] },
        { name: 'FINISH SKETCH', large: ['part-finish-sketch'], columns: [['part-look-at']] }
    ]);

    /* ---- App wiring -------------------------------------------------- */
    const COMMANDS = [
        ['part-create-sketch', 'Create Sketch', 'S', 'sketch', 'Create a sketch on an origin plane, work plane or planar face'],
        ['part-edit-sketch', 'Edit Sketch', 'PARTEDITSKETCH', 'sketch', 'Re-enter a part sketch in sketch mode'],
        ['part-finish-sketch', 'Finish Sketch', 'FINISHSKETCH', 'finish', 'Finish the active part sketch and restore the view'],
        ['part-look-at', 'Look At', 'F6', 'lookat', 'Re-align the view to the sketch plane'],
        /* Canonical core commands (spec item #5). */
        ['sketch.start', 'Start Sketch', 'SKETCH.START', 'sketch', 'Start a sketch on the selected plane or face'],
        ['sketch.finish', 'Finish Sketch', 'SKETCH.FINISH', 'finish', 'Finish the active sketch and rebuild dependents'],
        ['sketch.edit', 'Edit Sketch', 'SKETCH.EDIT', 'sketch', 'Edit an existing sketch and rebuild on finish']
    ];

    function installPartSketchMode(App) {
        const proto = App.prototype, U = K.UI;
        if (U) {
            for (const [id, label, alias, icon, description] of COMMANDS)
                if (!U.commands.some(c => c.id === id)) U.commands.push({ id, label, alias, icon, description });
            U.groups = U.groups || {};
            U.groups['PART SKETCH'] = SKETCH_RIBBON;
            if (Array.isArray(U.tabOrder) && !U.tabOrder.includes('PART SKETCH')) U.tabOrder.push('PART SKETCH');
        }

        proto.sketchMode = function () { return this._sketchMode || (this._sketchMode = new SketchMode(this)); };

        /* Step 3 (R2): one 3-plane picker. */
        if (K.PartPlanePicker && typeof K.PartPlanePicker.registerCommands === 'function')
            K.PartPlanePicker.registerCommands(App);

        if (typeof document !== 'undefined') document.addEventListener('click', event => {
            const target = event.target && event.target.closest && event.target.closest('[data-sketch-edit]');
            if (!target || !target.dataset || !target.dataset.sketchEdit) return;
            const app = root.axion || root;
            event.preventDefault(); event.stopPropagation();
            if (app && app.sketchMode) app.sketchMode().edit(target.dataset.sketchEdit);
        });

        const run = proto.run;
        proto.run = async function (id, ...args) {
            const mode = this.sketchMode();
            if (id === 'sketch.finish' || id === 'part-finish-sketch') { mode.finish(); return; }
            if (id === 'sketch.edit') { const id2 = args[0] || this.contextSketch || mode.sketchId; mode.edit(id2, { animate: args[1] !== false }); return; }
            if (id === 'part-create-sketch') {
                this.cancel(false);
                /* immediate plane selection precedence */
                let plane = args[0];
                if (!plane) {
                    const picked = root.axion && root.axion.partSelectedRef;
                    if (picked && picked.kind === 'face') plane = { type: 'face', body: picked.entity, face: picked, reversed: !!args[1] };
                }
                if (!plane) { /* nothing selected -> prompt to pick a plane/planar face */ return mode.requestPlanePick(); }
                const sketchId = mode.createSketch(plane, args[2], { reversed: !!args[1], animate: args[3] !== false });
                this.toast && this.toast('Sketch created.'); return sketchId;
            }
            if (id === 'part-create-sketch-xy' || id === 'part-create-sketch-xz' || id === 'part-create-sketch-yz') {
                this.cancel(false); const planeType = id.slice('part-create-sketch-'.length);
                const sketchId = mode.createSketch({ type: planeType }, null, { animate: args[0] !== false });
                this.toast && this.toast('Sketch created.'); return sketchId;
            }
            if (id === 'part-edit-sketch') { const id2 = args[0] || this.contextSketch || mode.sketchId; mode.edit(id2, { animate: args[1] !== false }); return; }
            if (id === 'sketch.start') { this.cancel(false); if (args[0]) return mode.createSketch(args[0], args[1], { animate: args[2] !== false }); return mode.requestPlanePick(); }
            if (id === 'part-look-at') { return mode.lookAt(); }
            return run.call(this, id, ...args);
        };

        /* Model browser: Origin folder + (existing part sections handled by part-ui). */
        const renderBrowserTree = proto.renderBrowserTree;
        proto.renderBrowserTree = function (query) {
            const html = renderBrowserTree.call(this, query);
            if (!this.doc || !this.doc.part) return html;
            const part = this.ensurePart ? this.ensurePart() : (this.part || {});
            const b = partitionBrowser(part);
            const esc = (U && U.escape) ? U.escape : (s => String(s));
            const icon = (U && U.icon) ? U.icon : (() => '');
            const eye = (on, which='planes') => `<button class="browser-eye" data-origin-toggle="planes" title="Show/Hide">${on ? '◉' : '○'}</button>`;
            const mode = this.sketchMode();
            let originChildren = '';
            for (const p of b.origin.planes)
                originChildren += `<div class="browser-row browser-view" data-action="part-create-sketch-${esc(p.id)}" data-origin-plane="${esc(p.label)}" data-origin-cmd="part-create-sketch-${esc(p.id)}" title="Create sketch / pick ${esc(p.label)} plane">${icon('surface')}<span>${esc(p.label)} plane</span>${eye(b.originVisible.planes)}</div>`;
            for (const a of b.origin.axes)
                originChildren += `<div class="browser-row browser-view" title="${esc(a.label)} axis">${icon('centerline')}<span>${esc(a.label)} axis</span>${eye(b.originVisible.axes)}</div>`;
            originChildren += `<div class="browser-row browser-view" title="Center point">${icon('point')}<span>${esc(b.origin.center.label)}</span>${eye(b.originVisible.center)}</div>`;
            const open = (this.browserExpanded && this.browserExpanded.has('origin')) ? 'open' : '';
            const section = `<div class="browser-section ${open}"><button class="browser-section-head" data-browser-toggle="origin" aria-expanded="${!!open}">${icon(open ? 'chevron-down' : 'chevron-right')}<span>Origin</span></button><div class="browser-children">${originChildren}</div></div>`;
            /* insert Origin just inside the part section; keep existing markup intact. */
            if (html.includes('part-sketches')) return html.replace(/(<div class="browser-section[^"]*"[^>]*>\s*<button class="browser-section-head" data-browser-toggle="part-sketches")/, section + '$1');
            return html.replace(/<\/div>\s*$/, section + '</div>');
        };

        /* Undo merge (TASK-3): part edits already go through doc.transaction;
           drive part-undo/redo from the single doc-level history + resync. */
        const syncPart = app => { if (!app.doc) return; app.part = new K.PartDocument(app.doc.part || { name: app.doc.name }); app.partDoc = app.doc; app.partBodyIds = []; if (app.part) app.part.result = null; };
        proto.partUndo = async function () { if (!this.doc) return; this.doc.undo(); syncPart(this); if (this.refresh) this.refresh(); };
        proto.partRedo = async function () { if (!this.doc) return; this.doc.redo(); syncPart(this); if (this.refresh) this.refresh(); };

        /* Sketch-entity picking: clicks/window selection resolve sketch
           entities (they are not doc.entities, so the doc index never hits
           them — which made Group etc. unreachable with the mouse). */
        const segDist2 = (p, a, b) => { const vx = b[0] - a[0], vy = b[1] - a[1], wx = p[0] - a[0], wy = p[1] - a[1], L = vx * vx + vy * vy, t = L ? Math.max(0, Math.min(1, (wx * vx + wy * vy) / L)) : 0; return Math.hypot(wx - t * vx, wy - t * vy); };
        function sketchHit(app, point, filter) {
            const m = app.sketchMode ? app.sketchMode() : null; if (!m || !m.active || !app.camera) return null;
            const part = m.part ? m.part() : (app.ensurePart ? app.ensurePart() : null);
            const sk = part && part.sketch ? part.sketch(m.sketchId) : null; if (!sk) return null;
            let best = null;
            for (const e of sk.entities) {
                if (filter && !filter(e)) continue;
                let d = Infinity;
                if (e.type === 'CIRCLE' || e.type === 'ARC') {
                    const axes = K.Geo && K.Geo.conicAxes ? K.Geo.conicAxes(e) : null;
                    const c = app.camera.project(e.center || e.position || [0, 0, 0]);
                    const r = axes ? Math.abs(app.camera.project(V.add(e.center, axes.x))[0] - c[0]) : 0;
                    d = Math.abs(Math.hypot(point[0] - c[0], point[1] - c[1]) - r);
                    if (e.type === 'ARC' && axes) { const a = app.camera.project(V.add(e.center, axes.x)), b = app.camera.project(V.add(e.center, V.mul(axes.x, -1))); d = Math.min(d, Math.hypot(point[0] - a[0], point[1] - a[1]), Math.hypot(point[0] - b[0], point[1] - b[1])); }
                } else {
                    const pts = e.points || (e.position ? [e.position] : []);
                    if (!pts.length) continue;
                    const sp = pts.map(q => app.camera.project(q));
                    if (sp.length === 1) d = Math.hypot(sp[0][0] - point[0], sp[0][1] - point[1]);
                    else { const n = e.closed ? sp.length : sp.length - 1; for (let i = 0; i < n; i++) d = Math.min(d, segDist2(point, sp[i], sp[(i + 1) % sp.length])); }
                }
                if (d <= 9 && (!best || d < best.distance)) best = { e, distance: d };
            }
            return best ? { e: best.e, distance: best.distance, depth: 0, segments: [], faces: [], g: { segments: [], triangles: [], points: [], texts: [] } } : null;
        }
        const baseHit = proto.hit;
        if (typeof baseHit === 'function') proto.hit = function (p, filter = null) { const h = baseHit.call(this, p, filter); if (h) return h; try { return sketchHit(this, p, filter); } catch { return null; } };
        const baseSelectWindow = proto.selectWindow;
        if (typeof baseSelectWindow === 'function') proto.selectWindow = function (a, b, add) {
            const r = baseSelectWindow.call(this, a, b, add);
            try {
                const m = this.sketchMode ? this.sketchMode() : null;
                if (m && m.active && K.PartSketchDraw && m.plane) {
                    const part = m.part ? m.part() : (this.ensurePart ? this.ensurePart() : null);
                    const sk = part && part.sketch ? part.sketch(m.sketchId) : null;
                    if (sk) {
                        const la = K.PartSketchDraw.toLocal2(m.plane, this.snapPoint(a)), lb = K.PartSketchDraw.toLocal2(m.plane, this.snapPoint(b));
                        const ids = K.PartSketchDraw.rectSelect(sk, [la[0], la[1], lb[0], lb[1]], b[0] < a[0] ? 'crossing' : 'window', m.plane);
                        if (ids.length) { for (const id of ids) this.doc.selection.add(id); this.selectionChanged(); }
                    }
                }
            } catch { /* best-effort sketch window selection */ }
            return r;
        };

        /* plane-pick: after a selection, create a sketch on a picked planar face. */
        const selectAt = proto.selectAt;
        proto.selectAt = function (...a) {
            const r = selectAt.apply(this, a); const mode = this.sketchMode();
            if (mode.planePick) {
                const picked = this.partSelectedRef;
                if (picked && picked.kind === 'face') {
                    mode.planePick = false;
                    try { mode.createSketch({ type: 'face', body: picked.entity, face: picked }, null, { animate: true }); if (this.toast) this.toast('Sketch created.'); }
                    catch (e) { mode.planePick = true; if (this.fail) this.fail(e); else if (this.toast) this.toast(e.message, true); }
                }
            }
            return r;
        };

        /* render Origin + sketch grid/origin/axes overlay (best-effort canvas). */
        const drawOverlay = proto.drawOverlay;
        proto.drawOverlay = function (ctx) {
            const r = drawOverlay.call(this, ctx);
            try { drawOriginOverlay(this, ctx); const mode = this.sketchMode(); if (mode.active) { drawSketchGrid(this, ctx, mode); drawSketchEntities(this, ctx, mode); } } catch (e) { /* overlay best-effort */ }
            return r;
        };

        /* F6 Look At + ESC-in-sketch-mode (additive; preserves app ESC). */
        const keyDown = proto.keyDown;
        proto.keyDown = function (event) {
            if (event && !event.defaultPrevented && event.key === 'F6') { event.preventDefault(); this.run('part-look-at').catch(e => this.fail(e)); return; }
            return keyDown.call(this, event);
        };

        /* expose pieces for reuse + tests */
    }

    const SQ = 50; /* origin square half-size in world units */
    function project(cam, p) { return cam.project(p); }
    function drawOriginOverlay(app, ctx) {
        if (!app.doc || !app.doc.part || !app.camera) return;
        const part = app.ensurePart ? app.ensurePart() : app.part; const b = partitionBrowser(part || {});
        const cam = app.camera, V3 = K.Math.V;
        const colors = { xy: 'rgba(120,170,255,0.18)', xz: 'rgba(120,255,170,0.16)', yz: 'rgba(255,180,120,0.16)' };
        ctx.save();
        if (b.originVisible.planes) for (const p of b.origin.planes) {
            const c = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, d]) => project(cam, V3.add(p.origin, V3.add(V3.mul(p.x, a * SQ), V3.mul(p.y, d * SQ)))));
            if (!c.every(q => q[2] >= 0 && q[2] <= 1)) { /* still try */ }
            const hot = app.hoverOrigin === p.id || (app.highlightedPlane && ({ origin_xy: 'xy', origin_yz: 'yz', origin_xz: 'xz' }[app.highlightedPlane] || app.highlightedPlane) === p.id);
            ctx.beginPath(); ctx.moveTo(c[0][0], c[0][1]); for (let i = 1; i < 4; i++) ctx.lineTo(c[i][0], c[i][1]); ctx.closePath();
            ctx.fillStyle = hot ? (colors[p.id] || 'rgba(120,170,255,0.22)') : 'rgba(140,160,185,0.05)';
            ctx.fill();
            ctx.strokeStyle = hot ? '#ffd24d' : 'rgba(150,180,210,0.22)';
            ctx.lineWidth = hot ? 2.5 : 1;
            ctx.stroke();
        }
        if (b.originVisible.axes) {
            const axes = b.origin.axes; const len = SQ * 1.4;
            for (const a of axes) { const s = project(cam, a.origin), e = project(cam, V3.add(a.origin, V3.mul(a.direction, len)));
                ctx.strokeStyle = a.id === 'x' ? '#e06666' : a.id === 'y' ? '#6aa84f' : '#6a9ad9'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(s[0], s[1]); ctx.lineTo(e[0], e[1]); ctx.stroke(); }
        }
        if (b.originVisible.center) { const s = project(cam, b.origin.center.origin); ctx.fillStyle = '#ffd24d'; ctx.beginPath(); ctx.arc(s[0], s[1], 3, 0, Math.PI * 2); ctx.fill(); }
        drawTriad(ctx, cam);
        ctx.restore();
    }
    /* Task 2 — Origin triad, bottom-left corner: X red, Y green, Z blue + '0,0,0'. */
    function drawTriad(ctx, cam) {
        if (!ctx) return;
        const W = ctx.canvas ? ctx.canvas.width : 800, H = ctx.canvas ? ctx.canvas.height : 600;
        const size = 42, ox = size + 14, oy = H - size - 14;
        const right = (cam && cam.right) || [1, 0, 0], up = (cam && cam.up) || [0, 1, 0];
        const axes = [{ label: 'X', v: [1, 0, 0], color: '#e06666' }, { label: 'Y', v: [0, 1, 0], color: '#6aa84f' }, { label: 'Z', v: [0, 0, 1], color: '#6a9ad9' }];
        ctx.save(); ctx.setLineDash([]); ctx.lineWidth = 2; ctx.font = '10px sans-serif'; ctx.textBaseline = 'middle';
        ctx.fillStyle = '#8a94a3'; ctx.fillText('0,0,0', ox + 8, oy + 14);
        ctx.fillStyle = '#11161d'; ctx.beginPath(); ctx.arc(ox, oy, 3, 0, Math.PI * 2); ctx.fill();
        for (const a of axes) {
            const sx = a.v[0] * right[0] + a.v[1] * right[1] + a.v[2] * right[2];
            const sy = a.v[0] * up[0] + a.v[1] * up[1] + a.v[2] * up[2];
            const ex = ox + sx * size, ey = oy - sy * size;
            ctx.strokeStyle = a.color; ctx.beginPath(); ctx.moveTo(ox, oy); ctx.lineTo(ex, ey); ctx.stroke();
            ctx.fillStyle = a.color; ctx.fillText(a.label, ex + (sx >= 0 ? 4 : -10), ey - (sy >= 0 ? 8 : -8));
        }
        ctx.restore();
    }

    function drawSketchGrid(app, ctx, mode) {
        /* Step 2 (R1.3-R1.4): sketch grid exists ONLY in Sketch Mode, on the
           sketch plane; it disappears when the sketch closes and is never
           drawn in Part Model Mode. Honour the explicit grid setting. */
        if (!app.camera || !mode.plane) return; if (app.settings && app.settings.grid === false) return; const cam = app.camera, f = mode.plane, V3 = K.Math.V;
        const spacing = (app.settings && app.settings.snapSpacing) || 10, half = 200, n = Math.min(40, Math.floor(half / spacing));
        ctx.save(); ctx.strokeStyle = 'rgba(140,170,200,0.25)'; ctx.lineWidth = 1; ctx.setLineDash([2, 3]);
        for (let i = -n; i <= n; i++) { const a = i * spacing;
            const p1 = project(cam, V3.add(f.origin, V3.add(V3.mul(f.x, a), V3.mul(f.y, -n * spacing)))), p2 = project(cam, V3.add(f.origin, V3.add(V3.mul(f.x, a), V3.mul(f.y, n * spacing))));
            const q1 = project(cam, V3.add(f.origin, V3.add(V3.mul(f.y, a), V3.mul(f.x, -n * spacing)))), q2 = project(cam, V3.add(f.origin, V3.add(V3.mul(f.y, a), V3.mul(f.x, n * spacing))));
            ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.moveTo(q1[0], q1[1]); ctx.lineTo(q2[0], q2[1]); ctx.stroke(); }
        /* sketch origin + local axes */
        const o = project(cam, f.origin), ax = project(cam, V3.add(f.origin, V3.mul(f.x, spacing))), ay = project(cam, V3.add(f.origin, V3.mul(f.y, spacing)));
        ctx.setLineDash([]); ctx.strokeStyle = '#e06666'; ctx.beginPath(); ctx.moveTo(o[0], o[1]); ctx.lineTo(ax[0], ax[1]); ctx.stroke();
        ctx.strokeStyle = '#6aa84f'; ctx.beginPath(); ctx.moveTo(o[0], o[1]); ctx.lineTo(ay[0], ay[1]); ctx.stroke(); ctx.fillStyle = '#ffd24d'; ctx.beginPath(); ctx.arc(o[0], o[1], 3, 0, Math.PI * 2); ctx.fill(); ctx.restore();
    }

    /* Full sketch rendering: draw current sketch entities (world-space) in
       sketch color; construction dashed; projected reference dimmed. */
    function drawSketchEntities(app, ctx, mode) {
        if (!app.camera || !mode.sketchId) return;
        const part = app.ensurePart ? app.ensurePart() : app.part;
        const sketch = part && part.sketch ? part.sketch(mode.sketchId) : null;
        if (!sketch || !Array.isArray(sketch.entities)) return;
        if (sketch.hidden) return;
        const cam = app.camera, V3 = K.Math.V;
        ctx.save();
        for (const e of sketch.entities) {
            if (!e) continue;
            const construction = !!e.construction;
            const reference = e.projected || e.reference || e.role === 'reference';
            ctx.setLineDash(construction || reference ? [3, 3] : []);
            ctx.lineWidth = construction || reference ? 1 : 1.4;
            ctx.strokeStyle = reference ? 'rgba(120,150,190,0.6)' : construction ? '#8a94a3' : '#0e7c8f';
            ctx.fillStyle = reference ? 'rgba(120,150,190,0.6)' : construction ? '#8a94a3' : '#0e7c8f';
            try { drawSketchEntity(ctx, cam, e, V3); } catch (err) { /* entity best-effort */ }
        }
        ctx.setLineDash([]); ctx.restore();
    }

    function drawSketchEntity(ctx, cam, e, V3) {
        const type = (e.type || '').toUpperCase();
        const P = p => project(cam, [p[0], p[1], p[2] || 0]);
        if (type === 'LINE' || type === 'CONSTRUCTION') {
            const a = e.points ? e.points[0] : e.start, b = e.points ? e.points[1] : e.end;
            if (!a || !b) return;
            const p1 = P(a), p2 = P(b);
            ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.stroke();
        } else if (type === 'POLYLINE' || type === 'RECTANGLE') {
            const pts = e.points || [];
            if (!pts.length) return;
            ctx.beginPath();
            const first = P(pts[0]); ctx.moveTo(first[0], first[1]);
            for (let i = 1; i < pts.length; i++) { const q = P(pts[i]); ctx.lineTo(q[0], q[1]); }
            if (e.closed) ctx.closePath();
            ctx.stroke();
        } else if (type === 'CIRCLE') {
            const c = P(e.center || e.position || [0, 0, 0]); const r = Number(e.radius) || 0;
            /* approximate screen radius */
            const edge = P(V3.add(e.center || e.position || [0, 0, 0], [r, 0, 0]));
            const rr = Math.hypot(edge[0] - c[0], edge[1] - c[1]);
            ctx.beginPath(); ctx.arc(c[0], c[1], rr, 0, Math.PI * 2); ctx.stroke();
        } else if (type === 'ARC') {
            const c = P(e.center || [0, 0, 0]); const r = Number(e.radius) || 0;
            const edge = P(V3.add(e.center || [0, 0, 0], [r, 0, 0]));
            const rr = Math.hypot(edge[0] - c[0], edge[1] - c[1]);
            const a0 = Number(e.startAngle) || 0, a1 = Number(e.endAngle) || 0;
            ctx.beginPath(); ctx.arc(c[0], c[1], rr, -a0, -a1, false); ctx.stroke();
        } else if (type === 'POINT' || type === 'CENTERMARK') {
            const p = P(e.position || e.center || [0, 0, 0]);
            ctx.beginPath(); ctx.arc(p[0], p[1], 2.5, 0, Math.PI * 2); ctx.fill();
        } else if (Array.isArray(e.points) && e.points.length >= 2) {
            const p1 = P(e.points[0]); const p2 = P(e.points[1]);
            ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]); ctx.stroke();
        }
    }

    K.installPartSketchMode = installPartSketchMode;
    K.PartSketchMode = { SketchMode, ORIGIN_PLANES, ORIGIN_AXES, CENTER_POINT, originFrames, explicitFrame, planeFromFace, planeCameraPose, applyPlaneCamera, setViewToPlane, partitionBrowser, SKETCH_RIBBON, COMMANDS };
    if (typeof module !== 'undefined' && module.exports) module.exports = K.PartSketchMode;
})(typeof globalThis !== 'undefined' ? globalThis : this);
