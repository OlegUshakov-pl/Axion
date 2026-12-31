/* Run: node tests/part-fillet-pick.test.js
   Regression: with a sub-entity selection filter active (part-fillet /
   part-chamfer set edge, part-shell sets face), a click whose unfiltered
   hit is a 2D sketch entity must resolve the sub-entity of the solid
   body under the cursor instead of selecting the whole body or the 2D
   sketch entity. */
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
require('../web/src/commands-base.js');
require('../web/src/part-ui.js');
require('../web/src/part-picking.js');
K.installPartUI(App);
K.installPartPicking(App);

function makeApp() {
    /* Without a filter the hit is a 2D sketch polyline; with a "solid only"
       filter the hit is the solid body. */
    const sketchHit = { e: { id: 'sk-1', type: 'POLYLINE', layer: 'model' }, distance: 0 };
    const solid = { id: 'body_1', type: 'MESH', layer: 'part', solid: {
        id: 'body_1',
        edgePolylines: [[[0, 0, 0], [0, 0, 10]]],
        edges: [{ id: 'e0' }],
        triangleFaces: null
    } };
    const app = new App();
    app.hit = function (p, filter) {
        if (filter) {
            for (const item of [sketchHit.e, solid]) if (filter(item)) return { e: item, distance: 0 };
            return null;
        }
        return sketchHit;
    };
    app.partNearestRef = function () { return { kind: 'edge', entity: 'body_1', index: 0, id: 'e0' }; };
    app.doc = { part: { version: 1 }, selection: new Set(), byId: new Map() };
    app.selectionKind = 'edge';
    app.partSelectedRef = null;
    return app;
}

test('edge filter prefers the solid hit over a 2D sketch entity', () => {
    const app = makeApp();
    app.selectModelRef([10, 10]);
    assert.equal(app.partSelectedRef && app.partSelectedRef.kind, 'edge', 'an edge reference must be stored, got ' + JSON.stringify(app.partSelectedRef));
    assert.equal(app.partSelectedRef.id, 'e0');
    assert.deepEqual([...app.doc.selection], ['body_1'], 'the body holding the picked edge stays selected');
});

test('body filter still selects the 2D entity when no sub-entity filter is set', () => {
    const app = makeApp();
    app.selectionKind = 'body';
    app.partNearestRef = function () { return null; };
    app.selectModelRef([10, 10]);
    assert.equal(app.partSelectedRef, null, 'body mode has no sub-entity ref');
    assert.deepEqual([...app.doc.selection], ['sk-1'], 'the 2D entity is selected in body mode');
});

const failed = results.filter(item => item.status === 'failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results', 'part-fillet-pick-results.json'),
    JSON.stringify({ suite: 'part fillet pick regression', passed: results.length - failed, failed, tests: results }, null, 2) + '\n');
