/* Run: node tests/document-types.test.js — Task 1: Document Types + .kcad v4. */
'use strict';
const assert = require('node:assert/strict');
for (const file of ['math', 'geometry', 'model', 'csg', 'exchange', 'production', 'constraints', 'part-document', 'part-sketches', 'workspaces']) require('../web/src/' + file + '.js');
const K = globalThis.Axion, results = [];
function test(name, fn) { try { fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); } catch (error) { results.push({ name, status: 'failed', error: error.message }); console.error('FAIL', name, error.stack); } }

const base = () => new K.Drawing('Doc').serialize();

test('document has a type property, defaulting to legacy 2D drawing', () => {
    const d = new K.Drawing('X');
    assert.equal(d.type, 'drawing2d');
    assert.ok(K.DocumentTypes.list.includes('part'));
    assert.ok(K.DocumentTypes.list.includes('assembly'));
    assert.ok(K.DocumentTypes.list.includes('drawing'));
    assert.ok(K.DocumentTypes.list.includes('drawing2d'));
});

test('.kcad v4 is written with documentType', () => {
    const d = new K.Drawing('Part1'); d.type = 'part';
    const data = d.serialize();
    assert.equal(data.version, 4);
    assert.equal(data.documentType, 'part');
    assert.equal(data.format, 'kestrel-cad');
});

test('documentType round trips through .kcad v4', () => {
    for (const type of ['part', 'assembly', 'drawing', 'drawing2d']) {
        const d = new K.Drawing('D'); d.type = type;
        const reopened = K.Drawing.from(JSON.parse(JSON.stringify(d.serialize())));
        assert.equal(reopened.type, type, type);
    }
});

test('v1 projects still open and migrate', () => {
    const p = base(); p.version = 1; delete p.production; delete p.documentType;
    const d = K.Drawing.from(p);
    assert.equal(d.type, 'drawing2d');
    assert.equal(d.serialize().version, 4);
});

test('v2 projects still open', () => {
    const p = base(); p.version = 2; delete p.documentType;
    assert.ok(K.Drawing.from(p));
});

test('v3 projects still open', () => {
    const p = base(); p.version = 3; delete p.documentType;
    assert.ok(K.Drawing.from(p));
});

test('v1-v3 heuristic: feature history -> part', () => {
    const p = base(); p.version = 3; delete p.documentType;
    p.part = { version: 1, parameters: [], sketches: [], features: [{ id: 'f1', type: 'extrude', params: {} }] };
    const d = K.Drawing.from(p);
    assert.equal(d.type, 'part');
});

test('v1-v3 heuristic: assembly constraints -> assembly', () => {
    const p = base(); p.version = 3; delete p.documentType;
    p.production.spatial = { version: 1, enabled: true, units: 'mm', parameters: [], constraints: [{ id: 'c1', type: 'fastened' }] };
    const migrated = K.DocumentTypes.migrate(p);
    assert.equal(migrated, 'assembly');
});

test('v1-v3 heuristic: otherwise drawing2d', () => {
    const p = base(); p.version = 3; delete p.documentType;
    assert.equal(K.DocumentTypes.migrate(p), 'drawing2d');
    assert.equal(K.Drawing.from(p).type, 'drawing2d');
});

test('unknown documentType falls back safely', () => {
    const p = base(); p.version = 4; p.documentType = 'bogus';
    assert.equal(K.Drawing.from(p).type, 'drawing2d');
});

test('unsupported .kcad version is rejected', () => {
    const p = base(); p.version = 5;
    assert.throws(() => K.Drawing.from(p), /supported Axion project/);
});

test('workspace ribbon depends on document type', () => {
    const W = K.Workspaces;
    assert.deepEqual(W.allowedTabs('part', 'MODEL'), ['PART', 'SKETCH', 'SOLID', 'SURFACE', 'UTILITIES', 'HELP']);
    assert.deepEqual(W.allowedTabs('assembly', 'ASSEMBLY'), ['ASSEMBLY', 'UTILITIES', 'HELP']);
    assert.deepEqual(W.allowedTabs('drawing', 'DRAWING'), ['DRAFTING', 'ANNOTATE', 'UTILITIES', 'HELP']);
    assert.ok(!W.allowedTabs('drawing', 'DRAWING').includes('PART'));
    assert.equal(W.workspaceFor({ type: 'part' }), 'MODEL');
    assert.equal(W.workspaceFor({ type: 'assembly' }), 'ASSEMBLY');
    assert.equal(W.workspaceFor({ type: 'drawing' }), 'DRAWING');
    assert.equal(W.typeLabel('part'), 'Part');
    assert.equal(W.typeLabel('assembly'), 'Assembly');
    assert.equal(W.typeLabel('drawing'), 'Drawing');
});

test('drawing2d legacy keeps the full ribbon', () => {
    const W = K.Workspaces;
    const tabs = W.allowedTabs('drawing2d', 'DRAWING');
    assert.ok(tabs.includes('SKETCH') && tabs.includes('DRAFTING') && tabs.includes('UTILITIES'));
    assert.ok(W.commandAllowed('drawing2d', 'part-extrude'));
});

test('part commands are blocked in a drawing document', () => {
    const W = K.Workspaces;
    assert.ok(!W.commandAllowed('drawing', 'part-extrude'));
    assert.ok(!W.commandAllowed('drawing', 'part-new'));
    assert.ok(W.commandAllowed('drawing', 'dimension'));
});

test('undo history is per document and not shared', () => {
    const a = new K.Drawing('A'), b = new K.Drawing('B');
    a.transaction('add', () => a.add('LINE', { points: [[0, 0, 0], [1, 0, 0]] }));
    assert.equal(a.undoStack.length, 1);
    assert.equal(b.undoStack.length, 0);
});

const failed = results.filter(item => item.status === 'failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results', 'document-types-results.json'),
    JSON.stringify({ suite: 'document types', passed: results.length - failed, failed, tests: results }, null, 2) + '\n');
console.log(`Document types: ${results.length - failed} passed, ${failed} failed`);
process.exitCode = failed > 0 ? 1 : 0;
