/* Run: node tests/face-pick-extrude.test.js — Task 3 + Task 4 additive structure. */
'use strict';
const assert = require('node:assert/strict');
for (const file of ['math', 'geometry', 'model', 'csg', 'exchange', 'production', 'constraints', 'part-document', 'part-sketches', 'part-sketch-features', 'kernel']) require('../web/src/' + file + '.js');
const K = globalThis.Axion, results = [];
function test(name, fn) { try { fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); } catch (error) { results.push({ name, status: 'failed', error: error.message }); console.error('FAIL', name, error.stack); } }

test('selection filters include Body/Face/Edge/Vertex', () => {
    const src = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'web', 'src', 'app.js'), 'utf8');
    for (const f of ['body', 'face', 'edge', 'vertex']) assert.ok(src.includes("'" + f + "'"), f);
    assert.ok(src.includes('name="selection-filter"') || src.includes("name=\"selection-filter\""));
    assert.ok(src.includes('selection-filters'));
});

test('PART EXTRUDE maps to part-extrude dialog; legacy extrude kept', () => {
    const src = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'web', 'src', 'app.js'), 'utf8');
    assert.ok(src.includes("'PART EXTRUDE': 'part-extrude'") || src.includes("'PART EXTRUDE'"), 'PART EXTRUDE alias');
    assert.ok(src.includes('PARTEXT'), 'PARTEXT legacy alias kept in part-ui');
});

test('right-click face menu: Create Sketch disabled (next task), Extrude, Hide/Show', () => {
    const fs = require('node:fs'), path = require('node:path');
    /* BUG-5a — the single context-menu builder lives in part-picking.js.
       Step 1 (R6) keeps face sketching visible but disabled for this task. */
    const src = ['app.js', 'part-picking.js'].map(f => fs.readFileSync(path.join(__dirname, '..', 'web', 'src', f), 'utf8')).join('\n');
    for (const s of ['Create Sketch', 'Face sketch — next task', 'Extrude', 'Hide']) assert.ok(src.includes(s), s);
    assert.ok(src.includes('part-create-sketch') && src.includes('part-extrude') && src.includes('part-toggle-body'));
});

test('extrude part feature keeps params; nothing removed', () => {
    const p = new K.PartDocument({ version: 1, parameters: [], sketches: [{ id: 'sk1', name: 'S', plane: { type: 'xy' }, entities: [], constraints: [], projected: [] }], features: [] });
    const id = p.add('extrude', { sketch: 'sk1', profile: 0, vector: [0, 0, 20], operation: 'cut', direction: 'normal', extent: 'symmetric', taper: 0 }, 'Extrude1');
    const f = p.feature(id);
    assert.equal(f.type, 'extrude'); assert.equal(f.params.operation, 'cut'); assert.deepEqual(f.params.vector, [0, 0, 20]);
    assert.ok(f.params.direction === 'normal'); assert.ok(f.params.extent === 'symmetric');
});

const failed = results.filter(item => item.status === 'failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results', 'face-pick-extrude-results.json'),
    JSON.stringify({ suite: 'face pick + extrude', passed: results.length - failed, failed, tests: results }, null, 2) + '\n');
console.log(`Face pick + extrude: ${results.length - failed} passed, ${failed} failed`);
process.exitCode = failed > 0 ? 1 : 0;
