/* Step 3 (R2) — one 3-plane picker. Node test; no DOM. */
'use strict';
const assert = require('node:assert/strict');
const path = require('node:path');

globalThis.window = globalThis;
const K = globalThis.Axion = {};
function req(f) { require(path.join(__dirname, '..', 'web', 'src', f)); }
/* minimal stubs so the additive module loads */
req('math.js'); req('ui.js'); req('part-document.js'); req('part-sketches.js'); req('part-sketch-mode.js');
req('part-plane-picker.js');
const P = K.PartPlanePicker;

let passed = 0, failed = 0;
function test(name, fn) { try { fn(); passed++; console.log('PASS', name); } catch (e) { failed++; console.error('FAIL', name, '\n', e); } }

test('three planes, canonical types', () => {
    assert.deepEqual(P.PLANE_TYPES.slice(), ['origin_xy', 'origin_yz', 'origin_xz']);
    for (const t of P.PLANE_TYPES) assert.ok(P.PLANES[t]);
});

test('XY convention documented once: normal +Z; XZ normal +Y; YZ normal +X', () => {
    assert.deepEqual(P.originPlane('origin_xy').normal, [0, 0, 1]);
    assert.deepEqual(P.originPlane('origin_xy').x_axis, [1, 0, 0]);
    assert.deepEqual(P.originPlane('origin_xy').y_axis, [0, 1, 0]);
    assert.deepEqual(P.originPlane('origin_yz').normal, [1, 0, 0]);
    assert.deepEqual(P.originPlane('origin_xz').normal, [0, 1, 0]);
    assert.match(P.originPlane('origin_xy').orientation, /XY/);
});

test('orientation hints shown', () => {
    assert.equal(P.originPlane('origin_xy').orientation, 'XY — normal +Z');
});

test('legacy aliases normalize; unknown -> origin_xy', () => {
    assert.equal(P.normalizePlaneType('xy'), 'origin_xy');
    assert.equal(P.normalizePlaneType('yz'), 'origin_yz');
    assert.equal(P.normalizePlaneType('xz'), 'origin_xz');
    assert.equal(P.normalizePlaneType('origin_xz'), 'origin_xz');
    assert.equal(P.normalizePlaneType('nonsense'), 'origin_xy');
});

test('legacy token maps to existing part-create-sketch-* frames', () => {
    assert.equal(P.legacyType('origin_xy'), 'xy');
    assert.equal(P.legacyType('origin_yz'), 'yz');
    assert.equal(P.legacyType('origin_xz'), 'xz');
});

test('stored plane record: type/origin/normal/x_axis/y_axis', () => {
    const r = P.planeRecord('origin_yz');
    assert.equal(r.type, 'origin_yz');
    assert.ok(Array.isArray(r.origin) && Array.isArray(r.normal));
    assert.ok(Array.isArray(r.x_axis) && Array.isArray(r.y_axis));
});

test('visibility: Sketch on XY / Sketch1 (XY) / Plane: XY', () => {
    assert.equal(P.sketchHeader('Sketch1', 'origin_xy'), 'Sketch1 on XY');
    assert.match(P.browserLabel('Sketch1', 'origin_yz'), /Sketch1 \(YZ\)/);
    assert.equal(P.propertyValue('origin_xz'), 'Plane: XZ');
});

test('R2.6 changing plane after geometry disabled with reason', () => {
    assert.equal(P.canChangePlane({ entities: [] }), true);
    assert.equal(P.canChangePlane({ entities: [{ type: 'LINE' }] }), false);
    assert.match(P.PLANE_LOCKED_REASON, /cannot be changed after geometry/i);
});

test('picker HTML shows 3 planes, pre-selects, never hides unavailable', () => {
    const html = P.pickerHTML({}, 'origin_yz');
    for (const t of ['origin_xy', 'origin_yz', 'origin_xz']) assert.ok(html.includes(t), t);
    assert.ok(html.includes('XY — normal +Z'));
    assert.ok(html.includes('aria-pressed="true"'));
});

console.log(`\nPartPlanePicker: ${passed} passed, ${failed} failed`);
require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results', 'part-plane-picker-results.json'),
    JSON.stringify({ suite: 'Step 3 three-plane picker', passed, failed }, null, 2) + '\n');
process.exitCode = failed ? 1 : 0;
