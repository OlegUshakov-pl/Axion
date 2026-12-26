/* Axion — TASK-3 Phase 3 part-sketch constraints, General Dimension,
   sketch status, drag-with-solver, project geometry. Additive; reuses
   K.Constraints + PartDocument + K.Kernel; does NOT change Drawing behavior. */
(function (root) {
    'use strict';
    const K = root.Axion || (root.Axion = {});
    const clone = v => v == null ? v : JSON.parse(JSON.stringify(v));

    /* Geometric constraints (reuse K.Constraints.TYPES; Smooth added). */
    const GEOMETRIC = Object.freeze(['coincident', 'collinear', 'concentric', 'fixed', 'fix-entity', 'parallel', 'perpendicular', 'horizontal', 'vertical', 'tangent', 'smooth', 'symmetric', 'equal']);
    const DIMENSIONAL = Object.freeze(['distance', 'distance-x', 'distance-y', 'radius', 'diameter', 'angle']);
    const CONSTRAINT_TYPES = Object.freeze([...GEOMETRIC, ...DIMENSIONAL]);

    function C() { return K.Constraints; }

    /* ---- manual constraints ------------------------------------------ */
    function addConstraint(part, sketchId, spec) {
        if (!part.sketch(sketchId)) throw Error('Sketch not found: ' + sketchId);
        if (!CONSTRAINT_TYPES.includes(spec.type) && !(C() && C().TYPES && C().TYPES[spec.type])) throw Error('Unknown constraint: ' + spec.type);
        return part.addSketchConstraint(sketchId, spec);
    }

    /* ---- General Dimension `D`: type from selection ------------------ */
    /* selection = array of {entity} or {entity,point}. returns {type,a,b,...} or null. */
    function inferDimension(selection, sketch) {
        const sel = (selection || []).slice(0, 2); if (!sel.length) return null;
        const find = ref => ref ? ((sketch && sketch.entities || []).find(e => e.id === (ref.entity || ref.id)) || null) : null;
        const a = sel[0], b = sel[1];
        const ea = find(a), eb = find(b);
        /* two points -> distance */
        const isPoint = e => e && String(e.type).toUpperCase() === 'POINT';
        if (sel.length === 2 && a.point && b.point && !isPoint(ea) && !isPoint(eb)) return { type: 'distance', a, b };
        if (sel.length === 2 && isPoint(ea) && isPoint(eb)) return { type: 'distance', a: { entity: a.entity, point: 'position' }, b: { entity: b.entity, point: 'position' } };
        /* two lines -> angle */
        if (sel.length === 2 && isLine(ea) && isLine(eb)) return { type: 'angle', a: { entity: a.entity, segment: a.segment || 0 }, b: { entity: b.entity, segment: b.segment || 0 } };
        /* single line -> length (distance start->end) */
        if (isLine(ea) && !b) { const pts = ea.points; const s = pts[0], e = pts[pts.length - 1]; return { type: 'distance', a: { entity: a.entity, point: 'start' }, b: { entity: a.entity, point: 'end' } }; }
        /* single circle -> diameter; arc -> radius */
        if (ea && String(ea.type).toUpperCase() === 'CIRCLE' && !b) return { type: 'diameter', a: { entity: a.entity, point: 'center' } };
        if (ea && String(ea.type).toUpperCase() === 'ARC' && !b) return { type: 'radius', a: { entity: a.entity, point: 'center' } };
        /* single point -> fixed-ish distance from origin? default distance needs 2; return null */
        return null;
    }
    function isLine(e) { return e && ['LINE', 'POLYLINE'].includes(String(e.type).toUpperCase()); }

    /* add a dimensional constraint; `value` number|expression; `driving` default true. driven=`driving:false`. */
    function addDimension(part, sketchId, inferred, value, opts = {}) {
        if (!inferred) throw Error('Cannot infer a dimension from this selection.');
        const c = clone(inferred); c.value = value;
        c.driving = opts.driving === undefined ? true : !!opts.driving; /* driving default; driven reference = false */
        if (opts.name) { /* hoist to named parameter (existing dN system) */ const id = part.addSketchConstraint(sketchId, c); try { part.dimension(sketchId, id, opts.name); } catch (e) { /* name conflict */ } return id; }
        return part.addSketchConstraint(sketchId, c);
    }

    /* BUG-1 req 6 — dimension type follows placement (mirrors Python core
       axion.core.sketch.dimension_type_for_placement; no new geometry here,
       it only classifies). A plain `distance` dimension placed mostly
       horizontally becomes `horizontal`, mostly vertically `vertical`.
       `a`,`b`,`placement` are 2D points; non-`distance` `base` passes through. */
    function dimensionTypeForPlacement(a, b, placement, base = 'distance') {
        if (base !== 'distance' || !placement || !a || !b) return base;
        const midX = (a[0] + b[0]) / 2, midY = (a[1] + b[1]) / 2;
        const dx = placement[0] - midX, dy = placement[1] - midY;
        if (!Number.isFinite(dx) || !Number.isFinite(dy)) return base;
        if (dx === 0 && dy === 0) return base;
        return Math.abs(dx) >= Math.abs(dy) ? 'horizontal' : 'vertical';
    }

    /* Resolve a 2D local point for a dimension reference inside a sketch. */
    function refPoint2D(sketch, ref, frame) {
        if (!ref) return null;
        const e = (sketch && sketch.entities || []).find(x => x.id === (ref.entity || ref.id));
        if (!e) return null;
        const pts = (K.PartSketchDraw && K.PartSketchDraw.entityPoints2D)
            ? K.PartSketchDraw.entityPoints2D(e, frame) : null;
        if (!pts || !pts.length) return null;
        const key = ref.point;
        if (key === 'start') return pts[0];
        if (key === 'end') return pts[pts.length - 1];
        if (Number.isInteger(key)) return pts[key] || null;
        return pts[0];
    }
    /* Apply placement-based H/V to a plain `distance` dimension (req 6). */
    function applyPlacementType(sketch, inferred, placement, frame) {
        if (!inferred || inferred.type !== 'distance' || !placement) return inferred;
        const a = refPoint2D(sketch, inferred.a, frame), b = refPoint2D(sketch, inferred.b, frame);
        if (a && b) inferred.type = dimensionTypeForPlacement(a, b, placement);
        return inferred;
    }

    /* ---- sketch status ----------------------------------------------- */
    /* Core vocabulary (AXION-FUSION-WORKFLOW BUG-1 req 8):
       under_constrained / fully_constrained / over_constrained / conflicting. */
    function normalizeStatus(report, dof) {
        if (!report || !report.converged || (report.conflicts || []).length) return 'conflicting';
        if ((report.redundantEquations || 0) > 0) return 'over_constrained';
        if (report.status === 'inactive') return dof === 0 ? 'under_constrained' : 'under_constrained';
        if (dof === 0) return 'fully_constrained';
        return 'under_constrained';
    }
    function sketchStatus(part, sketchId) {
        const sketch = part.sketch(sketchId); if (!sketch) throw Error('Sketch not found: ' + sketchId);
        let report;
        try { report = part.solveSketch(sketchId, { apply: false }); } catch (e) { return { status: 'failed-to-converge', converged: false, degreesOfFreedom: null, message: e.message, error: e.message, constraints: (sketch.constraints || []).length, driven: [] }; }
        const inactive = report.status === 'inactive';
        /* unconstrained sketch: report real DOF (scalar count), not 'inactive'+0 */
        const dof = inactive ? scalarCount(sketch) : (report.degreesOfFreedom == null ? null : report.degreesOfFreedom);
        const fully = report.converged && !inactive && dof === 0;
        /* BUG-1 req 8: expose core status vocabulary + keep solver-native one. */
        const status = inactive ? (dof === 0 ? 'under_constrained' : 'under_constrained') : normalizeStatus(report, dof);
        const message = !report.converged ? 'Over-constrained / conflicting: ' + report.status
            : status === 'over_constrained' ? 'Over-constrained: ' + (report.redundantEquations || 0) + ' redundant'
            : fully ? 'Fully constrained'
            : 'Under-constrained: ' + (dof == null ? '' : dof + ' degree' + (dof === 1 ? '' : 's') + ' of freedom');
        return { status, solverStatus: report.status, converged: report.converged, degreesOfFreedom: dof, dof, redundantEquations: report.redundantEquations, conflicting: (report.conflicts || []).length > 0 || !report.converged, conflicts: report.conflicts || [], fullyConstrained: fully, message, constraints: (sketch.constraints || []).length, driven: drivenDims(part, sketchId) };
    }
    function scalarCount(sketch) { let n = 0; for (const e of (sketch.entities || [])) { const t = String(e.type || '').toUpperCase(); if (t === 'POINT') n += 2; else if (t === 'CIRCLE') n += 3; else if (t === 'ARC') n += 5; else if (t === 'LINE' || t === 'POLYLINE') n += 2 * ((e.points || []).length); } return n; }
    function drivenDims(part, sketchId) { /* driven(reference) list from solver view */ try { return drivenOnSketch(part, sketchId); } catch (e) { return []; } }
    function drivenOnSketch(part, sketchId) {
        /* reuse K.Constraints.driven on a probe sketch plane */
        if (!K.Drawing || !C()) return [];
        const sketch = part.sketch(sketchId); if (!sketch) return [];
        const probe = new K.Drawing('probe'); probe.units = part.units || 'mm'; probe.entities = clone(sketch.entities); probe.byId = new Map(probe.entities.map(e => [e.id, e]));
        const prod = K.Production.ensure(probe); const plane = K.PartSketchMode ? K.PartSketchMode.explicitFrame(sketch.plane) : { origin: [0, 0, 0], x: [1, 0, 0], y: [0, 1, 0] };
        prod.parametric = { enabled: true, units: sketch.units || probe.units, plane, parameters: clone(part.parameters || []), constraints: clone(sketch.constraints || []) };
        return C().driven(probe);
    }

    /* BUG-1 req 7/8 — render sketch status: DOF + status + conflicting dims
       highlighted + reference/driven list. Pure string; caller injects. */
    function escStatus(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
    function sketchStatusHTML(s) {
        if (!s) return '';
        const cls = s.status === 'conflicting' ? 'conflicting' : s.status === 'over_constrained' ? 'over-constrained'
            : s.status === 'fully_constrained' ? 'fully-constrained' : 'under-constrained';
        const dof = s.dof == null ? '?' : s.dof;
        const conflicts = (s.conflicts || []).map(c => escStatus(typeof c === 'string' ? c : (c.id || c.constraint || c.type || JSON.stringify(c))));
        /* conflicting dimension ids highlighted; user can delete or convert to reference */
        const conflictingIds = conflicts.length ? '<div class="sketch-conflicts">Conflicting: ' + conflicts.join(', ') + '</div>' : '';
        const driven = (s.driven || []).map(d => escStatus(d.id + (d.value != null ? '=' + d.value : '')));
        const drivenHtml = driven.length ? '<div class="sketch-driven">Reference/driven: ' + driven.join(', ') + '</div>' : '';
        return `<div class="sketch-status ${cls}" data-status="${escStatus(s.status)}" data-dof="${escStatus(dof)}">` +
            `<span class="sketch-status-label">${escStatus(s.message || s.status)}</span>` +
            `<span class="sketch-dof">DOF ${escStatus(dof)}</span>` + conflictingIds + drivenHtml + `</div>`;
    }
    /* Render into a `#sketch-status` element when present (no-op otherwise). */
    function renderSketchStatus(app, part, sketchId) {
        const s = sketchStatus(part, sketchId);
        const html = sketchStatusHTML(s);
        try {
            const rootDoc = app && app.document ? app.document : (typeof document !== 'undefined' ? document : null);
            const el = rootDoc && rootDoc.getElementById ? rootDoc.getElementById('sketch-status') : null;
            if (el) { el.innerHTML = html; el.hidden = false; }
        } catch (e) { /* no DOM in headless tests */ }
        return s;
    }

    /* ---- drag with solver -------------------------------------------- */
    /* drag point/entity; validate with apply:false BEFORE committing; reject conflicts. */
    function dragPoint(app, part, sketchId, entityId, pointKey, newLocal2, label) {
        const sketch = part.sketch(sketchId); if (!sketch) throw Error('Sketch not found: ' + sketchId);
        /* build a candidate copy, solve(apply:false), reject if !converged, then commit one undo. */
        const serialized = part.serialize();
        const trial = new K.PartDocument(clone(serialized));
        const tsk = trial.sketch(sketchId); const ent = tsk.entities.find(e => e.id === entityId); if (!ent) throw Error('Entity not found: ' + entityId);
        moveLocal(ent, pointKey, newLocal2, K.PartSketchMode.explicitFrame(tsk.plane));
        let report; try { report = trial.solveSketch(sketchId, { apply: false }); } catch (e) { throw Error('Constraint solve failed; edit rejected. ' + e.message); }
        if (!report.converged) throw Error('Over-constraining or conflicting constraints; edit rejected. ' + (report.status || ''));
        /* commit on real part in ONE transaction */
        const doc = app.doc;
        const apply = () => { const e = part.sketch(sketchId).entities.find(x => x.id === entityId); if (e) { moveLocal(e, pointKey, newLocal2, K.PartSketchMode.explicitFrame(part.sketch(sketchId).plane)); } /* re-solve in place */ try { part.solveSketch(sketchId, {}); } catch (err) { throw err; } if (doc) doc.part = part.serialize(); if (app.invalidate) app.invalidate(); };
        if (doc && doc.transaction) doc.transaction(label || 'Drag', apply); else apply();
        return true;
    }
    function moveLocal(ent, pointKey, local2, frame) {
        const world = K.PartSketchMode ? K.PartSketchMode.explicitFrame(frame) : frame;
        const toWorld = p => [world.origin[0] + world.x[0] * p[0] + world.y[0] * p[1], world.origin[1] + world.x[1] * p[0] + world.y[1] * p[1], world.origin[2] + world.x[2] * p[0] + world.y[2] * p[1]];
        const type = String(ent.type).toUpperCase(); const w = toWorld(local2);
        if (type === 'POINT') { ent.position = w; return; }
        if (type === 'CIRCLE' || type === 'ARC') { if (pointKey === 'center') ent.center = w; else if (pointKey === 'radius') ent.radius = local2[0]; return; }
        /* line/polyline point index */
        const idx = Number.isInteger(pointKey) ? pointKey : (pointKey === 'end' ? ent.points.length - 1 : 0);
        ent.points[idx] = w;
    }

    /* ---- project geometry -------------------------------------------- */
    /* reference: {kind:'edge'|'face', body, edge/face id+fingerprint+index, ...}. construction reference; linked; `stale`. */
    function addProjected(part, sketchId, reference, opts = {}) {
        if (!part.sketch(sketchId)) throw Error('Sketch not found: ' + sketchId);
        const ref = clone(reference); ref.construction = opts.construction !== false; ref.stale = !!opts.stale; ref.reference = true;
        return part.projectGeometry(sketchId, ref);
    }
    /* Project Cut Edges: intersection of sketch plane with a body -> reference. kernel optional. */
    async function projectCutEdges(part, sketchId, body, opts = {}) {
        const sketch = part.sketch(sketchId); if (!sketch) throw Error('Sketch not found: ' + sketchId);
        if (!K.Kernel || !K.Kernel.request) throw Error('Native kernel unavailable; Project Cut Edges requires the local OpenCascade kernel.');
        const frame = K.PartSketchMode.explicitFrame(sketch.plane);
        const input = body && body.solid ? K.Kernel.input(body) : body;
        const result = await K.Kernel.request('section', [input], { origin: frame.origin, normal: frame.normal });
        /* recorded as a linked reference; geometry re-resolved on rebuild */
        return addProjected(part, sketchId, { kind: 'cut-edges', body: body && (body.id || body.name), origin: frame.origin, normal: frame.normal, edges: result.edges || [], construction: true }, opts);
    }
    /* mark projected reference stale (source can no longer be identified) */
    function markStale(part, sketchId, projectedId, stale = true) { const sk = part.sketch(sketchId); const p = sk && sk.projected.find(x => x.id === projectedId); if (p) p.stale = !!stale; return p || null; }

    /* ---- glyphs / constraint list ------------------------------------ */
    const GLYPHS = { coincident: '●', collinear: '═', concentric: '◎', fixed: 'FIX', 'fix-entity': 'FIX', parallel: '∥', perpendicular: '⊥', horizontal: 'H', vertical: 'V', tangent: 'T', smooth: 'S', symmetric: '⌯', equal: '=', distance: '↔', 'distance-x': '↔X', 'distance-y': '↕Y', radius: 'R', diameter: 'Ø', angle: '∠' };
    function glyph(type) { return GLYPHS[type] || type; }
    function constraintList(part, sketchId) { const sk = part.sketch(sketchId); return ((sk && sk.constraints) || []).map(c => ({ id: c.id, type: c.type, glyph: glyph(c.type), value: c.value, driving: c.driving !== false, suppressed: !!c.suppressed, refs: [c.a, c.b, c.c].filter(Boolean) })); }
    function deleteConstraint(part, sketchId, constraintId) { const sk = part.sketch(sketchId); if (!sk) throw Error('Sketch not found'); const n = sk.constraints.length; sk.constraints = sk.constraints.filter(c => c.id !== constraintId); return sk.constraints.length !== n; }

    /* ---- App wiring -------------------------------------------------- */
    const COMMANDS = [
        ['part-dimension', 'Dimension', 'D', 'dimension', 'General Dimension (type from selection; driving/driven; expression)'],
        ['part-constraint-add', 'Add constraint', 'PSCONSTRAIN', 'ortho', 'Add a geometric constraint to the part sketch'],
        ['part-sketch-status', 'Sketch status', 'SKETCHSTATUS', 'properties', 'Fully constrained / DOF'],
        ['part-project-geometry', 'Project Geometry', 'PROJGEOM', 'copy', 'Project edges/vertices/origin onto the sketch plane as reference'],
        ['part-project-cut-edges', 'Project Cut Edges', 'PROJCUT', 'section', 'Intersection of sketch plane with a body (kernel)'],
        ['part-constraint-hints', 'Constraint glyphs', 'PSHOWCONSTRAINTS', 'text', 'Toggle constraint glyphs / show all'],
        ['part-constraint-clear', 'Delete constraint', 'PSCLEAR', 'delete', 'Delete constraint from list/glyph']
    ];
    function installPartSketchConstrain(App) {
        const proto = App.prototype, U = K.UI;
        if (U) for (const [id, label, alias, icon, description] of COMMANDS) if (!U.commands.some(c => c.id === id)) U.commands.push({ id, label, alias, icon, description });
        proto.constraintGlyphs = true;
        const PART_SKETCH_CMDS = new Set(COMMANDS.map(c => c[0]));
        const run = proto.run;
        proto.run = async function (id, ...args) {
            /* only intercept part-sketch commands; never create doc.part for others */
            if (!PART_SKETCH_CMDS.has(id)) return run.call(this, id, ...args);
            const mode = this.sketchMode ? this.sketchMode() : null; const part = this.ensurePart ? this.ensurePart() : this.part; const sketchId = args[0] || (mode && mode.sketchId);
            if (id === 'part-dimension') {
                const sketch = part.sketch(sketchId); const selection = args[1] || [];
                let inferred = inferDimension(selection, sketch); if (!inferred) { if (this.toast) this.toast('Pick a line, two points, two lines, circle or arc.'); return; }
                const value = args[2]; const opts = args[3] || {};
                /* BUG-1 req 6 — dimension type follows placement (opts.placement = 2D local point). */
                if (opts.placement) {
                    const frame = K.PartSketchMode ? K.PartSketchMode.explicitFrame(sketch.plane) : null;
                    inferred = applyPlacementType(sketch, inferred, opts.placement, frame);
                }
                this.partSnapshot && this.partSnapshot();
                const doc = this.doc; const apply = () => { const id2 = addDimension(part, sketchId, inferred, value == null ? 0 : value, opts); try { part.solveSketch(sketchId, {}); } catch (e) { /* report conflict, caller checks status */ if (this.toast) this.toast('Dimension conflict: ' + e.message, true); throw e; } if (doc) doc.part = part.serialize(); if (this.invalidate) this.invalidate(); return id2; };
                if (doc && doc.transaction) return doc.transaction('Dimension', apply); return apply();
            }
            if (id === 'part-constraint-add') { const spec = args[1]; this.partSnapshot && this.partSnapshot(); const doc = this.doc; const apply = () => { const r = addConstraint(part, sketchId, spec); try { part.solveSketch(sketchId, {}); } catch (e) { if (this.toast) this.toast('Constraint rejected: ' + e.message, true); throw e; } if (doc) doc.part = part.serialize(); if (this.invalidate) this.invalidate(); return r; }; if (doc && doc.transaction) return doc.transaction('Add constraint', apply); return apply(); }
            if (id === 'part-sketch-status') { const s = renderSketchStatus(this, part, sketchId); if (this.toast) this.toast(s.message); return s; }
            if (id === 'part-project-geometry') { const ref = args[1]; const doc = this.doc; const apply = () => { const r = addProjected(part, sketchId, ref); if (doc) doc.part = part.serialize(); if (this.invalidate) this.invalidate(); return r; }; if (doc && doc.transaction) return doc.transaction('Project geometry', apply); return apply(); }
            if (id === 'part-project-cut-edges') { return projectCutEdges(part, sketchId, args[1], args[2]); }
            if (id === 'part-constraint-hints') { this.constraintGlyphs = !(this.constraintGlyphs === false); this.constraintHints = this.constraintGlyphs; if (this.invalidate) this.invalidate(); return; }
            if (id === 'part-constraint-clear') { const doc = this.doc; const apply = () => { const r = deleteConstraint(part, sketchId, args[1]); if (doc) doc.part = part.serialize(); if (this.invalidate) this.invalidate(); return r; }; if (doc && doc.transaction) return doc.transaction('Delete constraint', apply); return apply(); }
            return run.call(this, id, ...args);
        };
    }

    K.PartSketchConstrain = { GEOMETRIC, DIMENSIONAL, CONSTRAINT_TYPES, addConstraint, inferDimension, addDimension, dimensionTypeForPlacement, applyPlacementType, normalizeStatus, sketchStatus, sketchStatusHTML, renderSketchStatus, dragPoint, addProjected, projectCutEdges, markStale, glyph, constraintList, deleteConstraint, drivenOnSketch, GLYPHS, COMMANDS, installPartSketchConstrain };
    K.installPartSketchConstrain = installPartSketchConstrain;
    if (typeof module !== 'undefined' && module.exports) module.exports = K.PartSketchConstrain;
})(typeof globalThis !== 'undefined' ? globalThis : this);
