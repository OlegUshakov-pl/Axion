/* Run: node tests/face-picking.test.js — Fusion workflow Step 1 (BUG-5b):
   face/edge/body picking, hover highlight and one selection source of truth. */
'use strict';
const assert = require('node:assert/strict');

for (const file of ['math', 'geometry', 'model', 'csg', 'exchange', 'production', 'constraints', 'part-document',
    'part-sketches', 'ui', 'fusion-ui', 'commands']) require('../web/src/' + file + '.js');
const K = globalThis.Axion, results = [];
function test(name, fn) { try { fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); } catch (error) { results.push({ name, status: 'failed', error: error.message }); console.error('FAIL', name, '\n ', error.stack); } }

/* Minimal app surface used by the picking helpers. */
class App { }
App.prototype.ensureIndex = function () { };
App.prototype.refresh = function () { };
App.prototype.invalidate = function () { };
App.prototype.selectionChanged = function () { this.changed = (this.changed || 0) + 1; };
App.prototype.toast = function () { };
App.prototype.eventPoint = function (event) { return [event.clientX, event.clientY]; };
App.prototype.snapPoint = function (point) { return point; };
App.prototype.updateDynamic = function () { };
App.prototype.endDrag = function () { this.drag = null; };
App.prototype.updateToolPrompt = function () { };
App.prototype.fail = function (error) { throw error; };
/* Stand-in for the spatial index: always returns the stubbed hit. */
App.prototype.hit = function () { return this.stubHit; };
App.prototype.partNearestRef = function () { return this.stubNearest; };
require('../web/src/commands-base.js');
require('../web/src/part-ui.js');
require('../web/src/part-picking.js');
K.installPartUI(App);
K.installPartPicking(App);

/* A box body. The two top-face triangles are the first two entries, so the
   front-most hit at the centre of the top face maps to B-rep face 1 (f_top). */
const body = () => ({
    id: 'body_1', type: 'MESH', layer: 'architecture', name: 'Body',
    vertices: [[0, 0, 0], [20, 0, 0], [20, 20, 0], [0, 20, 0], [0, 0, 10], [20, 0, 10], [20, 20, 10], [0, 20, 10]],
    faces: [[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6], [0, 4, 5], [0, 5, 1], [1, 5, 6], [1, 6, 2], [2, 6, 7], [2, 7, 3], [3, 7, 4], [3, 4, 0]],
    solid: {
        solidCount: 1, volume: 4000, area: 2800,
        transform: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
        faces: [
            { id: 'f_bottom', type: 'PLANE', normal: [0, 0, -1], origin: [0, 0, 0], fingerprint: { type: 'PLANE', area: 400 } },
            { id: 'f_top', type: 'PLANE', normal: [0, 0, 1], origin: [0, 0, 10], fingerprint: { type: 'PLANE', area: 400 } },
            { id: 'f_side', type: 'PLANE', normal: [1, 0, 0], origin: [20, 0, 0], fingerprint: { type: 'PLANE', area: 200 } }
        ],
        edges: [{ id: 'e0', fingerprint: { type: 'LINE' } }, { id: 'e1', fingerprint: { type: 'LINE' } }],
        edgePolylines: [[[0, 0, 10], [20, 0, 10]]],
        /* The first two display triangles are the top face (1). */
        triangleFaces: [1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    }
});

/* Display triangles in draw order: the top pair first. */
function trianglesOf(entity) {
    const order = [2, 3, 0, 1, 4, 5, 6, 7, 8, 9, 10, 11];
    return order.map(index => ({ points: entity.faces[index].map(i => entity.vertices[i]) }));
}

function appWith(entity, hit) {
    const app = new App();
    app.doc = { part: { version: 1 }, selection: new Set(), byId: new Map([[entity.id, entity]]),
        geometry: () => ({ triangles: hit.triangles || [] }) };
    app.stubHit = hit;
    app.selectionKind = 'face';
    app.camera = { project: p => [p[0], p[1], (p[2] || 0) / 10] };
    app.renderer = { style: 'shaded-edges' };
    return app;
}

function hitFor(entity) {
    return { e: entity, face: null, triangles: trianglesOf(entity) };
}

test('a shaded click resolves the triangle under the cursor to a face id', () => {
    const entity = body(), app = appWith(entity, hitFor(entity));
    app.partSelectedRef = null;
    const face = app.pickFace([10, 10], app.stubHit);
    console.log('PICK', JSON.stringify(face));
    assert.ok(face, 'no face resolved');
    assert.equal(face.kind, 'face');
    assert.equal(face.entity, 'body_1');
    assert.equal(face.id, 'f_top', 'the triangle map must resolve to the B-rep face id, got ' + face.id);
    assert.equal(face.index, 1);
});

test('hover pre-selects a face without changing the document selection', () => {
    const entity = body(), app = appWith(entity, hitFor(entity));
    app.hoverFace = null; app.hoverBodyId = null;
    app.pointer = { x: 0, y: 0, inside: true };
    app.updateHover([10, 10]);
    assert.equal(app.hoverFace, 1, 'hover must highlight the face under the cursor');
    assert.equal(app.hoverBodyId, 'body_1');
    assert.equal(app.doc.selection.size, 0, 'hover must not select anything');
});

test('clicking a face selects face + body through one selection state', () => {
    const entity = body(), app = appWith(entity, hitFor(entity));
    app.doc.selection = new Set();
    app.partSelectedRef = null;
    app.selectModelRef([10, 10]);
    const ref = app.partSelectedRef;
    assert.ok(ref && ref.kind === 'face', 'a face reference must be stored');
    assert.equal(ref.id, 'f_top');
    assert.equal(ref.entity, 'body_1');
    assert.deepEqual([...app.doc.selection], ['body_1'], 'the selected body is the one selection source');
    assert.match(app.selectedFaceLabel(), /f_top|Planar/, 'the status label must name the face');
});

test('clicking empty space clears the face reference and the selection', () => {
    const entity = body(), app = appWith(entity, { e: entity, face: 1, triangles: [] });
    app.doc.selection = new Set(['body_1']);
    app.partSelectedRef = { kind: 'face', entity: 'body_1', index: 1, id: 'f_top' };
    app.stubHit = null;
    app.selectModelRef([5, 5]);
    assert.equal(app.partSelectedRef, null, 'the face reference must be cleared');
    assert.equal(app.doc.selection.size, 0, 'the selection must be cleared');
});

test('edge filter picks an edge reference instead of a face', () => {
    const entity = body(), app = appWith(entity, { e: entity, face: null, triangles: [] });
    app.selectionKind = 'edge';
    app.stubNearest = { kind: 'edge', entity: 'body_1', index: 0, id: 'e0' };
    app.partSelectedRef = null;
    app.selectModelRef([1, 9.5]);
    assert.equal(app.partSelectedRef.kind, 'edge');
    assert.equal(app.partSelectedRef.id, 'e0');
});

test('a body filter clears the sub-entity reference', () => {
    const entity = body(), app = appWith(entity, { e: entity, face: 1, triangles: [] });
    app.selectionKind = 'body';
    app.partSelectedRef = { kind: 'face', entity: 'body_1', index: 1, id: 'f_top' };
    app.selectModelRef([10, 10]);
    assert.equal(app.partSelectedRef, null, 'body mode has no face reference');
    assert.deepEqual([...app.doc.selection], ['body_1']);
});

/* Regression (TASK-3, Part D): synthetic cube with known triangleFaces and
   edgePolylines. Face mode click on a plane yields exactly one face (not the
   body); edge mode click near an edge picks an edge; body mode picks the body. */
test('face / edge / body filters pick exactly one sub-entity, not the whole body', () => {
    // FACE
    let entity = body(), app = appWith(entity, hitFor(entity));
    app.doc.selection = new Set(); app.partSelectedRef = null; app.selectionKind = 'face';
    app.selectModelRef([10, 10]);
    let ref = app.partSelectedRef;
    assert.ok(ref && ref.kind === 'face', 'a face reference must be stored');
    assert.notEqual(ref.kind, 'body');
    assert.equal(ref.entity, 'body_1');
    assert.equal(ref.index, 1);
    assert.equal(ref.id, 'f_top', 'exactly one B-rep face id resolved');
    assert.deepEqual([...app.doc.selection], ['body_1'], 'body holding the face stays selected');

    // EDGE
    entity = body(); app = appWith(entity, { e: entity, face: null, triangles: trianglesOf(entity) });
    app.doc.selection = new Set(); app.partSelectedRef = null; app.selectionKind = 'edge';
    app.partNearestRef = () => ({ kind: 'edge', entity: 'body_1', index: 0, id: 'e0' });
    app.selectModelRef([1, 9.5]);
    ref = app.partSelectedRef;
    assert.ok(ref && ref.kind === 'edge', 'an edge reference must be stored');
    assert.equal(ref.id, 'e0');
    assert.notEqual(ref.kind, 'face');
    assert.notEqual(ref.kind, 'body');

    // BODY
    entity = body(); app = appWith(entity, hitFor(entity));
    app.doc.selection = new Set(); app.partSelectedRef = { kind: 'face', entity: 'body_1', index: 1 }; app.selectionKind = 'body';
    app.selectModelRef([10, 10]);
    assert.equal(app.partSelectedRef, null, 'body mode has no face/edge ref');
    assert.deepEqual([...app.doc.selection], ['body_1']);
});

/* Regression (TASK-3, Part C + D): when OCCT-generated sub-entity data is
   absent (kernel not available), show a clear message instead of silently
   selecting the whole body. Covers face / edge / vertex filters. */
test('face/edge selection without OCCT data shows clear message, not silent body selection', () => {
    const scenarios = [
        ['face', e => { delete e.solid.triangleFaces; }],
        ['edge', e => { delete e.solid.edgePolylines; }],
        ['vertex', e => { e.vertices = []; }],
    ];
    for (const [kind, mutate] of scenarios) {
        const entity = body(); mutate(entity);
        const app = appWith(entity, hitFor(entity));
        app.doc.selection = new Set(['something-else']); app.partSelectedRef = null; app.selectionKind = kind;
        const toasts = []; app.toast = (msg, err) => toasts.push({ msg, err });
        // partNearestRef would have produced a ref; verify we short-circuit first.
        app.partNearestRef = () => ({ kind, entity: 'body_1', index: 0 });
        app.selectModelRef([10, 10]);
        assert.equal(app.partSelectedRef, null, kind + ': no sub-entity ref');
        assert.equal(app.doc.selection.size, 0, kind + ': must not silently select whole body');
        assert.ok(toasts.length >= 1, kind + ': user must see a clear message');
        assert.match(toasts[0].msg, /kernel unavailable/i, kind + ': message mentions kernel unavailable');
        assert.match(toasts[0].msg, /OpenCascade kernel/i, kind + ': message mentions OpenCascade kernel');
        assert.match(toasts[0].msg, /faces and edges/i, kind + ': message mentions faces and edges');
        assert.equal(toasts[0].err, true, kind + ': shown as error/warning');
    }
});

test('the picking helpers degrade to the display mesh when the kernel is absent', () => {
    const entity = body();
    delete entity.solid.faces;
    const app = appWith(entity, hitFor(entity));
    const face = app.pickFace([10, 10], app.stubHit);
    console.log('PICK', JSON.stringify(face));
    assert.ok(face, 'display-mesh picking must still resolve a face');
    assert.equal(face.index, 1);
    assert.equal(face.id, null, 'without the kernel there is no persistent face id');
});

test('the committed face has its own overlay highlight', () => {
    const entity = body(), app = appWith(entity, hitFor(entity));
    app.partSelectedRef = { kind: 'face', entity: 'body_1', index: 1, id: 'f_top' };
    const calls = [], ctx = {
        save() { }, restore() { }, beginPath() { }, closePath() { }, setLineDash() { },
        moveTo() { }, lineTo() { }, fill() { calls.push('fill'); }, stroke() { calls.push('stroke'); },
        set fillStyle(value) { calls.push('fill:' + value); },
        set strokeStyle(value) { calls.push('stroke:' + value); },
        set lineWidth(value) { calls.push('width:' + value); }
    };
    app.drawOverlay(ctx);
    assert.equal(calls.includes('stroke'), true, 'the selected face outline must be stroked');
    assert.equal(calls.some(value => String(value).includes('#63d7eb')), true, 'the selection colour must be distinct');
});

const failed = results.filter(item => item.status === 'failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results', 'face-picking-results.json'),
    JSON.stringify({ suite: 'face and edge picking', passed: results.length - failed, failed, tests: results }, null, 2) + '\n');
console.log(`Face picking: ${results.length - failed} passed, ${failed} failed`);
process.exitCode = failed > 0 ? 1 : 0;