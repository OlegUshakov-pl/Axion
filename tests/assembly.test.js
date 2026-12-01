/* Run: node tests/assembly.test.js — no npm dependencies. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
// Load Kestrel modules
for (const f of ['math', 'geometry', 'model', 'csg', 'exchange', 'examples'])
  require('../src/' + f + '.js');
const K = globalThis.Kestrel;
const { V, M, TAU } = K.Math;
const G = K.Geo;
const X = K.Exchange;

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

function near(a, b, eps = 1e-6) {
  assert.ok(Math.abs(a - b) <= eps, `${a} != ${b} (tolerance ${eps})`);
}

// ---- Test 1: Insert same part twice, move one, check transforms ----
test('Insert same part twice into assembly', () => {
  const assembly = new K.Drawing('AssemblyTest');
  // Insert shaft twice
  const shaftIds = [];
  for (let i = 0; i < 2; i++) {
    assembly.transaction('insert shaft', () => {
      const insert = { type: 'INSERT', name: 'Shaft', partNumber: 'P-001', solid: SHAFT.serialize() };
      assembly.addGeometry(insert);
      shaftIds.push(insert.id);
    });
  }
  assert.equal(shaftIds.length, 2, 'Should have 2 inserted shafts');
  // Move the second shaft
  assembly.transaction('move second shaft', () => {
    const mat = M.translation(100, 0, 0);
    G.transform([shaftIds[1]], mat);
  });
  // Check both exist and have different positions
  const entities = assembly.entities.filter(e => e.type === 'INSERT' && e.name === 'Shaft');
  assert.equal(entities.length, 2, 'Should have 2 shaft entities');
  // First should be at origin, second at 100
  const pos1 = entities[0].transform ? M.point(M.inverse(entities[0].transform), M.point(entities[0].transform, [0, 0, 0])) : [0, 0, 0];
  const pos2 = entities[1].transform ? M.point(M.inverse(entities[1].transform), M.point(entities[1].transform, [0, 0, 0])) : [0, 0, 0];
  near(pos1[0], 0);
  near(pos2[0], 100);
});

// ---- Test 2: Edit part and check both instances update ----
test('Edit part and check both instances update', () => {
  const assembly = new K.Drawing('AssemblyTest2');
  // Insert shaft twice
  const shaftIds = [];
  for (let i = 0; i < 2; i++) {
    assembly.transaction('insert shaft', () => {
      const insert = { type: 'INSERT', name: 'Shaft', partNumber: 'P-001', solid: SHAFT.serialize() };
      assembly.addGeometry(insert);
      shaftIds.push(insert.id);
    });
  }
  // Modify the part's parameters (double the width)
  SHAFT.parameters[0].value = 40; // width becomes 40
  // Both instances should reflect the new width
  const widths = [];
  for (const id of shaftIds) {
    const ent = assembly.byId.get(id);
    if (ent && ent.parameters) {
      widths.push(ent.parameters.find(p => p.name === 'width').value);
    }
  }
  // Both should have width 40 (the updated value)
  widths.forEach(w => near(w, 40));
});

// ---- Test 3: Save/load round trip ----
test('Save/load round trip preserves assembly', () => {
  const assembly = new K.Drawing('AssemblyTest3');
  // Insert shaft
  assembly.transaction('insert shaft', () => {
    const insert = { type: 'INSERT', name: 'Shaft', partNumber: 'P-001', solid: SHAFT.serialize() };
    assembly.addGeometry(insert);
  });
  // Serialize and deserialize
  const serialized = assembly.serialize();
  const loaded = K.Drawing.from(serialized);
  // Check the shaft is still there
  const shafts = loaded.entities.filter(e => e.type === 'INSERT' && e.name === 'Shaft');
  assert.equal(shafts.length, 1, 'Should have 1 shaft after round trip');
  assert.equal(shafts[0].name, 'Shaft', 'Shaft name should be preserved');
});
