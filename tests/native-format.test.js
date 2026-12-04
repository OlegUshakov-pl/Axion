/* Run: node tests/native-format.test.js — client-side native container round trip. */
'use strict';
const fs = require('fs');
const path = require('path');
const assert = require('assert');

require('../web/src/native-format.js');
const NF = globalThis.Axion.NativeFormat;
const results = [];

async function test(name, fn) {
    try { await fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); }
    catch (error) { results.push({ name, status: 'failed', error: error.message }); console.error('FAIL', name, error); }
}

const legacy = () => ({
    format: 'kestrel-cad', version: 4, documentType: 'part', name: 'Bracket', units: 'mm',
    currentLayer: 'layer-0',
    layers: [{ id: 'layer-0', name: '0', color: '#ffffff', visible: true, locked: false }],
    entities: [{ id: 'e1', type: 'LINE', layer: 'layer-0', points: [[0, 0, 0], [10, 0, 0]] }],
    part: { name: 'Bracket', features: [{ id: 'f1', type: 'extrude', profile: 's1' }], sketches: [{ id: 's1', entities: [] }], parameters: [] },
    production: {}, camera: { yaw: 0, pitch: 0, distance: 100 }
});

(async () => {
    await test('native extensions follow the document type', () => {
        assert.equal(NF.extensionFor('part'), '.axprt');
        assert.equal(NF.extensionFor('assembly'), '.axasm');
        assert.equal(NF.extensionFor('drawing'), '.axdrw');
        assert.equal(NF.extensionFor('drawing2d'), '.axdrw');
        assert.equal(NF.typeForExtension('bracket.AXPRT'), 'part');
        assert.ok(NF.isNative('bracket.axasm'));
        assert.ok(!NF.isNative('bracket.kcad'));
    });

    await test('packed bytes are a ZIP with manifest.json and document.json', async () => {
        const bytes = NF.pack(legacy(), { type: 'part', uuid: '550e8400-e29b-41d4-a716-446655440000' });
        const entries = await NF.unzip(bytes);
        const manifest = JSON.parse(new TextDecoder().decode(entries.get('manifest.json')));
        const document = JSON.parse(new TextDecoder().decode(entries.get('document.json')));
        assert.equal(manifest.format, 'axion');
        assert.equal(manifest.type, 'part');
        assert.equal(manifest.schemaVersion, 1);
        assert.equal(manifest.uuid, '550e8400-e29b-41d4-a716-446655440000');
        assert.equal(manifest.application, 'Axion');
        assert.ok(/^\d{4}-\d\d-\d\dT.*Z$/.test(manifest.created));
        assert.equal(document.uuid, manifest.uuid);
        assert.equal(document.documentType, 'part');
        assert.equal(document.data.legacy.name, 'Bracket');
        assert.equal(document.data.legacy.format, 'kestrel-cad');
        assert.equal(document.data.legacy.documentType, 'part');
        assert.deepEqual(document.data.features, legacy().part.features);
    });

    await test('native container round trip restores the editable record', async () => {
        const source = legacy();
        const bytes = NF.pack(source, { type: 'part' });
        const result = await NF.unpack(bytes);
        assert.equal(result.info.type, 'part');
        assert.equal(result.legacy.name, 'Bracket');
        assert.equal(result.legacy.documentType, 'part');
        assert.deepEqual(result.legacy.entities, source.entities);
        assert.equal(result.legacy.format, 'kestrel-cad');
    });

    await test('native files written by the Python core can be opened', async () => {
        const fixture = path.join(__dirname, 'fixtures', 'native-part.axprt');
        if (fs.existsSync(fixture)) {
            const result = await NF.unpack(new Uint8Array(fs.readFileSync(fixture)));
            assert.equal(result.info.type, 'part');
            assert.equal(result.legacy.name, 'Core bracket');
            assert.ok(Array.isArray(result.legacy.entities));
        }
    });

    await test('invalid containers are rejected clearly', async () => {
        await assert.rejects(() => NF.unpack(new Uint8Array([1, 2, 3])), /not a valid Axion ZIP/);
        const bytes = NF.pack(legacy(), { type: 'part' });
        const entries = await NF.unzip(bytes);
        const manifest = JSON.parse(new TextDecoder().decode(entries.get('manifest.json')));
        manifest.schemaVersion = 99;
        const patched = NF.zip([
            { name: 'manifest.json', data: new TextEncoder().encode(JSON.stringify(manifest)) },
            { name: 'document.json', data: entries.get('document.json') }
        ], new Date());
        await assert.rejects(() => NF.unpack(patched), /newer than this application/);
    });

    const out = path.join(__dirname, 'results', 'native-format-results.json');
    fs.mkdirSync(path.dirname(out), { recursive: true });
    const failed = results.filter(r => r.status === 'failed').length;
    fs.writeFileSync(out, JSON.stringify({ passed: results.length - failed, failed, tests: results }, null, 2) + '\n');
})();
