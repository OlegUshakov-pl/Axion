/* Thin frontend API client: command paths, headers and error handling. */
'use strict';
const assert = require('node:assert/strict');
require('../web/src/api-client.js');
const Api = globalThis.Axion.Api, calls = [];
const results = [];

function fakeFetch(response) {
    return (path, options) => {
        calls.push({ path, options });
        return Promise.resolve(response);
    };
}
function json(body, ok = true, status = 200) {
    return { ok, status, json: () => Promise.resolve(body) };
}
async function test(name, fn) {
    try { await fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); }
    catch (error) { results.push({ name, status: 'failed', error: error.stack }); console.error('FAIL', name, error.stack); }
}

(async () => {
    const original = globalThis.fetch;
    try {
        await test('client is registered on the Axion namespace', async () => {
            assert.ok(Api && typeof Api.newDocument === 'function');
        });
        await test('document create, open and save use dedicated endpoints', async () => {
            calls.length = 0;
            globalThis.fetch = fakeFetch(json({ uuid: 'u', type: 'part' }));
            await Api.newDocument('part', 'Bracket');
            await Api.openDocument('/tmp/bracket.axprt');
            await Api.saveDocument('/tmp/bracket.axprt');
            assert.deepEqual(calls.map(c => c.path), [
                '/api/document/new', '/api/document/open', '/api/document/save'
            ]);
            for (const call of calls) {
                assert.equal(call.options.method, 'POST');
                assert.equal(call.options.headers['X-Axion-Client'], '1');
            }
            assert.equal(JSON.parse(calls[1].options.body).path, '/tmp/bracket.axprt');
        });
        await test('single command dispatcher forwards command and args', async () => {
            calls.length = 0;
            globalThis.fetch = fakeFetch(json({ valid: true }));
            const result = await Api.command('document.validate', { detail: true });
            assert.deepEqual(result, { valid: true });
            assert.equal(calls[0].path, '/api/command');
            assert.deepEqual(JSON.parse(calls[0].options.body), {
                command: 'document.validate', args: { detail: true }
            });
        });
        await test('geometry is a GET and projections are POSTs', async () => {
            calls.length = 0;
            globalThis.fetch = fakeFetch(json({ bodyCount: 0, polylines: [] }));
            await Api.geometry();
            await Api.project('front');
            await Api.section([0, 0, 0], [0, 0, 1]);
            assert.equal(calls[0].options.method, 'GET');
            assert.equal(calls[0].path, '/api/geometry');
            assert.deepEqual(JSON.parse(calls[1].options.body), { direction: 'front' });
            assert.deepEqual(JSON.parse(calls[2].options.body), {
                origin: [0, 0, 0], normal: [0, 0, 1]
            });
        });
        await test('server errors surface their message', async () => {
            globalThis.fetch = fakeFetch(json({ error: 'No document is open.' }, false, 409));
            await assert.rejects(() => Api.saveDocument('/tmp/x.axprt'), /No document is open/);
        });
        await test('availability check degrades to standalone mode', async () => {
            globalThis.fetch = fakeFetch(json({ status: 'ok', application: 'Axion' }));
            assert.equal(await Api.available(), true);
            globalThis.fetch = () => Promise.reject(Error('offline'));
            assert.equal(await Api.available(), false);
        });
    } finally {
        globalThis.fetch = original;
    }
    const failed = results.filter(r => r.status === 'failed').length;
    console.log(`Axion API client: ${results.length - failed} passed, ${failed} failed`);
    require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
    require('node:fs').writeFileSync(
        require('node:path').join(__dirname, 'results/api-client-results.json'),
        JSON.stringify({ suite: 'Axion API client', passed: results.length - failed, failed, tests: results }, null, 2)
    );
    process.exitCode = failed ? 1 : 0;
})();
