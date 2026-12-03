/* Single command dispatcher: registry + chaining + base fallback. */
'use strict';
const assert = require('node:assert/strict');
require('../web/src/math.js');
require('../web/src/commands.js');
const K = globalThis.Axion, results = [];

async function test(name, fn) { try { await fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); }
    catch (error) { results.push({ name, status: 'failed', error: error.stack }); console.error('FAIL', name, error.stack); } }

(async () => {
    await test('App.prototype.run becomes one dispatcher', async () => {
        function App() { }
        App.prototype.baseRun = async function (id) { return 'base:' + id; };
        K.Commands.install(App, App.prototype.baseRun);
        assert.equal(typeof App.prototype.run, 'function');
    });

    await test('registered handlers are tried before the base command', async () => {
        function App() { }
        App.prototype.baseRun = async function (id) { return 'base:' + id; };
        K.Commands.install(App, App.prototype.baseRun);
        K.Commands.register(async function (id, ...args) {
            if (id !== 'claimed') return K.Commands.next(this, id, ...args);
            return 'handled:' + args.join(',');
        });
        const app = new App();
        assert.equal(await app.run('other'), 'base:other');
        assert.equal(await app.run('claimed', 1, 2), 'handled:1,2');
    });

    await test('handlers delegate in registration order', async () => {
        function App() { }
        App.prototype.baseRun = async function (id) { return 'base:' + id; };
        K.Commands.install(App, App.prototype.baseRun);
        K.Commands.register(async function (id, ...args) { return 'first->' + await K.Commands.next(this, id, ...args); });
        K.Commands.register(async function (id, ...args) { return 'second->' + await K.Commands.next(this, id, ...args); });
        const app = new App();
        assert.equal(await app.run('go'), 'first->second->base:go');
    });

    const failed = results.filter(r => r.status === 'failed').length;
    require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
    require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results/commands-results.json'),
        JSON.stringify({ suite: 'Axion command dispatcher', passed: results.length - failed, failed, tests: results }, null, 2));
    process.exitCode = failed ? 1 : 0;
})();
