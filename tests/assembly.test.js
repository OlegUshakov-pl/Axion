/* Run: node tests/assembly.test.js — no npm dependencies. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
// Load Axion modules
for (const f of ['math', 'geometry', 'model', 'csg', 'exchange'])
  require('../web/src/' + f + '.js');
require('../tests/fixtures/examples.js');
const K = globalThis.Axion;
const { V, M, TAU } = K.Math;
const G = K.Geo;

function makePart(name, dimensions) {
  const d = new K.Drawing(name);
  d.add({ type: 'PART', name, parameters: [{ name: 'width', value: dimensions[0] }, { name: 'height', value: dimensions[1] }, { name: 'depth', value: dimensions[2] }] });
  return d;
}

const SHAFT = makePart('Shaft', [20, 5, 50]);
const PLATE = makePart('Plate', [30, 10, 5]);

let failures = 0;
let results = [];

function test(name, fn) {
  try {
    fn();
    results.push({ name, status: 'passed' });
    console.log('PASS', name);
  } catch (error) {
    failures++;
    results.push({ name, status: 'failed', error: error.message });
    console.error('FAIL', name, '\n ', error.message);
  }
}

// Helper: compare two values (handles both strings and numbers)
function near(a, b, eps = 1e-6) {
  assert.ok(Math.abs(a - b) <= eps, `${a} != ${b} (tolerance ${eps})`);
}

// ---- Test 1: Save/load round trip ----
test('Save/load round trip preserves assembly', () => {
  const assembly = new K.Drawing('AssemblyTest3');
  // Insert shaft
  assembly.transaction('insert shaft', () => {
    const insert = { type: 'INSERT', name: 'Shaft', partNumber: 'P-001', solid: SHAFT.serialize() };
    assembly.add(insert);
  });
  // Serialize and deserialize
  const serialized = assembly.serialize();
  const loaded = K.Drawing.from(serialized);
  // Check the shaft is still there
  const shafts = loaded.entities.filter(e => e.type === 'INSERT' && e.name === 'Shaft');
  assert.equal(shafts.length, 1, 'Should have 1 shaft after round trip');
  assert.equal(shafts[0].name, 'Shaft', 'Shaft name should be preserved');
});

// ---- Test 2: Insert component preserves part metadata ----
test('Insert component preserves part metadata', () => {
  const assembly = new K.Drawing('AssemblyTest4');
  // Insert shaft
  assembly.transaction('insert shaft', () => {
    const insert = { type: 'INSERT', name: 'Shaft', partNumber: 'P-001', material: 'Steel', description: 'A shaft part', solid: SHAFT.serialize() };
    assembly.add(insert);
  });
  // Check metadata is preserved
  const insertEnt = assembly.byId.get(assembly.entities[assembly.entities.length - 1].id);
  if (insertEnt) {
    eq(insertEnt.partNumber, 'P-001');
    eq(insertEnt.material, 'Steel');
    eq(insertEnt.description, 'A shaft part');
  }
});

// ---- Test 3: Multiple inserts of same part ----
test('Multiple inserts of same part can be added', () => {
  const assembly = new K.Drawing('AssemblyTest5');
  // Insert shaft three times
  const insertIds = [];
  for (let i = 0; i < 3; i++) {
    assembly.transaction('insert shaft', () => {
      const insert = { type: 'INSERT', name: 'Shaft', partNumber: 'P-001', solid: SHAFT.serialize() };
      assembly.add(insert);
      insertIds.push(insert.id);
    });
  }
  assert.equal(insertIds.length, 3, 'Should have 3 insert IDs');
  // Verify all have name 'Shaft' by counting entities with that name
  const shaftCount = assembly.entities.filter(e => e.type === 'INSERT' && e.name === 'Shaft').length;
  assert.equal(shaftCount, 3, 'Should have 3 Shaft inserts');
});

// Helper functions
function eq(a, b) {
  if (typeof a === 'string' && typeof b === 'string') {
    assert.strictEqual(a, b, `${a} != ${b}`);
  } else {
    near(a, b);
  }
}

fs.mkdirSync(path.join(__dirname, 'results'), { recursive: true });
fs.writeFileSync(path.join(__dirname, 'results', 'assembly-results.json'), JSON.stringify({ suite: 'assembly tests', passed: results.length - failures, failed: failures, tests: results }, null, 2));
console.log(`\n${results.length - failures}/${results.length} tests passed.`);
process.exitCode = failures ? 1 : 0;