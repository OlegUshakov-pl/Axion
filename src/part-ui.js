/* Kestrel CAD — Fusion-style parametric part commands.
   Reuses the existing modal/docked panel, ribbon, viewport preview and native body path. */
(function (root) {
    'use strict';
    const K = root.Kestrel, U = K.UI, { M } = K.Math, esc = U.escape;
    const commands = [
        ['part-new', 'New part', 'PARTNEW', 'Start a parametric part document', 'solid'],
        ['part-sketch', 'New sketch', 'PARTSKETCH', 'Create a sketch on a plane or face', 'sketch'],
        ['part-extrude', 'Extrude', 'PARTEXT', 'Extrude a sketch profile into a native feature', 'extrude'],
        ['part-revolve', 'Revolve', 'PARTREV', 'Revolve a sketch profile into a native feature', 'revolve'],
        ['part-hole', 'Hole', 'PARTHOLE', 'Place simple, counterbored or countersunk holes', 'circle'],
        ['part-fillet', 'Part fillet', 'PARTFILLET', 'Round selected edges of a part body', 'fillet'],
        ['part-chamfer', 'Part chamfer', 'PARTCHAMFER', 'Bevel selected edges of a part body', 'chamfer'],
        ['part-shell', 'Shell', 'PARTSHELL', 'Hollow a part body by removing faces', 'box'],
        ['part-pattern', 'Pattern', 'PARTPATTERN', 'Rectangular or circular feature/body pattern', 'array'],
        ['part-mirror', 'Mirror', 'PARTMIRROR', 'Mirror a part body about a plane', 'mirror'],
        ['part-workplane', 'Work plane', 'PARTWORKPLANE', 'Store a reusable construction plane', 'surface'],
        ['part-workaxis', 'Work axis', 'PARTWORKAXIS', 'Store a reusable construction axis', 'centerline'],
        ['part-rebuild', 'Rebuild part', 'PARTREBUILD', 'Rebuild all features through the local kernel', 'speed'],
        ['part-parameters', 'Parameters', 'PARTPARAMS', 'Edit part parameters and expressions', 'units']
    ];
    for (const [id, label, alias, description, icon] of commands)
        if (!U.commands.some(c => c.id === id)) U.commands.push({ id, label, alias, description, icon });

    const FIELDS = {
        'part-extrude': [['profile', 'Profile index', 'number', '0'], ['distance', 'Distance', 'number', '10'],
            ['operation', 'Operation', 'select', 'new,join,cut,intersect']],
        'part-revolve': [['profile', 'Profile index', 'number', '0'], ['angle', 'Sweep degrees', 'number', '360'],
            ['operation', 'Operation', 'select', 'new,join,cut,intersect']],
        'part-hole': [['points', 'Hole centers XYZ (semicolon separated)', 'text', '30,20,10'],
            ['diameter', 'Hole diameter', 'number', '8'], ['depth', 'Depth', 'number', '10'],
            ['type', 'Hole type', 'select', 'simple,counterbore,countersink'],
            ['headDiameter', 'Head diameter', 'number', '16'], ['headDepth', 'Head depth', 'number', '2']],
        'part-fillet': [['radius', 'Fillet radius', 'number', '2'], ['edges', 'Edge ids or indices', 'text', '']],
        'part-chamfer': [['distance', 'Chamfer distance', 'number', '2'], ['edges', 'Edge ids or indices', 'text', '']],
        'part-shell': [['thickness', 'Thickness (negative = inward)', 'number', '-2'], ['faces', 'Face ids or indices', 'text', '']],
        'part-pattern': [['type', 'Pattern type', 'select', 'rectangular,circular'], ['countX', 'Columns / instances', 'number', '2'],
            ['countY', 'Rows', 'number', '1'], ['spacingX', 'Spacing X', 'number', '70'],
            ['spacingY', 'Spacing Y', 'number', '50'], ['operation', 'Operation', 'select', 'new,join,cut']],
        'part-mirror': [['plane', 'Mirror plane', 'text', 'YZ'], ['origin', 'Plane origin XYZ', 'text', '0,0,0'],
            ['operation', 'Operation', 'select', 'new,join,cut']],
        'part-workplane': [['x', 'Origin X', 'number', '0'], ['y', 'Origin Y', 'number', '0'], ['z', 'Origin Z', 'number', '10']]
    };
    const LABELS = { 'part-extrude': 'Extrude', 'part-revolve': 'Revolve', 'part-hole': 'Hole',
        'part-fillet': 'Fillet', 'part-chamfer': 'Chamfer', 'part-shell': 'Shell',
        'part-pattern': 'Pattern', 'part-mirror': 'Mirror', 'part-workplane': 'Work plane' };
    const xyz = s => String(s || '').split(',').map(v => Number(v.trim()));

    K.installPartUI = function (App) {
        const proto = App.prototype;
        proto.ensurePart = function () {
            if (this.partDoc !== this.doc || !this.part) {
                if (!this.doc.part) this.doc.part = new K.PartDocument({ name: this.doc.name }).serialize();
                this.part = new K.PartDocument(this.doc.part);
                this.partDoc = this.doc;
                this.partBodyIds = [];
            }
            return this.part;
        };
        proto.partBodies = function () { return (this.part && this.part.result && this.part.result.bodies) || []; };
        proto.partBodyIdsFromResult = function () { return (this.part && this.part.result && this.part.result.features) || []; };
        proto.partSelectionSketch = function (part) {
            const selected = this.doc.selected(true).filter(e => ['LINE', 'POLYLINE', 'CIRCLE', 'ARC'].includes(e.type) && !e.solid);
            if (!selected.length) return '';
            const ucs = K.Production.ensure(this.doc).ucs, plane = { type: 'workplane',
                origin: K.clone(ucs.origin), x: K.clone(ucs.x), y: K.clone(ucs.y) };
            const scratch = new K.PartDocument(part.serialize());
            const id = scratch.addSketch(plane, 'Selected profile');
            for (const e of selected) {
                const entity = { type: e.type, id: e.id };
                for (const key of ['points', 'center', 'radius', 'startAngle', 'endAngle', 'axisX', 'axisY', 'bulges', 'closed'])
                    if (e[key] !== undefined) entity[key] = K.clone(e[key]);
                scratch.addSketchEntity(id, entity, e.id);
            }
            part.sketches = scratch.sketches;
            return id;
        };
        proto.partRebuild = async function (previewOnly = false, sourcePart = null) {
            const part = sourcePart || this.ensurePart();
            this.part = part; this.partDoc = this.doc;
            const doc = this.doc;
            const request = { part: part.serialize(), tolerance: previewOnly ? 0.3 : 0.1 };
            const sendFetch = root.fetch ? root.fetch.bind(root) : fetch;
            const result = await new Promise((resolve, reject) => {
                const send = () => sendFetch('/api/part/rebuild', { method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'X-Kestrel-Client': '1' },
                    body: JSON.stringify(request) }).then(response => {
                    if (response.status === 429) return new Promise(done => setTimeout(done, 120)).then(send);
                    if (!response.ok) throw Error('Local part rebuild failed (' + response.status + ').');
                    return response.json();
                }).then(data => {
                    if (data.error || !data.result) throw Error(data.error || 'Invalid rebuild response.');
                    resolve(data.result);
                });
                send().catch(reject);
            });
            part.result = result;
            if (previewOnly) {
                this.commandPreview = result.bodies.map(body => ({ ...K.Kernel.body(body), layer: doc.currentLayer }));
                this.invalidate();
                return result;
            }
            doc.transaction('Rebuild part', () => {
                if (this.partBodyIds && this.partBodyIds.length) doc.remove([...this.partBodyIds]);
                this.partBodyIds = result.bodies.map(body => doc.add({ ...K.Kernel.body(body), layer: doc.currentLayer }).id);
                doc.part = part.serialize();
            });
            this.workspace = '3d'; this.renderer.style = 'shaded-edges';
            this.setRibbon('PART'); this.fit(false); this.refresh();
            const failed = result.features.filter(item => item.status === 'error');
            if (failed.length) this.log('Part rebuild', failed.map(item => item.name + ': ' + item.error).join(' · '), 'error');
            else this.log('Part rebuild', result.bodies.length + ' native body(ies), ' + result.features.length + ' feature(s).');
            return result;
        };
        proto.partFields = function (kind, params, part) {
            const definitions = FIELDS[kind] || [];
            const select = (name, value, choices) => `<select name="${name}">${choices.split(',').map(option => `<option value="${esc(option)}" ${option === String(value) ? 'selected' : ''}>${esc(option)}</option>`).join('')}</select>`;
            const sketch = part.sketches.length ? `<div class="form-field"><label>Sketch</label><select name="sketch">${part.sketches.map(s => `<option value="${esc(s.id)}" ${s.id === params.sketch ? 'selected' : ''}>${esc(s.name || s.id)}</option>`).join('')}</select></div>` : '';
            const source = this.partBodies().length ? `<div class="form-field"><label>Source body</label><select name="source">${this.partBodies().map(b => `<option value="${esc(b.name)}" ${b.name === params.source ? 'selected' : ''}>${esc(b.name)}</option>`).join('')}</select></div>` : '';
            const fields = definitions.map(([name, label, type, fallback]) => {
                const value = params[name] === undefined ? fallback : params[name];
                if (type === 'select') return `<div class="form-field"><label>${esc(label)}</label>${select(name, value, fallback)}</div>`;
                return this.field(name, label, value, type);
            }).join('');
            return { html: (sketch || source) + fields, selected: !!sketch };
        };
        proto.readPartFields = function (kind, form, part) {
            const params = {};
            const sketch = form.sketch;
            if (sketch && part.sketches.some(s => s.id === sketch &&
                (kind !== 'part-hole' || s.entities.some(e => e.type === 'POINT')))) params.sketch = sketch;
            if (kind === 'part-hole' && !params.sketch) {
                params.points = String(form.points || '30,20,10').split(';').map(token => xyz(token)).filter(p => p.length === 3);
            }
            const source = form.source;
            if (source) params.source = source;
            for (const [name, , type, fallback] of FIELDS[kind] || []) {
                const value = form[name];
                if (name === 'points') params.points = String(value || '30,20,10').split(';').map(token => xyz(token)).filter(p => p.length === 3);
                else if (type === 'number') params[name] = value === '' || value == null ? Number(fallback) : Number(value);
                else if (name === 'edges' || name === 'faces') {
                    const result = part.result;
                    const rows = name === 'edges' ? (result && result.bodies[0] && result.bodies[0].edges) || [] : (result && result.bodies[0] && result.bodies[0].faces) || [];
                    params[name] = String(value || '').split(',').map(token => token.trim()).filter(Boolean).map(token => {
                        const found = rows.find(row => row.id === token);
                        return found ? { id: found.id, fingerprint: found.fingerprint } : Number(token);
                    }).filter(item => typeof item === 'number' ? Number.isFinite(item) : true);
                } else if (name === 'origin' || name === 'plane') params[name] = type === 'text' && name === 'origin' ? xyz(value) : value;
                else params[name] = value;
            }
            if (kind === 'part-extrude' || kind === 'part-revolve') params.vector = [0, 0, Number(form.distance || 10)];
            if (kind === 'part-workplane') {
                params.origin = [Number(form.x || 0), Number(form.y || 0), Number(form.z || 10)];
                params.x = [1, 0, 0]; params.y = [0, 1, 0];
                delete params.z;
            }
            return params;
        };
        proto.attachPartPanel = function (kind, part, debounce = 180) {
            const panel = document.querySelector('#command-panel');
            if (!panel) return;
            document.querySelector('#modal').classList.add('docked');
            panel.hidden = false;
            panel.innerHTML = `<div class="command-panel-head"><strong>${esc(LABELS[kind] || 'Part feature')}</strong><button data-command-panel-close title="Hide parameters" aria-label="Hide parameters">×</button></div><div class="command-panel-body">${panel.dataset.fields || ''}</div><label class="cp-check"><input type="checkbox" name="cp-live" checked>Live preview in viewport</label><button class="button primary" data-command-panel-apply>Apply feature</button>`;
            panel.dataset.fields = '';
            const form = document.querySelector('#modal-form');
            let timer = null, pending = null;
            const preview = () => {
                const values = Object.fromEntries(new FormData(form));
                const params = this.readPartFields(kind, values, part);
                const scratch = new K.PartDocument(part.serialize());
                if (pending) scratch.update(pending, { params });
                else scratch.add(kind.replace('part-', ''), params, LABELS[kind]);
                scratch.request({ tolerance: 0.3 }).then(result => {
                    this.commandPreview = result.bodies.map(body => ({ ...K.Kernel.body(body), layer: this.doc.currentLayer }));
                    this.invalidate();
                }).catch(() => { this.commandPreview = null; this.invalidate(); });
            };
            const schedule = () => {
                const live = panel.querySelector('[name="cp-live"]');
                if (!live || !live.checked) { this.commandPreview = null; this.invalidate(); return; }
                clearTimeout(timer);
                timer = setTimeout(preview, debounce);
            };
            panel.querySelectorAll('input,select').forEach(input => { input.addEventListener('input', schedule); input.addEventListener('change', schedule); });
            panel.querySelector('[data-command-panel-close]').onclick = () => { clearTimeout(timer); panel.hidden = true; this.commandPreview = null; this.invalidate(); };
            panel.querySelector('[data-command-panel-apply]').onclick = () => { clearTimeout(timer); form.requestSubmit(); };
            schedule();
        };
        proto.partFeaturePanel = function (kind, editId = null) {
            const part = this.ensurePart();
            const feature = editId ? part.feature(editId) : null;
            const params = feature ? K.clone(feature.params || {}) : {};
            if (!editId && !params.sketch && !params.source) {
                const fromSelection = this.partSelectionSketch(part);
                if (fromSelection) params.sketch = fromSelection;
            }
            const fields = this.partFields(kind, params, part);
            const panel = document.querySelector('#command-panel');
            if (panel) panel.dataset.fields = fields.html;
            this.dialog({ title: (editId ? 'Edit ' : 'Create ') + (LABELS[kind] || 'part feature'),
                html: fields.html, submit: editId ? 'Update feature' : 'Create feature', nonModal: true,
                onOpen: () => { const target = document.querySelector('#command-panel'); if (target) target.dataset.fields = fields.html; this.attachPartPanel(kind, part); },
                onSubmit: async form => {
                    const next = this.readPartFields(kind, form, part);
                    if (editId) part.update(editId, { params: next });
                    else part.add(kind.replace('part-', ''), next, LABELS[kind]);
                    await this.partRebuild(false, part);
                }
            });
        };
        proto.partParameterDialog = function () {
            const part = this.ensurePart();
            const rows = part.parameters.map(p => `<div class="form-field"><label>${esc(p.name)}</label><input name="${esc(p.name)}" value="${esc(p.expression)}"></div>`).join('');
            this.dialog({ title: 'Part parameters', html: rows || '<p>No parameters yet. Dimension a sketch to create one.</p>',
                submit: 'Apply parameters', onSubmit: async form => {
                    for (const [name, expression] of Object.entries(form)) part.setParameter(name, expression);
                    await this.partRebuild(false, part);
                }});
        };
        const run = proto.run;
        proto.run = async function (id, ...args) {
            if (!commands.some(c => c[0] === id)) return run.call(this, id, ...args);
            this.cancel(false);
            if (id === 'part-new') {
                this.doc.part = new K.PartDocument({ name: this.doc.name }).serialize();
                this.part = null; this.partDoc = null; this.partBodyIds = [];
                this.ensurePart(); await this.partRebuild(); this.toast('Parametric part started.'); return;
            }
            if (id === 'part-rebuild') { await this.partRebuild(); return; }
            if (id === 'part-parameters') { this.partParameterDialog(); return; }
            if (id === 'part-sketch') {
                const part = this.ensurePart();
                const plane = K.Production.ensure(this.doc).ucs;
                part.addSketch({ type: 'workplane', origin: K.clone(plane.origin), x: K.clone(plane.x), y: K.clone(plane.y) }, 'Sketch');
                this.doc.part = part.serialize();
                this.toast('Sketch created. Draw closed profiles, select them, then extrude.'); return;
            }
            if (FIELDS[id]) { this.partFeaturePanel(id); return; }
        };
    };
})(typeof window !== 'undefined' ? window : globalThis);
