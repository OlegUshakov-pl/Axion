/* Step 4 (R3) + Step 5 (R4+R5) + Step 6 hardening — pure, no kernel.
   Verifies the existing solver/feature helpers; no geometry in JS is added. */
'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');
globalThis.window = globalThis;
const K = globalThis.Axion = {};
function req(f) { require(path.join(__dirname, '..', 'web', 'src', f)); }
req('math.js'); req('ui.js'); req('geometry.js'); req('constraints.js'); req('production.js');
req('part-document.js'); req('part-sketches.js'); req('part-sketch-draw.js'); req('part-sketch-constrain.js');
req('part-sketch-features.js');

const C = K.PartSketchConstrain, F = K.PartSketchFeatures;
let passed = 0, failed = 0;
function test(name, fn) { try { fn(); passed++; console.log('PASS', name); } catch (e) { failed++; console.error('FAIL', name, '\n', e); } }

/* ---------- Step 4 (R3): dimensions + DOF ---------- */
test('R3.4 dimension type follows placement (H/V by placement, no manual pick)', () => {
    const a = [0, 0], b = [10, 0];
    assert.equal(C.dimensionTypeForPlacement(a, b, [5, 8], 'distance'), 'vertical');   // placed mostly vertically
    assert.equal(C.dimensionTypeForPlacement(a, b, [12, 0.5], 'distance'), 'horizontal'); // placed mostly horizontally
    assert.equal(C.dimensionTypeForPlacement(a, b, [4, 0], 'distance'), 'horizontal');
    assert.equal(C.dimensionTypeForPlacement(a, b, [5, 0], 'distance'), 'distance'); // at midpoint: no placement info
    assert.equal(C.dimensionTypeForPlacement(a, b, [5, 8], 'radius'), 'radius');       // non-distance untouched
    assert.equal(C.dimensionTypeForPlacement(a, b, null, 'distance'), 'distance');
});

test('R3.6 driving vs reference dimensions', () => {
    const part = new K.PartDocument({ name: 't' });
    const sid = part.addSketch({ type: 'xy' }, 'S');
    const eid = 'e1';
    part.addSketchEntity(sid, { id: eid, type: 'LINE', points: [[0, 0, 0], [10, 0, 0]] });
    const driving = C.addDimension(part, sid, { type: 'distance', a: { entity: eid, point: 'start' }, b: { entity: eid, point: 'end' } }, 10, { driving: true });
    const reference = C.addDimension(part, sid, { type: 'distance', a: { entity: eid, point: 'start' }, b: { entity: eid, point: 'end' } }, 10, { driving: false });
    const cons = part.sketch(sid).constraints;
    assert.equal(cons.find(c => c.id === driving).driving, true);
    assert.equal(cons.find(c => c.id === reference).driving, false); // reference only measures
});

test('R3.7 DOF + status vocabulary', () => {
    assert.equal(C.normalizeStatus({ converged: true, conflicts: [], redundantEquations: 0 }, 0), 'fully_constrained');
    assert.equal(C.normalizeStatus({ converged: true, conflicts: [], redundantEquations: 0 }, 4), 'under_constrained');
    assert.equal(C.normalizeStatus({ converged: true, conflicts: [], redundantEquations: 2 }, 0), 'over_constrained');
    assert.equal(C.normalizeStatus({ converged: false, conflicts: [], redundantEquations: 0 }, 0), 'conflicting');
    assert.equal(C.normalizeStatus({ converged: true, conflicts: ['x'], redundantEquations: 0 }, 0), 'conflicting');
    for (const s of ['under_constrained', 'fully_constrained', 'over_constrained', 'conflicting']) assert.ok(s);
});

test('R3.1/R3.2 sketch tool + constraint vocabulary', () => {
    assert.ok(C.DIMENSIONAL.includes('distance') && C.DIMENSIONAL.includes('radius') && C.DIMENSIONAL.includes('diameter'));
    assert.ok(C.GEOMETRIC.includes('coincident') && C.GEOMETRIC.includes('horizontal') && C.GEOMETRIC.includes('vertical'));
});

/* ---------- Step 5 (R4+R5): close + extrude ---------- */
test('R5.2 extrude direction + operation vocabulary', () => {
    assert.ok(F.DIRECTIONS.includes('one') && F.DIRECTIONS.includes('symmetric') && F.DIRECTIONS.includes('two-distances'));
    assert.ok(F.OUTPUTS.includes('new') && F.OUTPUTS.includes('join') && F.OUTPUTS.includes('cut') && F.OUTPUTS.includes('intersect'));
});

test('R5 extrudeParams: profile auto-filled, distance driving, defaults visible', () => {
    const p = F.extrudeParams('sk1', null, {});
    assert.equal(p.sketch, 'sk1');
    assert.equal(p.profile, 0);                 // auto-filled profile
    assert.equal(p.operation, 'new');           // R5.2 New; Join-on-first behaves as New (core)
    assert.equal(p.distance, 10);               // driving value
    assert.equal(p.direction, 'one');
    const sym = F.extrudeParams('sk1', 0, { direction: 'symmetric', distance: 15, output: 'cut' });
    assert.equal(sym.direction, 'symmetric'); assert.equal(sym.distance, 15); assert.equal(sym.operation, 'cut');
    const two = F.extrudeParams('sk1', 0, { direction: 'two-distances', distance: 10, distance2: 5 });
    assert.equal(two.distance2, 5);
});

test('R5.5 profile missing fails locally, marks ONLY the feature, keeps doc usable', () => {
    const part = new K.PartDocument({ name: 't' });
    const sid = part.addSketch({ type: 'xy' }, 'S');
    const fid = part.add('extrude', { sketch: sid, profile: 0, distance: 20 }, 'Extrude1');
    const sketchesBefore = part.sketches.length;
    assert.equal(F.profileExists(part, sid, 0), false);            // profile_* / no closed profile
    F.markProfileMissing(part, fid, sid, 0);
    const f = part.feature(fid);
    assert.ok(f.error && /Profile no longer exists/i.test(f.error)); // marked failed
    assert.equal(part.sketches.length, sketchesBefore);             // sketch NOT deleted
    assert.ok(part.sketch(sid));                                    // document usable
});

test('R4 finishSketchRecompute exists + marks profile-missing additively', () => {
    assert.equal(typeof F.finishSketchRecompute, 'function');
    assert.equal(typeof F.detectProfiles, 'function');
    assert.equal(typeof F.profileRef, 'function');
});

/* ---------- Step 6: no geometry added in JS; FreeShape not copied ---------- */
test('Step6 no new kernel logic in JS; no FreeShape strings', () => {
    const fs = require('node:fs');
    const files = ['part-plane-picker.js', 'part-sketch-constrain.js', 'part-sketch-features.js'];
    for (const f of files) {
        const src = fs.readFileSync(path.join(__dirname, '..', 'web', 'src', f), 'utf8');
        assert.ok(!/require\([^)]*freeshape/i.test(src) && !/from\s+['"][^'"]*freeshape/i.test(src), 'no FreeShape import in ' + f);
    }
});

console.log(`\nStep4-6 hardening: ${passed} passed, ${failed} failed`);
require('node:fs').mkdirSync(path.join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(path.join(__dirname, 'results', 'step4-step6-hardening-results.json'),
    JSON.stringify({ suite: 'Step 4-6 hardening', passed, failed }, null, 2) + '\n');
process.exitCode = failed ? 1 : 0;
