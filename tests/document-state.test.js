/* Shared document state store feeds Browser tree and Timeline. */
'use strict';
const assert = require('node:assert/strict');
require('../web/src/math.js');
require('../web/src/document-state.js');
require('../web/src/timeline.js');
require('../web/src/ui.js');
const K = globalThis.Axion, results = [];

function test(name, fn) { try { fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); }
    catch (error) { results.push({ name, status: 'failed', error: error.stack }); console.error('FAIL', name, error.stack); } }

function fakeDoc() {
    return {
        id: 'doc1', name: 'Sheet', type: 'drawing2d', units: 'mm', revision: 3,
        entities: [{ id: 'e1', type: 'LINE' }, { id: 'e2', type: 'MESH', solid: {} }],
        layers: [{ id: '0' }], selection: new Set(['e1']), part: null, production: {},
        undoStack: [{ label: 'Line', state: '{}' }], redoStack: []
    };
}

test('syncLocal produces a real document snapshot', () => {
    const state = K.DocumentState.syncLocal(fakeDoc());
    assert.equal(state.name, 'Sheet');
    assert.equal(state.entityCount, 2);
    assert.equal(state.bodyCount, 1);
    assert.equal(state.selectedCount, 1);
    assert.equal(state.layerCount, 1);
    assert.equal(state.revision, 3);
});

test('subscribers are notified', () => {
    let seen = null;
    const off = K.DocumentState.subscribe(s => { seen = s; });
    K.DocumentState.syncLocal(fakeDoc());
    assert.ok(seen && seen.name === 'Sheet');
    off();
});

test('Timeline reads from document state', () => {
    const entries = [];
    const orig = K.UI.icon; K.UI.icon = () => '';
    // minimal DOM stub
    const nodes = {};
    globalThis.document = { getElementById: id => (nodes[id] ||= { innerHTML: '', textContent: '' }) };
    K.Timeline.render({ doc: fakeDoc(), timelineIndex: 0 });
    assert.ok(nodes['timeline-items'].innerHTML.includes('Document'));
    assert.ok(nodes['timeline-items'].innerHTML.includes('Line'));
    K.UI.icon = orig;
});

const failed = results.filter(r => r.status === 'failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results/document-state-results.json'),
    JSON.stringify({ suite: 'Axion document state', passed: results.length - failed, failed, tests: results }, null, 2));
process.exitCode = failed ? 1 : 0;
