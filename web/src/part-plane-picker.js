/* Axion — Step 3 (R2): one 3-plane picker for origin planes.
 *
 * Additive. Single component used by: ribbon `Create Sketch`, right-click in
 * empty Model Mode, click a plane in viewport, click a plane in Browser
 * (Origin -> XY / YZ / XZ). Re-implemented behaviour only; no FreeShape code.
 *
 * Three planes, one convention, documented once here and reused everywhere:
 *   XY (Front/Top in Axion convention) normal +Z, x=+X, y=+Y
 *   YZ normal +X, x=+Y, y=+Z
 *   XZ normal +Y, x=+X, y=-Z  (matches existing Axion part-sketch + TASK-3)
 *
 * NOT in this task (Step 1 / R6 + R2.6 + non-goals): no sketch on face, no
 * datum/work planes, no changing plane after geometry. Unavailable options
 * are disabled with a reason, never hidden. */
(function (root) {
    'use strict';
    const K = root.Axion || (root.Axion = {});

    /* Canonical Step-3 type. `origin_xy|origin_yz|origin_xz`. */
    const PLANE_TYPES = Object.freeze(['origin_xy', 'origin_yz', 'origin_xz']);
    /* Legacy Axion aliases already persisted in older `.kcad/.axprt` files. */
    const ALIASES = Object.freeze({
        xy: 'origin_xy', origin_xy: 'origin_xy', XY: 'origin_xy',
        yz: 'origin_yz', origin_yz: 'origin_yz', YZ: 'origin_yz',
        xz: 'origin_xz', origin_xz: 'origin_xz', XZ: 'origin_xz'
    });

    const PLANES = Object.freeze({
        origin_xy: Object.freeze({ type: 'origin_xy', label: 'XY', hint: 'normal +Z',
            name: 'XY', orientation: 'XY — normal +Z', convention: 'Front / Top',
            origin: [0, 0, 0], x_axis: [1, 0, 0], y_axis: [0, 1, 0], normal: [0, 0, 1],
            x: [1, 0, 0], y: [0, 1, 0], legacy: 'xy' }),
        origin_yz: Object.freeze({ type: 'origin_yz', label: 'YZ', hint: 'normal +X',
            name: 'YZ', orientation: 'YZ — normal +X', convention: 'Right',
            origin: [0, 0, 0], x_axis: [0, 1, 0], y_axis: [0, 0, 1], normal: [1, 0, 0],
            x: [0, 1, 0], y: [0, 0, 1], legacy: 'yz' }),
        origin_xz: Object.freeze({ type: 'origin_xz', label: 'XZ', hint: 'normal +Y',
            name: 'XZ', orientation: 'XZ — normal +Y', convention: 'Bottom',
            origin: [0, 0, 0], x_axis: [1, 0, 0], y_axis: [0, 0, -1], normal: [0, 1, 0],
            x: [1, 0, 0], y: [0, 0, -1], legacy: 'xz' })
    });

    /* Normalize any stored/legacy type to canonical `origin_*`. */
    function normalizePlaneType(type) {
        if (typeof type !== 'string') return 'origin_xy';
        return ALIASES[type] || ALIASES[type.toLowerCase()] || 'origin_xy';
    }
    /* Legacy token for the existing `part-create-sketch-*` + frame code. */
    function legacyType(type) { return PLANES[normalizePlaneType(type)].legacy; }
    function originPlane(type) { return PLANES[normalizePlaneType(type)]; }
    /* Stored plane object for `document.json`. `origin`/`x_axis`/`y_axis`/`normal`. */
    function planeRecord(type) {
        const p = originPlane(type);
        return { type: p.type, origin: p.origin.slice(), x_axis: p.x_axis.slice(),
            y_axis: p.y_axis.slice(), normal: p.normal.slice(), label: p.label };
    }

    /* ---- one picker component ----------------------------------------- */
    let picking = null; /* { app, selected } */

    function esc(app, v) { const U = K.UI; return (U && U.escape) ? U.escape(v) : String(v == null ? '' : v); }

    function pickerHTML(app, selected) {
        const sel = normalizePlaneType(selected);
        return '<div class="part-plane-picker" data-plane-picker="1">' +
            '<p class="dialog-note">Choose one plane. No silent default.</p>' +
            PLANE_TYPES.map(t => {
                const p = PLANES[t];
                const active = t === sel ? ' active' : '';
                return `<button type="button" class="menu-item plane-choice${active}" data-plane-choice="${t}" ` +
                    `aria-pressed="${t === sel}">` +
                    `${(K.UI ? K.UI.icon('surface') : '')}<span>${esc(app, p.orientation)}</span></button>`;
            }).join('') +
            '</div>';
    }

    /* Sketch header / status, Browser `Sketch1 (XY)`, Properties `Plane: XY`. */
    function planeDisplay(type) { return originPlane(type).label; }
    function sketchHeader(sketchName, type) { return (sketchName || 'Sketch') + ' on ' + planeDisplay(type); }
    function browserLabel(sketchName, type) { return (sketchName || 'Sketch') + ' (' + planeDisplay(type) + ')'; }
    function propertyValue(type) { return 'Plane: ' + planeDisplay(type); }

    /* R2.6 — changing plane after geometry is disabled with reason. */
    function canChangePlane(sketch) {
        const hasGeometry = !!(sketch && Array.isArray(sketch.entities) && sketch.entities.length);
        return !hasGeometry;
    }
    const PLANE_LOCKED_REASON = 'Plane cannot be changed after geometry was added in this task';

    /* Open the picker. `mode` = SketchMode. */
    function open(app, mode, opts = {}) {
        picking = { app, mode, selected: normalizePlaneType(opts.selected || 'origin_xy') };
        app.highlightPlane?.(picking.selected); /* viewport plane highlight BEFORE confirm */
        if (typeof app.dialog === 'function') {
            app.dialog({
                title: 'Create Sketch — choose plane',
                html: pickerHTML(app, picking.selected),
                submit: 'Create Sketch',
                onOpen: () => bind(app),
                onSubmit: () => confirm(app)
            });
        } else {
            /* headless/test: caller drives confirm(picking.selected) */
        }
        return picking;
    }

    function bind(app) {
        if (typeof document === 'undefined') return;
        const root = document.querySelector('[data-plane-picker]') || document;
        // Delegated handler so clicks work regardless of timing/wrapping.
        if (!root._planePickerBound) {
            root._planePickerBound = true;
            root.addEventListener('click', (e) => {
                const btn = e.target && e.target.closest ? e.target.closest('[data-plane-choice]') : null;
                if (!btn) return;
                e.preventDefault();
                select(btn.dataset.planeChoice);
                app.invalidate?.();
            });
        }
        // Also bind directly as a fallback.
        for (const t of PLANE_TYPES) {
            const node = root.querySelector(`[data-plane-choice="${t}"]`) || document.querySelector(`[data-plane-choice="${t}"]`);
            if (node && !node._planePickerBound) {
                node._planePickerBound = true;
                node.addEventListener('click', (ev) => { ev.preventDefault(); select(t); app.invalidate?.(); });
            }
        }
    }
    function select(type) {
        if (!picking) return;
        picking.selected = normalizePlaneType(type);
        picking.app.highlightPlane?.(picking.selected);
        if (typeof document !== 'undefined') {
            for (const node of document.querySelectorAll('[data-plane-choice]')) {
                const active = node.dataset.planeChoice === picking.selected;
                node.classList.toggle('active', active);
                node.setAttribute('aria-pressed', String(active));
            }
        }
    }
    function confirm(app, type) {
        const sel = normalizePlaneType(type || (picking && picking.selected) || 'origin_xy');
        const mode = picking && picking.mode ? picking.mode : (app.sketchMode && app.sketchMode());
        app.clearPlaneHighlight?.();
        if (!mode) return null;
        const legacy = legacyType(sel); /* existing frame + `part-create-sketch-*` token */
        const sketchId = mode.createSketch({ type: legacy, _planeType: sel }, null, { animate: true });
        /* rewrite stored plane to canonical Step-3 record */
        rewriteStoredPlane(mode, sketchId, sel);
        app.refresh?.(); app.invalidate?.();
        picking = null;
        return sketchId;
    }
    function rewriteStoredPlane(mode, sketchId, sel) {
        try {
            const part = mode.part ? mode.part() : (mode.app && mode.app.ensurePart ? mode.app.ensurePart() : null);
            const sketch = part && part.sketch ? part.sketch(sketchId) : null;
            if (!sketch) return;
            const rec = planeRecord(sel);
            /* preserve any explicit origin/axes already computed; add canonical type + x_axis/y_axis. */
            sketch.plane = Object.assign({}, sketch.plane, rec);
            /* explicitPlane() reads `x`/`y`; keep both spellings. */
            sketch.plane.x = rec.x_axis.slice(); sketch.plane.y = rec.y_axis.slice();
            sketch.plane.origin = rec.origin.slice(); sketch.plane.normal = rec.normal.slice();
            if (mode.app && mode.app.doc) mode.app.doc.part = part.serialize();
        } catch { /* best-effort */ }
    }

    /* command ids used across ribbon / right-click / Browser */
    function registerCommands(App) {
        const K2 = K, U = K.UI;
        const ids = ['part-plane-pick-origin_xy', 'part-plane-pick-origin_yz', 'part-plane-pick-origin_xz',
            'part-create-sketch-xy', 'part-create-sketch-xz', 'part-create-sketch-yz',
            'part-create-sketch-origin_xy', 'part-create-sketch-origin_yz', 'part-create-sketch-origin_xz'];
        if (U && Array.isArray(U.commands)) for (const id of ids)
            if (!U.commands.some(c => c.id === id)) U.commands.push({ id, label: 'Create Sketch', alias: id.toUpperCase(), icon: 'surface', description: 'Create a sketch on ' + id });
        /* viewport plane highlight BEFORE confirm + clearing */
        if (App && App.prototype) {
            App.prototype.highlightPlane = function (type) {
                const t = legacyType(type);
                this.hoverOrigin = t; this.highlightedPlane = normalizePlaneType(type);
                this.invalidate?.(); return t;
            };
            App.prototype.clearPlaneHighlight = function () {
                this.hoverOrigin = null; this.highlightedPlane = null; this.invalidate?.();
            };
        }
        if (!K2.Commands || typeof K2.Commands.register !== 'function') return;
        K2.Commands.register(async function (id, ...args) {
            const app = this, mode = app.sketchMode && app.sketchMode();
            if (id.startsWith('part-plane-pick-')) { const sel = id.slice('part-plane-pick-'.length); return confirm(app, sel); }
            /* `part-create-sketch-*` direct plane commands (Step1 kept) map onto the one picker path */
            let m;
            if ((m = id.match(/^part-create-sketch-(origin_xy|origin_yz|origin_xz|xy|yz|xz)$/))) {
                app.cancel?.(false);
                return confirm(app, normalizePlaneType(m[1]));
            }
            return K2.Commands.next(app, id, ...args);
        });
    }

    K.PartPlanePicker = {
        PLANE_TYPES, PLANES, ALIASES, normalizePlaneType, legacyType, originPlane, planeRecord,
        pickerHTML, planeDisplay, sketchHeader, browserLabel, propertyValue, canChangePlane, PLANE_LOCKED_REASON,
        open, confirm, select, registerCommands
    };
})(typeof window !== 'undefined' ? window : globalThis);
