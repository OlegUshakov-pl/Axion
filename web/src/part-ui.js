/* Axion — Fusion-style parametric part commands.
   Reuses the existing modal/docked panel, ribbon, viewport preview and native body path. */
(function (root) {
    'use strict';
    const K = root.Axion, U = K.UI, { M } = K.Math, esc = U.escape;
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
        ['part-sweep', 'Sweep', 'PARTSWEEP', 'Sweep a closed profile along a path sketch', 'section'],
        ['part-loft', 'Loft', 'PARTLOFT', 'Loft through ordered sketch profiles', 'extrude'],
        ['part-workplane', 'Work plane', 'PARTWORKPLANE', 'Store a reusable construction plane', 'surface'],
        ['part-workaxis', 'Work axis', 'PARTWORKAXIS', 'Store a reusable construction axis', 'centerline'],
        ['part-rebuild', 'Rebuild part', 'PARTREBUILD', 'Rebuild all features through the local kernel', 'speed'],
        ['part-parameters', 'Parameters', 'PARTPARAMS', 'Edit part parameters and expressions', 'units'],
        ['part-undo', 'Undo feature', 'PARTUNDO', 'Undo the last feature-list edit', 'undo'],
        ['part-redo', 'Redo feature', 'PARTREDO', 'Redo the last feature-list edit', 'redo'],
        ['part-select-body', 'Body filter', 'PARTSELBODY', 'Select only whole bodies', 'solid'],
        ['part-select-face', 'Face filter', 'PARTSELFACE', 'Select individual model faces', 'surface'],
        ['part-select-edge', 'Edge filter', 'PARTSELEDGE', 'Select individual model edges', 'wireframe'],
        ['part-select-vertex', 'Vertex filter', 'PARTSELVERTEX', 'Select individual vertices', 'point']
    ];
    for (const [id, label, alias, description, icon] of commands)
        if (!U.commands.some(c => c.id === id)) U.commands.push({ id, label, alias, description, icon });

    const FIELDS = {
        'part-extrude': [['profile', 'Profile index', 'number', '0'], ['distance', 'Distance', 'number', '10'],
            ['operation', 'Operation', 'select', 'new,join,cut,intersect'],
            /* TASK-3 Phase 4: direction + second distance + taper + extent */
            ['direction', 'Direction', 'select', 'one,both,symmetric,two-distances'], ['distance2', 'Second distance', 'number', '10'],
            ['taper', 'Taper degrees', 'number', '0'], ['extent', 'Extents', 'select', 'distance,to-next,through-all'], /* Task 4 */ ['toPlane', 'To Plane', 'text', '']],
        'part-revolve': [['profile', 'Profile index', 'number', '0'], ['angle', 'Sweep degrees', 'number', '360'],
            ['operation', 'Operation', 'select', 'new,join,cut,intersect']],
        'part-hole': [['points', 'Hole centers XYZ (semicolon separated)', 'text', '30,20,10'],
            ['diameter', 'Hole diameter', 'number', '8'], ['depth', 'Depth', 'number', '10'],
            ['type', 'Hole type', 'select', 'simple,counterbore,countersink'],
            ['headDiameter', 'Head diameter', 'number', '16'], ['headDepth', 'Head depth', 'number', '2']],
        'part-fillet': [['radius', 'Fillet radius', 'number', '2'], ['edges', 'Edge ids or indices', 'text', '']],
        'part-chamfer': [['distance', 'Chamfer distance', 'number', '2'], ['edges', 'Edge ids or indices', 'text', '']],
        'part-shell': [['thickness', 'Thickness (negative = inward)', 'number', '-2'], ['faces', 'Face ids or indices', 'text', '']],
        'part-sweep': [['profile', 'Profile index', 'number', '0'], ['pathSketch', 'Path sketch', 'text', ''],
            ['operation', 'Operation', 'select', 'new,join,cut,intersect']],
        'part-loft': [['profile', 'First profile index', 'number', '0'], ['sections', 'Ordered sketches CSV', 'text', ''],
            ['closed', 'Solid loft', 'select', 'true,false'], ['ruled', 'Ruled', 'select', 'false,true'],
            ['operation', 'Operation', 'select', 'new,join,cut,intersect']],
        'part-pattern': [['type', 'Pattern type', 'select', 'rectangular,circular'], ['countX', 'Columns / instances', 'number', '2'],
            ['countY', 'Rows', 'number', '1'], ['spacingX', 'Spacing X', 'number', '70'],
            ['spacingY', 'Spacing Y', 'number', '50'], ['operation', 'Operation', 'select', 'new,join,cut']],
        'part-mirror': [['plane', 'Mirror plane', 'text', 'YZ'], ['origin', 'Plane origin XYZ', 'text', '0,0,0'],
            ['operation', 'Operation', 'select', 'new,join,cut']],
        'part-workplane': [['x', 'Origin X', 'number', '0'], ['y', 'Origin Y', 'number', '0'], ['z', 'Origin Z', 'number', '10']]
    };
    const LABELS = { 'part-extrude': 'Extrude', 'part-revolve': 'Revolve', 'part-hole': 'Hole',
        'part-fillet': 'Fillet', 'part-chamfer': 'Chamfer', 'part-shell': 'Shell',
        'part-pattern': 'Pattern', 'part-mirror': 'Mirror', 'part-workplane': 'Work plane', 'part-sweep': 'Sweep', 'part-loft': 'Loft' };
    /* Profile-based features need a sketch; fillet/chamfer/shell/pattern/mirror
       operate on picked sub-entities and must not inherit a scratch sketch. */
    const SKETCH_DEPENDENT = new Set(['part-extrude', 'part-revolve', 'part-hole', 'part-sweep', 'part-loft']);
    const xyz = s => String(s || '').split(',').map(v => Number(v.trim()));

    K.installPartUI = function (App) {
        const proto = App.prototype;
        const baseTimeline = proto.refreshTimeline, baseEntities = proto.timelineEntities;
        const baseDouble = proto.timelineDoubleClick, baseTree = proto.renderBrowserTree, baseClick = proto.timelineClick;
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
                    headers: { 'Content-Type': 'application/json', 'X-Axion-Client': '1' },
                    body: JSON.stringify(request) }).then(response => {
                    if (response.status === 429) return new Promise(done => setTimeout(done, 120)).then(send);
                    if (!response.ok) throw Error('Local part rebuild failed (' + response.status + ').');
                    return response.json();
                }).then(data => {
                    if (data.error || !data.result) throw Error(data.error || 'Invalid rebuild response.');
                    resolve(data.result);
                });
                send().catch(e => reject(Error('kernel unavailable: creating solids needs the native OpenCascade kernel; run python3 tools/serve.py (install requirements-kernel.txt). Sketching, planes and constraints work offline; saved bodies remain viewable. ' + (e && e.message ? e.message : ''))));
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
                /* Task 2 — auto-hide Origin planes once the first solid exists; Show restores. */
                if (part.origin && result.bodies && result.bodies.length && part.origin.visible && part.origin.visible.planes && !part.origin.originAutohidden) {
                    part.origin.visible.planes = false; part.origin.originAutohidden = true;
                    if (this.part === part) this.part = part; doc.part = part.serialize();
                }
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
            const sketch = (SKETCH_DEPENDENT.has(kind) && part.sketches.length) ? `<div class="form-field"><label>Sketch</label><select name="sketch">${part.sketches.map(s => `<option value="${esc(s.id)}" ${s.id === params.sketch ? 'selected' : ''}>${esc(s.name || s.id)}</option>`).join('')}</select></div>` : '';
            const source = this.partBodies().length ? `<div class="form-field"><label>Source body</label><select name="source">${this.partBodies().map(b => `<option value="${esc(b.name)}" ${b.name === params.source ? 'selected' : ''}>${esc(b.name)}</option>`).join('')}</select></div>` : '';
            const fields = definitions.map(([name, label, type, fallback]) => {
                const value = params[name] === undefined ? fallback : params[name];
                if (type === 'select') return `<div class="form-field"><label>${esc(label)}</label>${select(name, value, fallback)}</div>`;
                return this.field(name, label, value, type === 'number' ? 'text' : type);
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
                else if (type === 'number') {
                    const raw = value === '' || value == null ? String(fallback) : String(value).trim();
                    const numeric = raw === '' ? Number(fallback) : Number(raw);
                    params[name] = raw !== '' && Number.isFinite(numeric) ? numeric : raw === '' ? Number(fallback) : raw;
                }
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
            if (kind === 'part-extrude' || kind === 'part-revolve') params.vector = [0, 0, params.distance === undefined ? (form.distance || 10) : params.distance];
            if (kind === 'part-workplane') {
                params.origin = [Number(form.x || 0), Number(form.y || 0), Number(form.z || 10)];
                params.x = [1, 0, 0]; params.y = [0, 1, 0];
                delete params.z;
            }
            const picked = root.axion?.partSelectedRef;
            if (picked && (kind === 'part-fillet' || kind === 'part-chamfer') && picked.kind === 'edge' && !params.edges?.length)
                params.edges = [picked.id ? { id: picked.id, fingerprint: picked.fingerprint } : picked.index];
            if (picked && kind === 'part-shell' && picked.kind === 'face' && !params.faces?.length)
                params.faces = [picked.id ? { id: picked.id, fingerprint: picked.fingerprint } : picked.index];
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
            let timer = null;
            /* Read the docked panel's own inputs, not the hidden modal form —
               the panel is the visible source of truth for the user. */
            const readPanelValues = () => {
                const values = {};
                panel.querySelectorAll('input,select').forEach(el => {
                    if (!el.name || el.name === 'cp-live') return;
                    if (el.type === 'checkbox') values[el.name] = el.checked ? 'true' : 'false';
                    else values[el.name] = el.value;
                });
                return values;
            };
            const syncModalForm = () => {
                if (!form) return;
                const values = readPanelValues();
                form.querySelectorAll('input,select').forEach(el => {
                    if (!el.name || !(el.name in values)) return;
                    if (el.type === 'checkbox') el.checked = values[el.name] === 'true';
                    else el.value = values[el.name];
                });
            };
            const preview = () => {
                const values = readPanelValues();
                const params = this.readPartFields(kind, values, part);
                const scratch = new K.PartDocument(part.serialize());
                scratch.add(kind.replace('part-', ''), params, LABELS[kind]);
                scratch.request({ tolerance: 0.3 }).then(result => {
                    this.commandPreview = result.bodies.map(body => ({ ...K.Kernel.body(body), layer: this.doc.currentLayer }));
                    this.invalidate();
                }).catch(error => {
                    this.commandPreview = null;
                    this.invalidate();
                    const message = error && error.message ? error.message : String(error);
                    this.log?.(LABELS[kind] || 'Preview', 'Preview failed: ' + message);
                });
            };
            const schedule = () => {
                const live = panel.querySelector('[name="cp-live"]');
                if (!live || !live.checked) { this.commandPreview = null; this.invalidate(); return; }
                clearTimeout(timer);
                timer = setTimeout(preview, debounce);
            };
            panel.querySelectorAll('input,select').forEach(input => { input.addEventListener('input', schedule); input.addEventListener('change', schedule); });
            panel.querySelector('[data-command-panel-close]').onclick = () => { clearTimeout(timer); panel.hidden = true; this.commandPreview = null; this.invalidate(); };
            panel.querySelector('[data-command-panel-apply]').onclick = () => { clearTimeout(timer); syncModalForm(); form.requestSubmit(); };
            schedule();
        };
        proto.partFeaturePanel = function (kind, editId = null) {
            const part = this.ensurePart();
            const feature = editId ? part.feature(editId) : null;
            const params = feature ? K.clone(feature.params || {}) : {};
            if (SKETCH_DEPENDENT.has(kind) && !editId && !params.sketch && !params.source) {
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
                    this.partSnapshot();
                    if (editId) part.update(editId, { params: next });
                    else part.add(kind.replace('part-', ''), next, LABELS[kind]);
                    await this.partRebuild(false, part);
                }
            });
        };
        proto.partParameterDialog = function () {
            const part = this.ensurePart();
            const rows = part.parametersView();
            const values = part.scope();
            const body = rows.length ? `<table class="report-table"><thead><tr><th>Name</th><th>Value</th><th>Expression</th><th>Unit</th><th>Comment</th><th>Rename</th><th>Delete</th></tr></thead><tbody>${rows.map((row, index) => `<tr>
                <td>${esc(row.name)}${row.kind === 'model' ? '<small> model · dN</small>' : ''}</td>
                <td>${esc(values[row.name] == null ? '-' : Number(values[row.name]).toPrecision(8))}</td>
                <td><input name="expression${index}" value="${esc(row.expression)}" maxlength="512" aria-label="Expression for ${esc(row.name)}"></td>
                <td><input name="unit${index}" value="${esc(row.unit || '')}" maxlength="16" aria-label="Unit for ${esc(row.name)}"></td>
                <td><input name="comment${index}" value="${esc(row.comment || '')}" maxlength="80" aria-label="Comment for ${esc(row.name)}"></td>
                <td><input name="rename${index}" placeholder="${esc(row.name)}" maxlength="48" aria-label="Rename ${esc(row.name)}"></td>
                <td><input type="checkbox" name="delete${index}" aria-label="Delete ${esc(row.name)}"></td></tr>`).join('')}</tbody></table>` : '<p>No parameters yet. Dimension a sketch or add one below.</p>';
            const add = `<div class="form-grid"><div class="form-field"><label>New name</label><input name="newName" maxlength="48"></div><div class="form-field"><label>Expression</label><input name="newExpression" value="1" maxlength="512"></div><div class="form-field"><label>Unit</label><input name="newUnit" maxlength="16"></div><div class="form-field"><label>Comment</label><input name="newComment" maxlength="80"></div></div>`;
            this.dialog({ title: 'Part parameters', wide: true, html: body + add,
                submit: 'Apply and rebuild', onSubmit: async form => {
                    this.partSnapshot();
                    try {
                        rows.forEach((row, index) => {
                            if (form['delete' + index]) { part.removeParameter(row.name); return; }
                            const rename = String(form['rename' + index] || '').trim();
                            if (rename && rename !== row.name) part.renameParameter(row.name, rename);
                            part.editParameter(rename && rename !== row.name ? rename : row.name,
                                form['expression' + index], form['unit' + index] || '', form['comment' + index] || '');
                        });
                        const name = String(form.newName || '').trim();
                        if (name) part.editParameter(name,
                            form.newExpression === undefined || form.newExpression === '' ? '1' : String(form.newExpression).trim(),
                            form.newUnit || '', form.newComment || '');
                        this.doc.part = part.serialize();
                        await this.partRebuild(false, part);
                    } catch (error) {
                        this.toast('Parameters not applied: ' + error.message + ' No changes were kept.');
                        throw error;
                    }
                }});
        };
        const FEATURE_KIND = { extrude: 'part-extrude', revolve: 'part-revolve', hole: 'part-hole',
            fillet: 'part-fillet', chamfer: 'part-chamfer', shell: 'part-shell', pattern: 'part-pattern',
            mirror: 'part-mirror', workplane: 'part-workplane', workaxis: 'part-workplane',
            sweep: 'part-sweep', loft: 'part-loft', sketch: 'sketch.edit' };
        proto.partSnapshot = function () {
            const part = this.ensurePart();
            this.partHistory ||= { undo: [], redo: [] };
            this.partHistory.undo.push(part.serialize());
            if (this.partHistory.undo.length > 32) this.partHistory.undo.shift();
            this.partHistory.redo.length = 0;
        };
        proto.partRestore = async function (data) {
            this.part = new K.PartDocument(data);
            this.partDoc = this.doc;
            await this.partRebuild();
        };
        proto.partUndo = async function () {
            this.partHistory ||= { undo: [], redo: [] };
            const previous = this.partHistory.undo.pop();
            if (!previous) return this.toast('No earlier part state.');
            this.partHistory.redo.push(this.ensurePart().serialize());
            await this.partRestore(previous);
        };
        proto.partRedo = async function () {
            this.partHistory ||= { undo: [], redo: [] };
            const next = this.partHistory.redo.pop();
            if (!next) return this.toast('No later part state.');
            this.partHistory.undo.push(this.ensurePart().serialize());
            await this.partRestore(next);
        };
        proto.refreshTimeline = function () {
            if (!this.doc || !this.doc.part) return baseTimeline.call(this);
            const part = this.ensurePart(), rows = part.features.map((feature, index) => {
                const report = (part.result?.features || []).find(item => item.id === feature.id) || {};
                const status = report.status || (feature.suppressed ? 'skipped' : 'built');
                const kind = FEATURE_KIND[feature.type];
                const actions = `<span class="timeline-part-actions"><button data-part-feature-action="edit" data-feature="${esc(feature.id)}" title="Edit feature">✎</button><button data-part-feature-action="rename" data-feature="${esc(feature.id)}" title="Rename feature">R</button><button data-part-feature-action="suppress" data-feature="${esc(feature.id)}" title="Suppress / enable">${feature.suppressed ? '▶' : '⊘'}</button><button data-part-feature-action="delete" data-feature="${esc(feature.id)}" title="Delete feature">×</button></span>`;
                return `${index ? '<span class="timeline-connector"></span>' : ''}<div class="timeline-item ${status}" draggable="true" data-timeline="${index}" data-feature="${esc(feature.id)}" data-label="${esc(feature.name || feature.id)}" title="${esc((report.error || feature.type) + ' — double-click to edit')}">${U.icon(kind ? U.get(kind).icon : 'history')}<span>${esc(feature.name || feature.id)}</span>${status === 'error' ? '<b class="timeline-error">!</b>' : ''}${actions}</div>`;
            });
            const marker = part.rollbackIndex == null ? '' : `${rows.length ? '<span class="timeline-connector"></span>' : ''}<div class="timeline-item rollback" draggable="true" data-rollback="marker" title="Drag to change the end of part — features below are not built">${U.icon('finish')}<span>End of part</span></div>`;
            const host = document.querySelector('#timeline-items');
            if (!host) return;
            const items = rows.slice(0, part.rollbackIndex == null ? rows.length : part.rollbackIndex);
            const rest = rows.slice(items.length);
            host.innerHTML = `<div class="timeline-item start" data-timeline="-1">${U.icon('solid')}<span>Part</span></div>${items.join('')}${marker}${rest.join('')}`;
            const hint = document.querySelector('#timeline-hint');
            if (hint) hint.textContent = 'Click to select · drag to reorder or move End of part · ✎ edit · R rename · ⊘ suppress · × delete';
        };
        proto.timelineEntities = function (index) {
            if (this.doc?.part) return [...(this.partBodyIds || [])];
            return baseEntities.call(this, index);
        };
        proto.timelineClick = function (event) {
            if (this.doc?.part) {
                if (event.target.closest('[data-part-feature-action]')) return;
                const item = event.target.closest('[data-feature]');
                if (item) {
                    document.querySelectorAll('#timeline .timeline-item').forEach(row => row.classList.toggle('selected', row === item));
                    this.doc.selection = new Set(this.partBodyIds || []);
                    this.selectionChanged();
                    return;
                }
            }
            return baseClick.call(this, event);
        };
        proto.timelineDoubleClick = function (event) {
            const item = event.target.closest('[data-timeline]');
            if (!item || !this.doc?.part) return baseDouble.call(this, event);
            const feature = this.ensurePart().feature(item.dataset.feature);
            if (!feature) return;
            const kind = FEATURE_KIND[feature.type];
            if (feature.type === 'sketch') {
                const sketchId = (feature.params && (feature.params.sketch || feature.params.sketchId)) || feature.id;
                if (this.sketchMode) this.sketchMode().edit(sketchId);
                return;
            }
            if (kind && U.commands.some(command => command.id === kind)) this.partFeaturePanel(kind, feature.id);
        };
        proto.renderBrowserTree = function (query = '') {
            const html = baseTree.call(this, query);
            if (!this.doc?.part) return html;
            const part = this.ensurePart(), icon = U.icon, escHtml = esc;
            this.browserExpanded ||= new Set(['views', 'origin', 'bodies', 'sketches', 'components', 'constraints', 'part-bodies', 'part-sketches', 'part-planes', 'part-parameters']);
            const section = (id, label, count, children) => {
                const open = query || this.browserExpanded.has(id);
                return `<div class="browser-section ${open ? 'open' : ''}"><button class="browser-section-head" data-browser-toggle="${id}" aria-expanded="${!!open}">${icon(open ? 'chevron-down' : 'chevron-right')}<span>${label}</span>${count != null ? `<small>${count}</small>` : ''}</button><div class="browser-children" ${open ? '' : 'hidden'}>${children}</div></div>`;
            };
            const bodies = (part.result?.bodies || []).map((body, index) => {
                const id = this.partBodyIds?.[index] || '';
                const active = !!(id && this.doc.selection && this.doc.selection.has(id));
                return `<button class="browser-row browser-view ${active ? 'active' : ''}" data-part-body="${escHtml(id)}" title="Native part body">${icon('solid')}<span>${escHtml(body.name || 'Body ' + (index + 1))}</span></button>`;
            }).join('') || '<div class="empty-explorer">No rebuilt bodies.</div>';
            const sketches = part.sketches.map(sketch => `<button class="browser-row browser-view" data-sketch-edit="${escHtml(sketch.id)}" title="Edit sketch">${icon('sketch')}<span>${escHtml(sketch.name || sketch.id)}</span><small>${escHtml(sketch.plane?.type || 'plane')}</small></button>`).join('') || '<div class="empty-explorer">No sketches.</div>';
            const planes = part.features.filter(f => ['workplane', 'workaxis'].includes(f.type)).map(f => `<button class="browser-row browser-view" data-part-feature-action="edit" data-feature="${escHtml(f.id)}">${icon('surface')}<span>${escHtml(f.name || f.id)}</span></button>`).join('') || '<div class="empty-explorer">No work geometry.</div>';
            const featureRows = part.features.map(f => {
                const report = (part.result?.features || []).find(item => item.id === f.id) || {};
                return `<div class="browser-row browser-view" data-feature="${escHtml(f.id)}"><button class="browser-row-link" data-part-feature-action="edit" data-feature="${escHtml(f.id)}">${icon('history')}<span>${escHtml(f.name || f.id)}</span><small>${escHtml(report.status || (f.suppressed ? 'skipped' : f.type))}</small></button><button class="browser-row-action" data-part-feature-action="suppress" data-feature="${escHtml(f.id)}" title="Suppress / unsuppress">${f.suppressed ? '▶' : '⊘'}</button></div>`;
            }).join('') || '<div class="empty-explorer">No features.</div>';
            const parameters = part.parameters.map(p => `<button class="browser-row browser-view" data-action="part-parameters">${icon('units')}<span>${escHtml(p.name)}</span><small>${escHtml(p.expression)}</small></button>`).join('') || '<div class="empty-explorer">No parameters.</div>';
            const extra = section('part-bodies', 'Bodies', part.result?.bodies?.length || 0, bodies)
                + section('part-features', 'Features', part.features.length, featureRows)
                + section('part-sketches', 'Sketches', part.sketches.length, sketches)
                + section('part-planes', 'Work planes', planes ? part.features.filter(f => ['workplane', 'workaxis'].includes(f.type)).length : 0, planes)
                + section('part-parameters', 'Parameters', part.parameters.length, parameters);
            return html.replace(/<\/div>\s*$/, extra + '</div>');
        };
        let contextFeature = null;
        /* BUG-5a — part features are part of the single context-menu dispatcher
           (web/src/part-picking.js); no second menu is appended here. */
        if (typeof document !== 'undefined') document.addEventListener('click', event => {
            const bodyButton = event.target.closest('[data-part-body]');
            const app = root.axion;
            if (bodyButton && app?.doc?.part) {
                event.preventDefault();
                event.stopPropagation();
                const id = bodyButton.dataset.partBody;
                if (id && app.doc.byId?.has(id)) {
                    app.doc.selection = new Set([id]);
                    app.partSelectedRef = null;
                    app.selectionChanged?.();
                }
                return;
            }
            const button = event.target.closest('[data-part-feature-action]');
            if (!button || !app?.doc?.part) return;
            event.stopPropagation();
            const feature = button.dataset.feature, action = button.dataset.partFeatureAction;
            const part = app.ensurePart();
            if (action === 'edit') {
                const item = part.feature(feature);
                if (!item || !FEATURE_KIND[item.type]) return;
                app.partFeaturePanel(FEATURE_KIND[item.type], feature);
                return;
            }
            if (action === 'rename') {
                const item = part.feature(feature);
                if (!item) return;
                app.dialog({ title: 'Rename feature',
                    html: `<div class="form-grid"><div class="form-field full"><label>Name</label><input name="name" maxlength="80" required value="${esc(item.name || item.id)}"></div></div>`,
                    submit: 'Rename',
                    onSubmit: form => {
                        const name = String(form.name || '').trim();
                        if (!name) throw Error('A name is required.');
                        app.partSnapshot();
                        part.update(feature, { name });
                        app.doc.transaction('Rename feature', () => { app.doc.part = part.serialize(); app.part = part; });
                        app.refresh();
                    }
                });
                return;
            }
            app.partSnapshot();
            if (action === 'suppress') {
                const item = part.feature(feature);
                if (!item) return;
                part.update(feature, { suppressed: !item.suppressed });
            } else if (action === 'delete') part.remove(feature);
            else if (action === 'edit') {
                const item = part.feature(feature);
            }
            app.partRebuild().then(() => app.refresh());
        });
        let dragged = null, draggedRollback = false;
        if (typeof document !== 'undefined') document.addEventListener('dragstart', event => {
            const marker = event.target.closest('[data-rollback]');
            if (marker && root.axion?.doc?.part?.rollbackIndex != null) {
                draggedRollback = true; dragged = null; event.dataTransfer.effectAllowed = 'move'; return;
            }
            const item = event.target.closest('[data-feature]');
            if (item && root.axion?.doc?.part) { dragged = item.dataset.feature; draggedRollback = false; event.dataTransfer.effectAllowed = 'move'; }
        });
        if (typeof document !== 'undefined') document.addEventListener('dragover', event => {
            if ((dragged || draggedRollback) && event.target.closest('#timeline [data-feature]')) event.preventDefault();
        });
        if (typeof document !== 'undefined') document.addEventListener('drop', event => {
            const target = event.target.closest('#timeline [data-feature]');
            const app = root.axion;
            if (!app?.doc?.part || !target) return;
            const part = app.ensurePart(), index = part.features.findIndex(item => item.id === target.dataset.feature);
            if (index < 0) return;
            event.preventDefault();
            app.partSnapshot();
            if (draggedRollback) {
                part.setRollback(index + 1);
                draggedRollback = false;
            } else if (dragged) {
                try { part.move(dragged, index); } catch (error) { app.toast(error.message); return; }
                dragged = null;
            } else return;
            app.partRebuild().then(() => app.refresh());
        });

        const run = proto.run;
        K.Commands.register(async function (id, ...args) {
            if (['part-feature-edit', 'part-feature-suppress', 'part-feature-rollback', 'part-feature-delete'].includes(id)) {
                const item = document.querySelector('#timeline .timeline-item.selected');
                const featureId = this.contextFeature || contextFeature || item?.dataset?.feature;
                contextFeature = null; this.contextFeature = null;
                if (!featureId || !this.doc?.part) return;
                const part = this.ensurePart(), feature = part.feature(featureId);
                if (!feature) return;
                this.partSnapshot();
                if (id === 'part-feature-rollback') { part.setRollback(part.features.indexOf(feature) + 1); }
                else if (id === 'part-feature-suppress') { part.setSuppressed(featureId, !feature.suppressed); }
                else if (id === 'part-feature-delete') { part.remove(featureId); }
                else {
                    const kind = FEATURE_KIND[feature.type];
                    if (kind) return this.partFeaturePanel(kind, featureId);
                }
                return this.partRebuild().then(() => this.refresh());
            }
            if (!commands.some(c => c[0] === id)) return K.Commands.next(this, id, ...args);
            this.cancel(false);
            if (id === 'part-new') {
                this.doc.part = new K.PartDocument({ name: this.doc.name, origin: { origin: [0, 0, 0], visible: { planes: true, axes: true, center: true } } }).serialize();
                /* Task 1 — a parametric part is a Part document. */
                if (this.doc.type !== 'part') { this.doc.type = 'part'; if (this.setRibbonWorkspace) this.setRibbonWorkspace('MODEL'); }
                this.part = null; this.partDoc = null; this.partBodyIds = [];
                this.ensurePart(); await this.partRebuild(); this.toast('Parametric part started.'); return;
            }
            if (id === 'part-rebuild') { await this.partRebuild(); return; }
            if (id.startsWith('part-select-')) {
                this.selectionKind = id.slice('part-select-'.length);
                this.partSelectedRef = null;
                this.hoverFace = null; this.hoverBodyId = null;
                this.toast('Selection filter: ' + this.selectionKind + '.');
                this.refresh();
                return;
            }
            if (id === 'part-undo') { await this.partUndo(); return; }
            if (id === 'part-redo') { await this.partRedo(); return; }
            if (id === 'part-parameters') { this.partParameterDialog(); return; }
            if (id === 'part-sketch' || id === 'part-workplane') {
                const part = this.ensurePart(), picked = root.axion?.partSelectedRef;
                const face = picked && picked.kind === 'face' ? picked : null;
                let plane;
                if (face) {
                    plane = { type: 'face', body: face.entity, face: { id: face.id, index: face.index, fingerprint: face.fingerprint } };
                } else {
                    const ucs = K.Production.ensure(this.doc).ucs;
                    plane = { type: 'workplane', origin: K.clone(ucs.origin), x: K.clone(ucs.x), y: K.clone(ucs.y) };
                }
                this.partSnapshot();
                if (id === 'part-sketch') {
                    const sketchId = part.addSketch(plane, face ? 'Sketch on face' : 'Sketch');
                    this.toast('Sketch created on ' + (face ? 'the picked face' : 'the active UCS') + '.');
                    this.doc.part = part.serialize();
                    this.partSketchEditor?.(sketchId);
                    return;
                } else {
                    part.add('workplane', { plane }, face ? 'Work plane from face' : 'Work plane');
                    this.toast('Work plane created on ' + (face ? 'the picked face' : 'the active UCS') + '.');
                }
                this.doc.part = part.serialize();
                await this.partRebuild();
                return;
            }
            if (FIELDS[id]) {
                /* Fillet/chamfer pick edges, shell picks faces; set the
                   selection filter so a model click picks that sub-entity
                   instead of falling back to the current (default face/body)
                   filter. */
                if (id === 'part-fillet' || id === 'part-chamfer') this.selectionKind = 'edge';
                else if (id === 'part-shell') this.selectionKind = 'face';
                this.hoverFace = null; this.hoverBodyId = null;
                this.refreshStatus?.();
                this.partFeaturePanel(id);
                return;
            }
        });
    };
})(typeof window !== 'undefined' ? window : globalThis);
