/* Axion - editable, brand-neutral sample drawings.
   Re-export from tests/fixtures/examples.js for backward compatibility. */
(typeof window !== 'undefined' ? window : globalThis).Axion = (typeof window !== 'undefined' ? window : globalThis).Axion || {};
const fs = require('fs');
const path = require('path');
try {
    const examples = require('../tests/fixtures/examples.js');
    Object.assign((typeof window !== 'undefined' ? window : globalThis).Axion, examples);
} catch (e) {
    // If fixtures not available (e.g. browser), no-op
}
