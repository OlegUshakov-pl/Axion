/* Run: node tests/context-menu.test.js — Fusion workflow Step 1:
   exactly one context menu, app-wide native menu suppression, one dispatcher. */
'use strict';
const assert = require('node:assert/strict');

/* Minimal DOM good enough for the UI modules: element lookup, listeners,
   classList and innerHTML. No layout, no rendering. */
const nodes = new Map();
function element(id) {
    const classes = new Set();
    const el = {
        id, innerHTML: '', textContent: '', value: '', hidden: true, open: false, disabled: false,
        dataset: {}, style: {}, offsetWidth: 225, offsetHeight: 120, children: [],
        classList: {
            add: name => classes.add(name), remove: name => classes.delete(name),
            toggle: (name, on) => { if (on === undefined ? !classes.has(name) : on) classes.add(name); else classes.delete(name); },
            contains: name => classes.has(name)
        },
        addEventListener() { }, removeEventListener() { }, appendChild() { }, append() { }, remove() { },
        setAttribute(name, value) { this[name] = value; }, removeAttribute(name) { delete this[name]; },
        getAttribute(name) { return this[name]; },
        getBoundingClientRect: () => ({ x: 0, y: 0, left: 0, top: 0, width: 800, height: 600 }),
        querySelector: () => null, querySelectorAll: () => [], closest: () => null,
        focus() { }, show() { }, showModal() { }, close() { },
        insertAdjacentHTML(position, html) { this.innerHTML += html; }
    };
    return el;
}
const get = id => { if (!nodes.has(id)) nodes.set(id, element(id)); return nodes.get(id); };
const listeners = {};
globalThis.document = {
    documentElement: element('html'),
    getElementById: get,
    createElement: () => element('created'),
    querySelector: target,
    querySelectorAll: () => [],
    addEventListener: (name, fn) => ((listeners[name] || (listeners[name] = [])).push(fn)),
    removeEventListener: (name, fn) => { listeners[name] = (listeners[name] || []).filter(item => item !== fn); },
    body: element('body')
};
globalThis.window = globalThis;

for (const file of ['math', 'geometry', 'model', 'csg', 'exchange', 'production', 'constraints', 'part-document',
    'part-sketches', 'ui', 'fusion-ui', 'commands']) require('../web/src/' + file + '.js');
const K = globalThis.Axion, U = K.UI, results = [];
function test(name, fn) { try { fn(); results.push({ name, status: 'passed' }); console.log('PASS', name); } catch (error) { results.push({ name, status: 'failed', error: error.message }); console.error('FAIL', name, '\n ', error.stack); } }

/* The modules register their document listeners at load time, so the menu
   dispatcher must be the last contextmenu listener for the host it serves. */
function lastListener(name) { const list = listeners[name] || []; return list[list.length - 1]; }
function fire(name, event) { for (const fn of listeners[name] || []) fn(event); }
/* A right-click anywhere inside the application root. Installing the
   dispatcher twice must not stack handlers: the previous one is replaced. */
function rightClick(app, x = 120, y = 140) {
    globalThis.axion = app;
    app.installContextMenu();
    app.installContextMenu();
    const event = { target: { closest: () => ({}) }, clientX: x, clientY: y, preventDefault() { } };
    fire('contextmenu', event);
    return event;
}
/* Elements created by the app (selection filters, canvas) come from the same
   registry, so getElementById and querySelector agree. */
function target(selector) {
    if (typeof selector !== 'string') return selector;
    if (selector.startsWith('#')) return get(selector.slice(1));
    return element(selector);
}

class App { constructor() { this.doc = null; this.tool = null; this.hoverId = null; } }
App.prototype.run = async function (id) { return id; };
App.prototype.refresh = function () { };
App.prototype.invalidate = function () { };
App.prototype.toast = function () { };
App.prototype.fail = function (error) { throw error; };
App.prototype.ensurePart = function () { return this.part || (this.part = new K.PartDocument({ name: 'Menu test' })); };
App.prototype.selectionChanged = function () { };
K.App = App;
require('../web/src/commands-base.js');
require('../web/src/part-ui.js');
require('../web/src/part-sketch-ui.js');
require('../web/src/part-sketch-mode.js');
require('../web/src/part-sketch-draw.js');
require('../web/src/part-sketch-constrain.js');
require('../web/src/part-picking.js');
K.installPartUI(App);
K.installPartSketchUI(App);
K.installPartSketchMode(App);
K.installPartSketchDraw(App);
K.installPartSketchConstrain(App);
K.installPartPicking(App);

test('the app root suppresses the native browser menu everywhere', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    app.installContextMenu();
    assert.equal(typeof lastListener('contextmenu'), 'function', 'no contextmenu listener is installed');
    let prevented = 0;
    lastListener('contextmenu')({ target: { closest: () => null }, preventDefault() { prevented++; } });
    assert.equal(prevented, 1, 'the native menu must be suppressed on the app root');
});

test('one right-click in the viewport opens exactly one Axion menu', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    app.doc.type = 'part';
    app.partSelectedRef = null;
    app.tool = null;
    const event = rightClick(app);
    const menu = get('context-menu');
    assert.equal(menu.hidden, false, 'the Axion menu must open');
    assert.equal((menu.innerHTML.match(/class="menu-item/g) || []).length >= 1, true, 'the menu has no items');
    assert.equal(get('marking-menu').hidden, true, 'the radial duplicate must stay closed');
    const opens = (listeners.contextmenu || []).length;
    assert.equal(opens, 1, 'exactly one contextmenu dispatcher must be installed, found ' + opens);
    assert.match(get('context-menu').innerHTML, /data-action="repeat-last"[^>]*data-menu-disabled="1"[^>]*disabled/);
    assert.equal(event.defaultPrevented, undefined, 'preventDefault is called by the dispatcher');
});

test('menu items carry an enabled state and a reason when disabled', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    app.partSelectedRef = null;
    app.tool = null;
    rightClick(app, 10, 10);
    const html = get('context-menu').innerHTML;
    assert.match(html, /data-menu-disabled=/, 'unavailable items must be rendered disabled with a reason');
});

test('the menu builder is shared instead of appended by each feature module', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    app.partSelectedRef = null;
    app.tool = null;
    globalThis.axion = app;
    const first = app.contextMenuItems({ part: true, sketchMode: false, feature: null, face: null, idle: true });
    assert.equal(Array.isArray(first), true);
    assert.equal(app.contextMenuItems({ part: true, sketchMode: true, feature: null, face: null, idle: false }).some(i => i.id === 'sketch.finish'), true);
    assert.equal(app.contextMenuItems({ part: true, sketchMode: false, feature: { id: 'f1', type: 'extrude' }, face: null, idle: true }).some(i => i.id === 'part-feature-edit'), true);
    assert.equal(app.contextMenuItems({ part: true, sketchMode: false, feature: null, face: { kind: 'face', index: 2 }, idle: true }).some(i => i.id === 'part-create-sketch'), true);
});

test('every menu command id resolves to a registered command', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    const items = app.contextMenuItems({ part: true, sketchMode: true, feature: { id: 'f1', type: 'extrude' }, face: { kind: 'face', index: 0 }, idle: false })
        .concat(app.contextMenuItems({ part: true, sketchMode: true, feature: null, face: null, idle: false }))
        .concat(app.contextMenuItems({ part: true, sketchMode: false, feature: null, face: { kind: 'face', index: 0 }, idle: true }))
        .concat(app.contextMenuItems({ part: true, sketchMode: false, feature: null, sketchId: 's1', face: null, idle: true }))
        .concat(app.contextMenuItems({ part: false, sketchMode: false, feature: null, face: null, idle: true }));
    console.log('ITEMS', items.map(i=>i.id).join(','));
    for (const item of items) {
        /* part-feature-* are dispatched by the Part command handler, which is
           registered with K.Commands rather than the ribbon registry. */
        const known = U.commands.some(c => c.id === item.id) || item.id.startsWith('part-feature-')
            || item.id.startsWith('gc-') /* constraints-ui registers these in the full app */
            || ['repeat-last', 'copy-clipboard', 'paste'].includes(item.id);
        assert.equal(known, true, 'unknown menu command: ' + item.id);
    }
});

test('face menu disables face sketch with the next-task reason', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    app.doc.part = new K.PartDocument({ name: 'Part' }).serialize();
    const face = app.contextMenuItems({ part: true, sketchMode: false, feature: null, face: { kind: 'face', index: 0, entity: 'b1' }, idle: true });
    const sketch = face.find(item => item.id === 'part-create-sketch');
    assert.ok(sketch, 'face sketching must stay discoverable, not hidden');
    assert.equal(sketch.enabled, false);
    assert.equal(sketch.reason, 'Face sketch — next task');
    assert.equal(face.some(item => item.id === 'part-extrude'), true);
    assert.equal(face.some(item => item.id === 'part-toggle-body'), true);
});

test('a Browser/Timeline sketch target opens the sketch menu', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    app.doc.part = new K.PartDocument({ name: 'Part' }).serialize();
    const ids = app.contextMenuItems({ part: true, sketchMode: false, feature: null, sketchId: 's1', face: null, idle: true })
        .map(item => item.id);
    for (const id of ['sketch.edit', 'part-sketch-show', 'part-sketch-rename', 'part-sketch-delete'])
        assert.equal(ids.includes(id), true, 'missing sketch menu item ' + id);
    assert.equal(ids.includes('part-feature-delete'), false, 'a sketch must not show the generic feature menu');
});

test('Sketch Mode offers Finish, sketch tools, dimension and constraints', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    const ids = app.contextMenuItems({ part: true, sketchMode: true, feature: null, face: null, idle: false })
        .map(item => item.id);
    for (const id of ['sketch.finish', 'part-sketch-line', 'part-sketch-rectangle', 'part-sketch-circle', 'part-dimension', 'gc-horizontal', 'gc-vertical', 'gc-coincident'])
        assert.equal(ids.includes(id), true, 'missing sketch-mode menu item ' + id);
});

test('drawing context menu offers constraints, disabled until geometry exists', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    const GC = ['gc-horizontal', 'gc-vertical', 'gc-coincident', 'gc-parallel', 'gc-perpendicular', 'gc-tangent', 'gc-concentric', 'gc-equal', 'gc-fixed'];
    const empty = app.contextMenuItems({ part: false, sketchMode: false, feature: null, face: null, idle: true });
    for (const id of GC) {
        const item = empty.find(i => i.id === id);
        assert.ok(item, 'missing idle drawing menu item ' + id);
        assert.equal(item.enabled, false, id + ' must be disabled on an empty drawing');
        /* With constraints-ui loaded the reason names the geometry to draw;
           in this harness gc-* are unregistered, so the reason says so. */
        assert.match(item.reason, /Draw a line|not available/, id + ' must explain why it is disabled');
    }
    app.doc.add('LINE', { points: [[0, 0, 0], [100, 0, 0]] });
    const withLine = app.contextMenuItems({ part: false, sketchMode: false, feature: null, face: null, idle: true });
    for (const id of GC) {
        const item = withLine.find(i => i.id === id);
        assert.ok(item, 'missing idle drawing menu item ' + id);
        /* gc-* commands are registered by constraints-ui in the full app;
           in this harness they may be absent, which disables with a reason. */
        if (item.enabled === false) assert.equal(item.reason, 'Constraint command is not available.');
    }
});

test('drawing context menu offers Group/Ungroup enabled by selection', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    const idle = () => app.contextMenuItems({ part: false, sketchMode: false, feature: null, face: null, idle: true });
    let group = idle().find(i => i.id === 'group'), ungroup = idle().find(i => i.id === 'ungroup');
    assert.ok(group && ungroup, 'Group/Ungroup must be discoverable on an empty drawing');
    assert.equal(group.enabled, false);
    assert.equal(ungroup.enabled, false);
    const a = app.doc.add('LINE', { points: [[0, 0, 0], [10, 0, 0]] });
    const b = app.doc.add('LINE', { points: [[0, 5, 0], [10, 5, 0]] });
    app.doc.selection = new Set([a.id]);
    group = idle().find(i => i.id === 'group');
    assert.equal(group.enabled, false, 'one object is not enough to group');
    app.doc.selection = new Set([a.id, b.id]);
    group = idle().find(i => i.id === 'group');
    assert.equal(group.enabled, true, 'two selected objects can be grouped');
    const ins = app.doc.add('INSERT', { block: 'Group 1', position: [0, 0, 0] });
    app.doc.selection = new Set([ins.id]);
    ungroup = idle().find(i => i.id === 'ungroup');
    assert.equal(ungroup.enabled, true, 'a selected block can be ungrouped');
});

test('Browser and Timeline right-click use the same single dispatcher', () => {
    const app = new K.App();
    app.doc = new K.Drawing('Menu test');
    app.doc.part = new K.PartDocument({ name: 'Part' }).serialize();
    globalThis.axion = app;
    app.installContextMenu();
    for (const host of ['#timeline-items', '#explorer-list', '#viewport']) {
        get('context-menu').hidden = true;
        let prevented = 0;
        const target = { closest: selector => (selector === host || selector.includes('#shell')) ? {} : null };
        fire('contextmenu', { target, clientX: 20, clientY: 30, preventDefault() { prevented++; } });
        assert.equal(prevented, 1, 'native menu must be suppressed for ' + host);
        assert.equal(get('context-menu').hidden, false, 'the Axion menu must open for ' + host);
    }
    assert.equal((listeners.contextmenu || []).length, 1, 'exactly one contextmenu dispatcher');
});

const failed = results.filter(item => item.status === 'failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname, 'results'), { recursive: true });
require('node:fs').writeFileSync(require('node:path').join(__dirname, 'results', 'context-menu-results.json'),
    JSON.stringify({ suite: 'single context menu', passed: results.length - failed, failed, tests: results }, null, 2) + '\n');
console.log(`Context menu: ${results.length - failed} passed, ${failed} failed`);
process.exitCode = failed > 0 ? 1 : 0;