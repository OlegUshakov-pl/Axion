/* Run: node tests/origin.test.js — Task 2: Origin / 0,0,0. */
'use strict';
const assert = require('node:assert/strict');
for (const file of ['math', 'geometry', 'model', 'csg', 'exchange', 'production', 'constraints', 'part-document', 'part-sketches', 'part-sketch-mode', 'workspaces']) require('../web/src/' + file + '.js');
const K = globalThis.Kestrel, results = [];
function test(name, fn) { try { fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); } catch (error) { results.push({ name, status: 'failed', error: error.message }); console.error('FAIL', name, error.stack); } }

test('Origin model: planes XY/XZ/YZ, axes X/Y/Z, grounded Center 0,0,0', () => {
    const p = new K.PartDocument({ name: 'P', origin: { origin: [0, 0, 0], visible: { planes: true, axes: true, center: true } } });
    const o = p.origin;
    assert.ok(o); assert.equal(o.grounded, true);
    assert.deepEqual(o.origin, [0, 0, 0]);
    assert.deepEqual(Object.keys(o.planes).sort(), ['XY', 'XZ', 'YZ']);
    assert.deepEqual(o.planes.XY.normal, [0, 0, 1]);
    assert.deepEqual(o.planes.XZ.normal, [0, 1, 0]);
    assert.deepEqual(o.planes.YZ.normal, [1, 0, 0]);
    assert.deepEqual(o.axes.X, [1, 0, 0]); assert.deepEqual(o.axes.Y, [0, 1, 0]); assert.deepEqual(o.axes.Z, [0, 0, 1]);
});

test('Origin visibility eyes; part origin round trips; old files -> null', () => {
    const p = new K.PartDocument({ version: 1, parameters: [], sketches: [], features: [], origin: { origin: [0, 0, 0], visible: { planes: false } } });
    assert.equal(p.origin.visible.planes, false); assert.equal(p.origin.visible.axes, true);
    const re = new K.PartDocument(JSON.parse(JSON.stringify(p.serialize())));
    assert.equal(re.origin.visible.planes, false); assert.equal(re.origin.grounded, true);
    const legacy = new K.PartDocument({ version: 1, parameters: [], sketches: [], features: [] });
    assert.equal(legacy.origin, null);
});

test('origin frames + Center point at 0,0,0 (part-sketch-mode)', () => {
    const M = K.PartSketchMode;
    assert.deepEqual(M.ORIGIN_PLANES.xy.origin, [0, 0, 0]);
    assert.deepEqual(M.ORIGIN_PLANES.xy.normal, [0, 0, 1]);
    assert.deepEqual(M.ORIGIN_PLANES.xz.normal, [0, 1, 0]);
    assert.deepEqual(M.ORIGIN_PLANES.yz.normal, [1, 0, 0]);
    const b = M.partitionBrowser({ origin: { origin: [0, 0, 0], visible: {} }, sketches: [], features: [] });
    assert.equal(b.origin.planes.length, 3); assert.equal(b.origin.axes.length, 3);
    assert.deepEqual(b.origin.center.origin, [0, 0, 0]); assert.ok(b.origin.center.id === 'center');
    assert.equal(b.originVisible.planes, true); assert.equal(b.originVisible.axes, true); assert.equal(b.originVisible.center, true);
});

test('every sketch is bound to a plane: origin + normal', () => {
    const p = new K.PartDocument({ version: 1, parameters: [], sketches: [], features: [] });
    const id = p.addSketch({ type: 'xy' }, 'S1');
    const s = p.sketch(id);
    assert.ok(s.origin && s.normal); assert.deepEqual(s.origin, [0, 0, 0]); assert.deepEqual(s.normal, [0, 0, 1]);
    p.setSketchPlane(id, { type: 'yz' });
    assert.deepEqual(p.sketch(id).origin, [0, 0, 0]); assert.deepEqual(p.sketch(id).normal, [1, 0, 0]);
    const id2 = p.addSketch({ origin: [1, 2, 3], normal: [0, 0, 2] }, 'S2');
    assert.deepEqual(p.sketch(id2).origin, [1, 2, 3]); assert.deepEqual(p.sketch(id2).normal, [0, 0, 1]);
});

test('Look At origin plane: setViewToPlane exists', () => {
    assert.equal(typeof K.PartSketchMode.setViewToPlane, 'function');
    assert.equal(typeof K.PartSketchMode.planeFromFace, 'function');
});

const failed = results.filter(item => item.status === 'failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results', 'origin-results.json'),
    JSON.stringify({ suite: 'origin', passed: results.length - failed, failed, tests: results }, null, 2) + '\n');
console.log(`Origin: ${results.length - failed} passed, ${failed} failed`);
process.exitCode = failed > 0 ? 1 : 0;
