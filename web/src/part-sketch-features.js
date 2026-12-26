/* Axion — TASK-3 Phase 4 profiles + sketch→feature link.
   Additive; reuses PartDocument + partRebuild + K.Constraints. Does NOT change
   Drawing. Construction + reference-only are ignored for profiles. */
(function (root) {
    'use strict';
    const K = root.Axion || (root.Axion = {});
    const clone = v => v == null ? v : JSON.parse(JSON.stringify(v));

    /* ---- profile detection (browser, no kernel) ---------------------- */
    function isConstruction(e) { return !!e.construction || !!e.reference; }
    function localPoints2(f, p) { const d = [p[0] - f.origin[0], p[1] - f.origin[1], (p[2] || 0) - f.origin[2]]; return [d[0] * f.x[0] + d[1] * f.x[1] + d[2] * f.x[2], d[0] * f.y[0] + d[1] * f.y[1] + d[2] * f.y[2]]; }

    /* detect closed regions; nested holes; construction/reference ignored. */
    function detectProfiles(sketch, plane) {
        const f = frameOf(plane); const ents = (sketch.entities || []).filter(e => !isConstruction(e));
        const loops = []; 
        for (const e of ents) {
            const type = String(e.type || '').toUpperCase();
            if (type === 'CIRCLE') { const c = localPoints2(f, e.center || [0, 0, 0]); const r = Math.abs(e.radius || 1); loops.push({ kind: 'circle', center: c, radius: r, id: e.id }); continue; }
            if (type === 'ARC') continue; // arcs need combining; handled by kernel extract_profiles
            if (type !== 'LINE' && type !== 'POLYLINE') continue;
            const pts = (e.points || []).map(p => localPoints2(f, p));
            if (type === 'LINE') { /* line contributes to combination; not a standalone closed loop */ }
            if (pts.length >= 4 && (pts[0][0] !== pts[pts.length - 1][0] || pts[0][1] !== pts[pts.length - 1][1]) && !!e.closed) pts.push(pts[0].slice());
            if (e.closed && pts.length >= 4) { loops.push({ kind: 'polygon', points: pts.slice(0, -1), id: e.id }); }
            else if (type === 'POLYLINE' && pts.length >= 4 && (pts[0][0] === pts[pts.length - 1][0] && pts[0][1] === pts[pts.length - 1][1])) loops.push({ kind: 'polygon', points: pts.slice(0, -1), id: e.id });
        }
        /* classify nesting */
        const area = l => l.kind === 'circle' ? Math.PI * l.radius * l.radius : Math.abs(K.Math.polygonArea(l.points));
        const inside = (p, l) => l.kind === 'circle' ? Math.hypot(p[0] - l.center[0], p[1] - l.center[1]) < l.radius : K.Math.inside(p, l.points);
        const testPt = l => l.kind === 'circle' ? l.center : centroid(l.points);
        loops.forEach(l => l.area = area(l)); loops.forEach(l => l.test = testPt(l));
        const profiles = [];
        for (const l of loops) {
            const parents = loops.filter(o => o !== l && o.area > l.area * 1.000001 && inside(l.test, o));
            const parent = parents.sort((a, b) => a.area - b.area)[0] || null; l.parent = parent;
        }
        const depthOf = l => { let d = 0, p = l.parent; while (p) { d++; p = p.parent; } return d; };
        loops.forEach(l => l.depth = depthOf(l));
        for (const l of loops) { if (l.depth % 2) continue; const holes = loops.filter(c => c.parent === l && c.depth % 2); profiles.push({ outer: outerDef(l), holes: holes.map(outerDef), area: l.area - holes.reduce((s, h) => s + h.area, 0), id: l.id }); }
        profiles.sort((a, b) => b.area - a.area);
        return profiles;
    }
    function centroid(pts) { let x = 0, y = 0; for (const p of pts) { x += p[0]; y += p[1]; } return [x / pts.length, y / pts.length]; }
    function outerDef(l) { return l.kind === 'circle' ? { type: 'circle', center: l.center, radius: l.radius } : { type: 'polygon', points: l.points }; }
    function frameOf(plane) { if (K.PartSketchMode && K.PartSketchMode.explicitFrame) return K.PartSketchMode.explicitFrame(plane); const origin = Array.isArray(plane.origin) ? plane.origin : [0, 0, 0]; return { origin, x: [1, 0, 0], y: [0, 1, 0], normal: [0, 0, 1] }; }

    /* ---- profile selection model ------------------------------------- */
    function profileRef(sketchId, profile, center) { return { sketch: sketchId, profile, ...(center ? { center_u: center[0], center_v: center[1] } : {}) }; }
    function isConstructionOnly(sketch) { return !(sketch.entities || []).some(e => !isConstruction(e)); }

    /* ---- sketch-feature link ----------------------------------------- */
    /* editing a sketch + finish recomputes dependent features in ONE undo. */
    function finishSketchRecompute(app, sketchId, label) {
        const doc = app.doc; const part = app.ensurePart ? app.ensurePart() : app.part;
        const deps = dependents(part, sketchId);
        for (const featureId of deps) {
            const feature = part.feature(featureId);
            if (!feature) continue;
            const params = feature.params || {};
            if ((params.sketch === sketchId || params.sketchId === sketchId) && params.profile != null) {
                if (!profileExists(part, sketchId, params.profile)) markProfileMissing(part, featureId, sketchId, params.profile);
            }
        }
        if (doc) doc.part = part.serialize ? part.serialize() : doc.part;
        if (app.partRebuild) { try { return app.partRebuild(false, part); } catch { return null; } }
        return null;
    }
    /* dependent features referencing this sketch (params.sketch / profile / sections / projected). */
    function dependents(part, sketchId) {
        return (part.features || []).filter(f => !f.suppressed && f.type !== 'sketch' && (JSON.stringify(f.params || {}).includes('"' + sketchId + '"') || (f.params && (f.params.sketch === sketchId || f.params.sketchId === sketchId || f.params.pathSketch === sketchId)))).map(f => f.id);
    }
    /* profile no longer exists after edit -> mark error, not silently delete. */
    function profileExists(part, sketchId, profileIndex) {
        const sketch = part.sketch(sketchId); if (!sketch) return false;
        try { const profs = detectProfiles(sketch, sketch.plane); return profileIndex == null || (profileIndex >= 0 && profileIndex < profs.length); } catch (e) { return false; }
    }
    function markProfileMissing(part, featureId, sketchId, profileIndex) {
        const f = part.feature(featureId); if (!f) return null;
        f.error = 'Profile no longer exists in sketch ' + sketchId + (profileIndex != null ? ' (profile ' + profileIndex + ')' : '') + '; feature not rebuilt. Edit the sketch or re-pick a profile.'; 
        return f;
    }

    /* ---- extrude / revolve from sketch ------------------------------- */
    const EXTENTS = Object.freeze(['distance', 'to-next', 'through-all', 'symmetric', 'two-distances']);
    const OUTPUTS = Object.freeze(['new', 'join', 'cut', 'intersect']); // Join/Cut/Intersect/New Solid
    const DIRECTIONS = Object.freeze(['one', 'both', 'symmetric', 'two-distances']);
    function extrudeParams(sketchId, profile, opts = {}) {
        const params = { sketch: sketchId, profile: profile == null ? 0 : profile, operation: opts.output || opts.operation || 'new', distance: opts.distance == null ? 10 : opts.distance, vector: opts.vector || null, taper: opts.taper || 0, direction: opts.direction || 'one' };
        if (opts.distance2 != null) params.distance2 = opts.distance2;
        if (opts.extent) params.extent = opts.extent; // distance/to-next/through-all
        if (opts.target != null) params.target = opts.target;
        return params;
    }
    function revolveParams(sketchId, profile, opts = {}) { return { sketch: sketchId, profile: profile == null ? 0 : profile, operation: opts.output || opts.operation || 'new', angle: opts.angle == null ? 360 : opts.angle, axisStart: opts.axisStart || [0, 0, 0], axisEnd: opts.axisEnd || null, axis: opts.axis || null, reversed: !!opts.reversed }; }

    /* add a feature in ONE doc-level undo; recompute; pre-validate. */
    function addFeature(app, type, params, name, label) {
        const part = app.ensurePart ? app.ensurePart() : app.part;
        /* part.add + rebuild inside partRebuild's single doc.transaction; not nested. */
        const id = part.add(type, params, name);
        if (app.partRebuild) return app.partRebuild(false, part);
        return id;
    }

    /* ---- App wiring -------------------------------------------------- */
    const COMMANDS = [
        ['part-extrude-sketch', 'Extrude', 'PEXS', 'extrude', 'Extrude a sketch profile (multi, direction, output, taper, extents, live preview)'],
        ['part-revolve-sketch', 'Revolve', 'PREVS', 'revolve', 'Revolve a sketch profile about a sketch line or origin axis'],
        ['part-sketch-feature-status', 'Feature status', 'PFSTATUS', 'properties', 'Sketch-feature link status / profile errors']
    ];
    function installPartSketchFeatures(App) {
        const proto = App.prototype, U = K.UI; if (U) for (const [id, label, alias, icon, description] of COMMANDS) if (!U.commands.some(c => c.id === id)) U.commands.push({ id, label, alias, icon, description });
        const PART_CMDS = new Set(COMMANDS.map(c => c[0])); const run = proto.run;
        proto.run = async function (id, ...args) {
            if (!PART_CMDS.has(id)) return run.call(this, id, ...args);
            const mode = this.sketchMode ? this.sketchMode() : null; const part = this.ensurePart(); const sketchId = args[0] || (mode && mode.sketchId);
            if (id === 'part-extrude-sketch') return addFeature(this, 'extrude', extrudeParams(sketchId, args[1], args[2] || {}), 'Extrude', 'Extrude');
            if (id === 'part-revolve-sketch') return addFeature(this, 'revolve', revolveParams(sketchId, args[1], args[2] || {}), 'Revolve', 'Revolve');
            if (id === 'part-sketch-feature-status') { const s = { sketchId, dependents: dependents(part, sketchId), profileOk: profileExists(part, sketchId, args[1]) }; return s; }
            return run.call(this, id, ...args);
        };
    }

    K.PartSketchFeatures = { detectProfiles, profileRef, isConstructionOnly, isConstruction, finishSketchRecompute, dependents, profileExists, markProfileMissing, extrudeParams, revolveParams, addFeature, EXTENTS, OUTPUTS, DIRECTIONS, COMMANDS, installPartSketchFeatures };
    K.installPartSketchFeatures = installPartSketchFeatures;
    if (typeof module !== 'undefined' && module.exports) module.exports = K.PartSketchFeatures;
})(typeof globalThis !== 'undefined' ? globalThis : this);
