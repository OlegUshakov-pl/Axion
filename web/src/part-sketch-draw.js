/* Axion — TASK-3 Phase 2 in-sketch drawing + snaps/inference.
   Additive; reuses K.Geo / K.Math / K.Constraints; does NOT change Drawing
   workspace behavior. Snaps computed in sketch-local 2D, returned in world 3D. */
(function (root) {
    'use strict';
    const K = root.Axion || (root.Axion = {});
    const V = K.Math.V;
    const clone = v => v == null ? v : JSON.parse(JSON.stringify(v));

    /* Snap kinds (Inventor-style). */
    const SNAP_TYPES = Object.freeze(['endpoint', 'midpoint', 'center', 'intersection', 'nearest', 'perpendicular', 'tangent', 'quadrant', 'origin', 'grid', 'alignment']);
    const DEFAULT_SETTINGS = Object.freeze({
        enabled: true, snapPixels: 11, origin: true, endpoint: true, midpoint: true, center: true, intersection: true,
        nearest: true, perpendicular: true, tangent: true, quadrant: true, grid: false, alignment: true,
        angleSnap: 0, lengthSnap: 0, /* degrees / world-units; 0 = off */
        autoConstraints: true, temporaryDisableKey: 'Shift'
    });

    /* ---- plane local <-> world --------------------------------------- */
    function frameOf(plane) {
        if (K.PartSketchMode && K.PartSketchMode.explicitFrame) return K.PartSketchMode.explicitFrame(plane);
        const origin = Array.isArray(plane.origin) ? plane.origin.slice(0, 3) : [0, 0, 0];
        const x = V.norm(Array.isArray(plane.x) ? plane.x : [1, 0, 0]);
        let y = Array.isArray(plane.y) ? plane.y : [0, 1, 0];
        y = V.norm(V.sub(y, V.mul(x, V.dot(x, y))));
        return { origin, x, y, normal: V.norm(V.cross(x, y)) };
    }
    function toLocal2(f, world) { const d = V.sub(world, f.origin); return [V.dot(d, f.x), V.dot(d, f.y)]; }
    function toWorld2(f, p) { return [f.origin[0] + f.x[0] * p[0] + f.y[0] * p[1], f.origin[1] + f.x[1] * p[0] + f.y[1] * p[1], f.origin[2] + f.x[2] * p[0] + f.y[2] * p[1]]; }

    function rayPlane(camera, screen, f) {
        if (!camera || !camera.ray) return null;
        const ray = camera.ray(screen[0], screen[1]); const den = V.dot(ray.direction, f.normal);
        if (Math.abs(den) < 1e-9) return null;
        const t = V.dot(V.sub(f.origin, ray.origin), f.normal) / den;
        return V.add(ray.origin, V.mul(ray.direction, t));
    }

    /* ---- local 2D entity extraction ---------------------------------- */
    function localEntities(sketch, f) {
        const out = [];
        for (const e of (sketch.entities || [])) {
            if (e.construction || e.reference) { /* construction/reference still snappable but flagged */ }
            const type = String(e.type || '').toUpperCase();
            if (type === 'POINT') out.push({ id: e.id, type: 'POINT', p: toLocal2(f, e.position || [0, 0, 0]), construction: !!e.construction });
            else if (type === 'CIRCLE') out.push({ id: e.id, type: 'CIRCLE', c: toLocal2(f, e.center || [0, 0, 0]), r: Math.abs(e.radius || 1), construction: !!e.construction });
            else if (type === 'ARC') {
                const c = toLocal2(f, e.center || [0, 0, 0]); const r = Math.abs(e.radius || 1);
                const ax = V.norm(V.sub(e.axisX || [f.x[0], f.x[1], f.x[2]], V.mul(f.normal, V.dot(e.axisX || f.x, f.normal))));
                /* angles in sketch-local frame */
                const ux = V.dot(ax, f.x), uy = V.dot(ax, f.y);
                out.push({ id: e.id, type: 'ARC', c, r, a0: e.startAngle || 0, a1: e.endAngle == null ? Math.PI : e.endAngle, ux, uy, construction: !!e.construction });
            } else if (type === 'LINE' || type === 'POLYLINE') {
                const pts = (e.points || []).map(p => toLocal2(f, p)); const closed = !!e.closed;
                const segs = [];
                for (let i = 0; i + 1 < pts.length; i++) segs.push([pts[i], pts[i + 1]]);
                if (closed && pts.length > 2) segs.push([pts[pts.length - 1], pts[0]]);
                out.push({ id: e.id, type: type, pts, segs, closed, construction: !!e.construction });
            }
        }
        return out;
    }

    /* ---- 2D snap primitives ------------------------------------------ */
    const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
    const dot2 = (a, b) => a[0] * b[0] + a[1] * b[1];
    const len2 = a => Math.hypot(a[0], a[1]);
    function pointSeg(p, a, b) { const d = sub(b, a), l2 = dot2(d, d); let t = l2 ? dot2(sub(p, a), d) / l2 : 0; t = Math.max(0, Math.min(1, t)); const q = [a[0] + d[0] * t, a[1] + d[1] * t]; return { point: q, t, dist: len2(sub(p, q)) }; }
    function segIntersect(a, b, c, d) { const r = sub(b, a), s = sub(d, c), den = r[0] * s[1] - r[1] * s[0]; if (Math.abs(den) < 1e-12) return null; const u = sub(c, a); const t = (u[0] * s[1] - u[1] * s[0]) / den, v = (u[0] * r[1] - u[1] * r[0]) / den; if (t < -1e-9 || t > 1 + 1e-9 || v < -1e-9 || v > 1 + 1e-9) return null; return [a[0] + r[0] * t, a[1] + r[1] * t]; }
    function lineCircle(a, b, c, r) { const d = sub(b, a), f = sub(a, c), A = dot2(d, d); if (A < 1e-18) return []; const B = 2 * dot2(f, d), C = dot2(f, f) - r * r; let disc = B * B - 4 * A * C; if (disc < 0) return []; disc = Math.sqrt(disc); const out = []; for (const t of [(-B - disc) / (2 * A), (-B + disc) / (2 * A)]) if (t >= -1e-9 && t <= 1 + 1e-9) out.push([a[0] + d[0] * t, a[1] + d[1] * t]); return out; }
    function circleCircle(c0, r0, c1, r1) { const d = len2(sub(c1, c0)); if (d < 1e-12 || d > r0 + r1 + 1e-9 || d < Math.abs(r0 - r1) - 1e-9) return []; const a = (d * d + r0 * r0 - r1 * r1) / (2 * d), h2 = r0 * r0 - a * a; if (h2 < -1e-9) return []; const h = Math.sqrt(Math.max(0, h2)); const ux = (c1[0] - c0[0]) / d, uy = (c1[1] - c0[1]) / d; const px = c0[0] + a * ux, py = c0[1] + a * uy; return h < 1e-9 ? [[px, py]] : [[px - h * uy, py + h * ux], [px + h * uy, py - h * ux]]; }

    /* collect candidate snaps in LOCAL 2D */
    function collectSnaps(raw, ents, f, settings, base) {
        const cand = [];
        const push = (type, p, source, extra) => { if (p && isFinite(p[0]) && isFinite(p[1])) cand.push({ type, point: p, source, ...(extra || {}) }); };
        if (settings.origin) push('origin', [0, 0], null);
        /* per-entity */
        for (const e of ents) {
            if (e.type === 'POINT') { if (settings.endpoint) push('endpoint', e.p, e.id, { sourcePoint: 'position' }); continue; }
            if (e.type === 'CIRCLE' || e.type === 'ARC') {
                if (settings.center) push('center', e.c, e.id);
                if (settings.quadrant) { const a0 = e.type === 'ARC' ? e.a0 : 0; const pts = e.type === 'ARC' ? quadrantOnArc(e) : [[e.c[0] + e.r, e.c[1]], [e.c[0], e.c[1] + e.r], [e.c[0] - e.r, e.c[1]], [e.c[0], e.c[1] - e.r]]; for (const q of pts) push('quadrant', q, e.id); }
                if (e.type === 'ARC' && settings.endpoint) { push('endpoint', arcPt(e, e.a0), e.id, { sourcePoint: 'start' }); push('endpoint', arcPt(e, e.a1), e.id, { sourcePoint: 'end' }); }
                /* tangent from raw (or base) to circle */
                if (settings.tangent) { const from = base || raw; for (const tp of tangentPoints(from, e.c, e.r)) push('tangent', tp, e.id); }
                /* nearest on circle */
                if (settings.nearest) { const d = sub(raw, e.c); const l = len2(d) || 1; push('nearest', [e.c[0] + d[0] / l * e.r, e.c[1] + d[1] / l * e.r], e.id); }
                continue;
            }
            /* line-ish */
            const segs = e.segs || [];
            for (const [a, b] of segs) {
                if (settings.endpoint) { push('endpoint', a, e.id, { sourcePoint: 'start' }); push('endpoint', b, e.id, { sourcePoint: 'end' }); }
                if (settings.midpoint) push('midpoint', [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], e.id);
                if (settings.nearest) push('nearest', pointSeg(raw, a, b).point, e.id);
                /* perpendicular from base/raw to segment */
                if (settings.perpendicular) { const from = base || raw; const perp = pointSeg(from, a, b); push('perpendicular', perp.point, e.id); }
            }
        }
        /* intersections among curves (lines + circles/arcs) */
        if (settings.intersection) {
            const segsAll = []; for (const e of ents) for (const s of (e.segs || [])) segsAll.push({ s, id: e.id });
            const circs = ents.filter(e => e.type === 'CIRCLE' || e.type === 'ARC').map(e => ({ c: e.c, r: e.r, id: e.id }));
            for (let i = 0; i < segsAll.length; i++) for (let j = i + 1; j < segsAll.length; j++) { const x = segIntersect(segsAll[i].s[0], segsAll[i].s[1], segsAll[j].s[0], segsAll[j].s[1]); if (x) push('intersection', x, segsAll[i].id + '+' + segsAll[j].id); }
            for (const s of segsAll) for (const ci of circs) for (const x of lineCircle(s.s[0], s.s[1], ci.c, ci.r)) push('intersection', x, s.id + '+' + ci.id);
            for (let i = 0; i < circs.length; i++) for (let j = i + 1; j < circs.length; j++) for (const x of circleCircle(circs[i].c, circs[i].r, circs[j].c, circs[j].r)) push('intersection', x, circs[i].id + '+' + circs[j].id);
        }
        return cand;
    }
    function arcPt(e, a) { return [e.c[0] + e.r * (e.ux * Math.cos(a) - e.uy * Math.sin(a)), e.c[1] + e.r * (e.uy * Math.cos(a) + e.ux * Math.sin(a))]; }
    function quadrantOnArc(e) { /* quadrants lying on arc sweep; simplified: cardinal points */ const pts = [[e.c[0] + e.r, e.c[1]], [e.c[0], e.c[1] + e.r], [e.c[0] - e.r, e.c[1]], [e.c[0], e.c[1] - e.r]]; return pts; }
    function tangentPoints(from, c, r) { const d = sub(from, c), dl = len2(d); if (dl <= r + 1e-9) return []; const base = Math.atan2(d[1], d[0]); const off = Math.acos(r / dl); return [[c[0] + r * Math.cos(base + off), c[1] + r * Math.sin(base + off)], [c[0] + r * Math.cos(base - off), c[1] + r * Math.sin(base - off)]]; }

    /* ---- main snap entry --------------------------------------------- */
    function snapOnPlane(camera, screen, plane, sketch, opts = {}) {
        const settings = Object.assign({}, DEFAULT_SETTINGS, opts.settings || {});
        const f = frameOf(plane);
        const hitWorld = rayPlane(camera, screen, f);
        const raw = hitWorld ? toLocal2(f, hitWorld) : [0, 0];
        const base = opts.base ? toLocal2(f, toWorldIfWorld(f, opts.base)) : null;
        const ents = localEntities(sketch || { entities: [] }, f);
        let chosenLocal = raw.slice(); let snapType = null; let source = null; const alignment = [];
        if (settings.enabled && !opts.temporaryDisable) {
            const cand = collectSnaps(raw, ents, f, settings, base);
            /* grid */
            if (settings.grid && opts.gridSpacing) { const s = opts.gridSpacing; const g = [Math.round(raw[0] / s) * s, Math.round(raw[1] / s) * s]; cand.push({ type: 'grid', point: g, source: null }); }
            /* alignment inference (horizontal/vertical) + snap to line up */
            if (settings.alignment) {
                const tol = (opts.alignTol == null ? 0.01 : opts.alignTol);
                const pts = existingPoints(ents);
                for (const p of pts) {
                    if (Math.abs(raw[0] - p[0]) < tol) { alignment.push({ kind: 'vertical', through: p }); cand.push({ type: 'alignment', point: [p[0], raw[1]], source: null, align: 'vertical' }); }
                    if (Math.abs(raw[1] - p[1]) < tol) { alignment.push({ kind: 'horizontal', through: p }); cand.push({ type: 'alignment', point: [raw[0], p[1]], source: null, align: 'horizontal' }); }
                }
            }
            /* angle/length snap relative to base */
            if (base && settings.angleSnap) { const step = settings.angleSnap * Math.PI / 180; const ang = Math.atan2(raw[1] - base[1], raw[0] - base[0]); const r = len2(sub(raw, base)); const a = Math.round(ang / step) * step; const snapped = [base[0] + Math.cos(a) * r, base[1] + Math.sin(a) * r]; cand.push({ type: 'angle', point: snapped, source: null }); }
            if (base && settings.lengthSnap) { const s = settings.lengthSnap; const ang = Math.atan2(raw[1] - base[1], raw[0] - base[0]); const r = Math.round(len2(sub(raw, base)) / s) * s; cand.push({ type: 'length', point: [base[0] + Math.cos(ang) * r, base[1] + Math.sin(ang) * r], source: null }); }
            /* pick nearest in SCREEN space; snaps with lower priority break ties */
            let best = null;
            const priority = { origin: 0, endpoint: 1, intersection: 1, center: 2, midpoint: 2, perpendicular: 3, tangent: 3, quadrant: 3, alignment: 4, grid: 5, nearest: 6, angle: 6, length: 6 };
            for (const c of cand) {
                const world = toWorld2(f, c.point); const sp = camera.project(world); const dpx = Math.hypot(sp[0] - screen[0], sp[1] - screen[1]);
                if (dpx < settings.snapPixels) { const pr = priority[c.type] == null ? 9 : priority[c.type]; if (!best || dpx < best.dpx - 1e-6 || (Math.abs(dpx - best.dpx) < 1e-6 && pr < best.pr)) best = { ...c, dpx, pr }; }
            }
            if (best) { chosenLocal = best.point; snapType = best.type; source = best.source || null; if (best.align) alignment.push({ kind: best.align, through: best.point }); }
        }
        return { local: chosenLocal, world: toWorld2(f, chosenLocal), raw, snapType, source, alignment, frame: f };
    }
    function toWorldIfWorld(f, p) { if (!f) return p.length >= 3 ? p.slice(0, 3) : [p[0], p[1], 0]; return p.length >= 3 ? p : toWorld2(f, p); }
    function existingPoints(ents) { const pts = [[0, 0]]; for (const e of ents) { if (e.type === 'POINT') pts.push(e.p); if (e.c) pts.push(e.c); for (const s of (e.segs || [])) { pts.push(s[0], s[1]); } } return pts; }

    /* ---- auto-constraints (Inventor persistent relationships) -------- */
    function inferConstraints(snap, entity, createdPoint, idGen) {
        const out = []; if (!snap) return out;
        const id = idGen || (p => 'c' + Math.random().toString(36).slice(2, 9));
        const entId = entity && entity.id; const pt = createdPoint || 'start';
        const isConic = entity && ['CIRCLE', 'ARC'].includes(String(entity.type).toUpperCase());
        /* snapped to sketch origin -> Fixed at [0,0] (no origin entity exists) */
        if (snap.snapType === 'origin') out.push({ id: id('fixed'), type: 'fixed', a: { entity: entId, point: pt }, target: [0, 0] });
        /* snapped onto an existing point -> Coincident (valid anchors only) */
        const target = snap.source;
        if ((snap.snapType === 'endpoint' || snap.snapType === 'midpoint' || snap.snapType === 'intersection') && target && target !== entId) {
            const srcPoint = snap.sourcePoint || (snap.snapType === 'midpoint' ? 'mid' : 'start');
            out.push({ id: id('coincident'), type: 'coincident', a: { entity: entId, point: pt }, b: { entity: target, point: srcPoint } });
        }
        /* snapped to a circle/arc center -> Concentric (both conic) */
        if (snap.snapType === 'center' && target && target !== entId && isConic) out.push({ id: id('concentric'), type: 'concentric', a: { entity: entId }, b: { entity: target } });
        /* horizontal / vertical inference for a line */
        if (entity && String(entity.type).toUpperCase() === 'LINE' && entity.points && entity.points.length === 2) {
            const a = toLocalForInference(entity.points[0]), b = toLocalForInference(entity.points[1]);
            const dx = Math.abs(b[0] - a[0]), dy = Math.abs(b[1] - a[1]); const tol = 1e-6 * Math.max(1, dx + dy);
            if (dy < tol && dx > tol) out.push({ id: id('horizontal'), type: 'horizontal', a: { entity: entId, segment: 0 } });
            else if (dx < tol && dy > tol) out.push({ id: id('vertical'), type: 'vertical', a: { entity: entId, segment: 0 } });
        }
        return out;
    }
    function toLocalForInference(p) { return [p[0], p[1]]; }

    /* ---- construction ------------------------------------------------- */
    function setConstruction(entity, on = true) { const e = clone(entity); e.construction = !!on; return e; }

    /* ---- dynamic input ----------------------------------------------- */
    function applyDynamic(spec, values) {
        /* values: {length,angle,width,height,radius,diameter,x,y,factor}. returns {kind,...} or null. */
        const num = v => { const n = Number(v); return Number.isFinite(n) ? n : null; };
        if (values == null) return null;
        const base = spec.base || [0, 0];
        if (num(values.x) != null && num(values.y) != null) return { kind: 'point', point: [num(values.x), num(values.y)] };
        if (num(values.radius) != null || num(values.diameter) != null) { const r = num(values.radius) != null ? num(values.radius) : num(values.diameter) / 2; if (r <= 0) throw Error('Radius must be positive.'); return { kind: 'radius', radius: r }; }
        if (num(values.width) != null && num(values.height) != null) { const w = num(values.width), h = num(values.height); return { kind: 'size', width: w, height: h }; }
        if (num(values.length) != null || num(values.angle) != null) {
            const L = num(values.length) != null ? num(values.length) : (spec.length != null ? spec.length : 0);
            const ang = num(values.angle) != null ? num(values.angle) * Math.PI / 180 : (spec.angle || 0);
            if (num(values.length) != null && L < 0) throw Error('Length must be nonnegative.');
            return { kind: 'point', point: [base[0] + L * Math.cos(ang), base[1] + L * Math.sin(ang)], length: L, angle: ang };
        }
        if (num(values.factor) != null) return { kind: 'factor', factor: num(values.factor) };
        return null;
    }

    /* ---- drawing commands producing part-sketch entities ------------- */
    let seq = 0; const nextId = p => (p || 'e') + (++seq);
    function line(a, b, o = {}) { return { id: o.id || nextId('e'), type: 'LINE', points: [toWorldIfWorld(o.frame, a), toWorldIfWorld(o.frame, b)], construction: !!o.construction }; }
    function circle(c, r, o = {}) { return { id: o.id || nextId('e'), type: 'CIRCLE', center: toWorldIfWorld(o.frame, c), radius: Math.abs(r), construction: !!o.construction }; }
    function rectangle(a, b, o = {}) { /* two-point */ const f = o.frame; const p = [toWorldIfWorld(f, [a[0], a[1]]), toWorldIfWorld(f, [b[0], a[1]]), toWorldIfWorld(f, [b[0], b[1]]), toWorldIfWorld(f, [a[0], b[1]])]; return { id: o.id || nextId('e'), type: 'POLYLINE', closed: true, points: p, construction: !!o.construction }; }
    function arcCenter(a, c, start, end, o = {}) { const f = o.frame; return { id: o.id || nextId('e'), type: 'ARC', center: toWorldIfWorld(f, c), radius: len2(sub(a, c)), startAngle: start, endAngle: end, axisX: [1, 0, 0], axisY: [0, 1, 0], construction: !!o.construction }; }

    /* ---- one undo per drawing command -------------------------------- */
    function syncPart(app) { if (!app.doc || !K.PartDocument) return; app.part = new K.PartDocument(app.doc.part || { name: app.doc.name }); app.partDoc = app.doc; }
    function applyCommand(app, label, fn) {
        const doc = app.doc; let result;
        if (doc && doc.transaction) { doc.transaction(label, () => { result = fn(); }); syncPart(app); if (app.invalidate) app.invalidate(); return result; }
        result = fn(); if (app.invalidate) app.invalidate(); return result;
    }

    /* add entities (+ optional inferred constraints) to a part sketch in ONE transaction.
       Operates on a clone; does not pre-mutate app.part before doc.transaction. */
    function addDrawn(app, sketchId, entities, constraints, label) {
        const base = app.ensurePart ? app.ensurePart() : app.part;
        const serialized = base && base.serialize ? base.serialize() : (app.doc && app.doc.part) || { name: 'Part' };
        return applyCommand(app, label || 'Draw', () => {
            const part = new K.PartDocument(clone(serialized));
            for (const e of entities) part.addSketchEntity(sketchId, e);
            for (const c of (constraints || [])) part.addSketchConstraint(sketchId, c);
            if (app.doc) { app.doc.part = part.serialize(); }
            return entities;
        });
    }

    /* ---- modify (thin reuse of K.Geo; one undo per command) ---------- */
    const Geo = K.Geo;
    function modify(app, sketchId, label, fn) {
        const part = app.ensurePart ? app.ensurePart() : app.part;
        return applyCommand(app, label, () => { const sketch = part.sketch(sketchId); const res = fn(sketch, part); if (app.doc) app.doc.part = part.serialize(); if (app.invalidate) app.invalidate(); return res; });
    }
    const reuse = {
        offset(entity, distance) { return Geo.offset(entity, distance); },
        mirror(entity, matrix) { return Geo.transform(entity, matrix); }, /* caller supplies a reflection matrix; not a full Mirror tool */
        transform(entity, m) { return Geo.transform(entity, m); }
    };

    /* ---- selection ---------------------------------------------------- */
    function rectSelect(sketch, rect, mode = 'window', plane) { /* window=fully inside; crossing=intersects; rect in local 2D */
        const f = plane ? frameOf(plane) : null; const [x0, y0, x1, y1] = rect; const minx = Math.min(x0, x1), maxx = Math.max(x0, x1), miny = Math.min(y0, y1), maxy = Math.max(y0, y1);
        const inside = p => p[0] >= minx && p[0] <= maxx && p[1] >= miny && p[1] <= maxy;
        const out = [];
        for (const e of (sketch.entities || [])) {
            const pts = entityPoints2D(e, f);
            if (!pts.length) continue;
            const insideAll = pts.every(inside);
            if (mode === 'window' && insideAll) out.push(e.id);
            else if (mode === 'crossing' && (insideAll || pts.some(inside))) out.push(e.id);
        }
        return out;
    }
    function entityPoints2D(e, f) { const loc = p => f ? toLocal2(f, p) : [p[0], p[1]]; const type = String(e.type || '').toUpperCase(); if (type === 'POINT') return [loc(e.position || [0, 0, 0])]; if (type === 'CIRCLE') return [loc(e.center || [0, 0, 0])]; if (type === 'ARC') return [loc(e.center || [0, 0, 0])]; return (e.points || []).map(loc); }

    /* ---- App wiring (additive; does not change Drawing tools) -------- */
    function installPartSketchDraw(App) {
        const proto = App.prototype, U = K.UI;
        const snapPoint = proto.snapPoint;
        proto.snapPoint = function (p, z, excludeId) {
            const mode = this.sketchMode ? this.sketchMode() : null;
            if (mode && mode.active && mode.plane) {
                const part = mode.part ? mode.part() : (this.ensurePart ? this.ensurePart() : this.part);
                const sk = part && part.sketch ? part.sketch(mode.sketchId) : null;
                try {
                    const r = snapOnPlane(this.camera, [p[0], p[1]], mode.plane, sk || { entities: [] }, { settings: this.sketchSnapSettings || {}, base: this.tool && this.tool.points && this.tool.points.at(-1), temporaryDisable: !!this.shift });
                    this.snapTarget = r.snapType ? { point: r.world, type: r.snapType, source: r.source } : this.snapTarget;
                    return r.world;
                } catch (e) { /* fall back to existing */ }
            }
            return snapPoint.call(this, p, z, excludeId);
        };
        const run = proto.run;
        proto.run = async function (id, ...args) {
            if (id === 'part-sketch-construction') {
                const mode = this.sketchMode ? this.sketchMode() : null; const part = this.ensurePart ? this.ensurePart() : this.part; const sk = mode && part.sketch ? part.sketch(mode.sketchId) : null;
                if (sk) { const ids = args[0] || [...(this.doc.selection || [])]; applyCommand(this, 'Toggle construction', () => { for (const e of sk.entities) if (ids.includes(e.id)) e.construction = !e.construction; if (this.doc) { this.doc.part = part.serialize(); } if (this.invalidate) this.invalidate(); }); }
                return;
            }
            return run.call(this, id, ...args);
        };
        if (U && !U.commands.some(c => c.id === 'part-sketch-construction')) U.commands.push({ id: 'part-sketch-construction', label: 'Construction', alias: 'CONSTRUCTION', icon: 'centerline', description: 'Toggle construction geometry (ignored for profiles)' });

        /* in-viewport drawing (additive): part-sketch-line/circle/rectangle inside PART SKETCH. */
        const acceptPoint = proto.acceptPoint;
        proto.acceptPoint = function (p, screen) {
            const mode = this.sketchMode ? this.sketchMode() : null;
            const t = this._partSketchTool;
            if (mode && mode.active && mode.plane && t) {
                const f = mode.plane; const local = toLocal2(f, p);
                const snap = this.snapTarget ? { snapType: this.snapTarget.type, source: this.snapTarget.source, sourcePoint: this.snapTarget.sourcePoint, point: this.snapTarget.point } : null;
                const auto = (this.sketchSnapSettings ? this.sketchSnapSettings.autoConstraints : true);
                if (t.tool === 'line') {
                    if (!t.start) { t.start = local; return; }
                    const ent = line(t.start, local, { frame: f }); const cons = auto ? inferConstraints(snap, ent, 'end', () => nextId('c')) : [];
                    addDrawn(this, mode.sketchId, [ent], cons, 'Line'); if (t.chain) t.start = local; else this._partSketchTool = null; return;
                }
                if (t.tool === 'circle') {
                    if (!t.center) { t.center = local; return; }
                    const r = len2(sub(local, t.center)); const ent = circle(t.center, r, { frame: f }); const cons = auto ? inferConstraints(snap, ent, 'center', () => nextId('c')) : [];
                    addDrawn(this, mode.sketchId, [ent], cons, 'Circle'); this._partSketchTool = null; return;
                }
                if (t.tool === 'rectangle') {
                    if (!t.start) { t.start = local; return; }
                    const ent = rectangle(t.start, local, { frame: f }); const cons = auto ? inferConstraints(snap, ent, 'end', () => nextId('c')) : [];
                    addDrawn(this, mode.sketchId, [ent], cons, 'Rectangle'); this._partSketchTool = null; return;
                }
            }
            return acceptPoint.call(this, p, screen);
        };
        for (const [id, label, alias, tool] of [['part-sketch-line', 'Line', 'PSLINE', 'line'], ['part-sketch-circle', 'Circle', 'PSCIRCLE', 'circle'], ['part-sketch-rectangle', 'Rectangle', 'PSRECT', 'rectangle']])
            if (U && !U.commands.some(c => c.id === id)) U.commands.push({ id, label, alias, icon: 'sketch', description: 'In-sketch ' + label });
        const run2 = proto.run;
        proto.run = async function (id, ...args) {
            if (id === 'part-sketch-line' || id === 'part-sketch-circle' || id === 'part-sketch-rectangle') {
                const mode = this.sketchMode(); const tool = id.slice('part-sketch-'.length);
                this._partSketchTool = { tool, start: null, center: null, chain: tool === 'line' && args[0] === 'chain' };
                if (this.toast) this.toast('Pick ' + (tool === 'circle' ? 'center then radius' : tool === 'rectangle' ? 'two corners' : 'start and end') + '. Esc to cancel.');
                return;
            }
            return run2.call(this, id, ...args);
        };
    }
    K.installPartSketchDraw = installPartSketchDraw;

    K.PartSketchDraw = { SNAP_TYPES, DEFAULT_SETTINGS, snapOnPlane, rayPlane, toLocal2, toWorld2, frameOf, localEntities, entityPoints2D, inferConstraints, setConstruction, applyDynamic, line, circle, rectangle, arcCenter, applyCommand, addDrawn, modify, rectSelect, reuse, nextId, installPartSketchDraw };
    if (typeof module !== 'undefined' && module.exports) module.exports = K.PartSketchDraw;
})(typeof globalThis !== 'undefined' ? globalThis : this);
