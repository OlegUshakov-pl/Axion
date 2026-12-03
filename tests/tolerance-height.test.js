'use strict';
/* Run: node tests/tolerance-height.test.js — no npm dependencies.
   Numeric limit deviations are drawn at 60% of the text height; the tolerance
   letter/grade stays at the full dimension text height. */
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
for (const f of ['math', 'geometry', 'model', 'csg', 'exchange', 'iso286', 'production', 'fonts', 'unicode-bidi', 'mtext'])
    require('../web/src/' + f + '.js');
const K = globalThis.Kestrel;
const results = [];
let failures = 0;
function test(name, fn) {
    try { fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); }
    catch (error) { failures++; results.push({ name, status: 'failed', error: error.message }); console.error('FAIL', name, '\n ', error.stack); }
}

const base = { type: 'DIMENSION', points: [[0, 0, 0], [40, 0, 0]], offset: -10, textHeight: 10, precision: 0, tolerance: 'H7', toleranceNumeric: true };
for (const [kind, label] of [[undefined, 'default'], ['aligned', 'aligned'], ['linear', 'linear']]) {
    test('numeric deviations at 60% for ' + label, () => {
        const text = K.Geo.geometry({ ...base, kind }).texts[0];
        assert.equal(text.text, '40 H7 (+0.025/0)');
        assert.ok(text.composition, 'expected a two-run composition for ' + (kind || 'aligned'));
        assert.deepEqual(text.composition.runs.map(r => r.style.height), [10, 6]);
        assert.equal(text.composition.runs[0].text.trim(), '40 H7');
        assert.equal(text.composition.runs[1].text.trim(), '(+0.025/0)');
    });
}
test('plain tolerance omits numeric composition', () => {
    const noNumbers = K.Geo.geometry({ ...base, toleranceNumeric: false }).texts[0];
    assert.equal(noNumbers.text, '40 H7');
    assert.equal(noNumbers.composition, undefined);
});
test('no tolerance keeps a single run', () => {
    const plain = K.Geo.geometry({ ...base, tolerance: undefined, toleranceNumeric: undefined }).texts[0];
    assert.equal(plain.composition, undefined);
});

fs.mkdirSync(path.join(__dirname, 'results'), { recursive: true });
fs.writeFileSync(path.join(__dirname, 'results', 'tolerance-height-results.json'),
    JSON.stringify({ suite: 'tolerance text height', passed: results.length - failures, failed: failures, tests: results }, null, 2));
console.log(`${results.length - failures}/${results.length} checks passed.`);
process.exitCode = failures ? 1 : 0;
