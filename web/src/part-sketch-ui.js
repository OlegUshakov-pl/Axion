/* Axion — dedicated editor for parametric part sketches.
   Reuses the existing modal, theme tokens, PartDocument and planar solver. */
(function (root) {
    'use strict';
    const K = root.Axion, U = K.UI, { V } = K.Math, esc = U.escape;
    if (!K.PartDocument) throw Error('part-document.js must load before part-sketch-ui.js');
    const clone = value => value == null ? value : JSON.parse(JSON.stringify(value));
    const DIMENSIONAL = new Set(['distance', 'distance-x', 'distance-y', 'radius', 'diameter', 'angle']);
    /* XZ origin plane normal is +Y (x=+X, local y=-Z); matches part-sketches + Python. */
    const ORIGIN = { xy: [[0,0,0],[1,0,0],[0,1,0]], xz: [[0,0,0],[1,0,0],[0,0,-1]], yz: [[0,0,0],[0,1,0],[0,0,1]] };
    function frame(plane) {
        if (ORIGIN[plane.type]) { const [o,x,y] = ORIGIN[plane.type]; return { origin:o, x, y }; }
        const origin = Array.isArray(plane.origin) ? plane.origin : [0,0,0];
        const x = V.norm(Array.isArray(plane.x) ? plane.x : [1,0,0]);
        const raw = Array.isArray(plane.y) ? plane.y : [0,1,0];
        const y = V.norm(V.sub(raw, V.mul(x, V.dot(x, raw))));
        return { origin, x, y };
    }
    function toWorld(plane, point) {
        const f = frame(plane);
        return [0,1,2].map(i => f.origin[i] + f.x[i]*point[0] + f.y[i]*point[1]);
    }
    function toLocal(plane, point) {
        const f = frame(plane), delta = V.sub(point, f.origin);
        return [V.dot(delta, f.x), V.dot(delta, f.y)];
    }
    const number = (value, fallback = 0) => { const n = Number(value); return Number.isFinite(n) ? n : fallback; };
    function addCommand() {
        const command = { id: 'part-sketch-edit', label: 'Edit sketch', alias: 'PARTEDITSK',
            icon: 'sketch', description: 'Edit part sketch entities, constraints and dimensions' };
        if (!U.commands.some(item => item.id === command.id)) U.commands.push(command);
    }
    addCommand();

    K.installPartSketchUI = function (App) {
        const proto = App.prototype;
        proto.partSketchEditor = function (sketchId) {
            const app = this, part = this.ensurePart();
            const original = part.sketch(sketchId);
            if (!original) throw Error('Sketch not found: ' + sketchId);
            let draft = clone(original), pending = [];
            const planeOptions = [['xy','XY plane'],['xz','XZ plane'],['yz','YZ plane'],['workplane','Work plane'],['face','Picked face']].map(
                ([value,label]) => `<option value="${value}" ${draft.plane?.type===value?'selected':''}>${label}</option>`).join('');
            const entityRow = (entity, index) => {
                const type = String(entity.type).toUpperCase();
                const inputs = (label, value, suffix) => `<label>${label}<input name="e${index}_${suffix}" value="${esc(Number(value).toFixed(3))}"></label>`;
                if (type === 'CIRCLE' || type === 'ARC') {
                    const center = toLocal(draft.plane, entity.center || [0,0,0]);
                    return `<div class="psk-row" data-entity="${index}"><span>${type}</span>${inputs('X','', 'x')}${inputs('','', '')}</div>`;
                }
                return `<div class="psk-row">${type}</div>`;
            };
            // Compact but explicit editable rows: one row per entity with all local XY values.
            function entitiesHtml() {
                return draft.entities.map((entity, index) => {
                    const type = String(entity.type).toUpperCase();
                    let fields = '';
                    if (type === 'CIRCLE' || type === 'ARC') {
                        const c = toLocal(draft.plane, entity.center || [0,0,0]);
                        fields = `cx <input name="e${index}_cx" value="${c[0].toFixed(3)}"> cy <input name="e${index}_cy" value="${c[1].toFixed(3)}"> r <input name="e${index}_r" value="${number(entity.radius,1).toFixed(3)}">`;
                    } else if (type === 'POINT') {
                        const p = toLocal(draft.plane, entity.position || [0,0,0]);
                        fields = `x <input name="e${index}_x" value="${p[0].toFixed(3)}"> y <input name="e${index}_y" value="${p[1].toFixed(3)}">`;
                    } else {
                        const points = (entity.points || []).map(p => toLocal(draft.plane, p));
                        fields = points.map((p, i) => `p${i}(<input name="e${index}_x${i}" value="${p[0].toFixed(3)}">,<input name="e${index}_y${i}" value="${p[1].toFixed(3)}">)`).join(' ');
                    }
                    return `<div class="psk-row"><strong>${index + 1}. ${esc(type)}</strong>${fields}<button type="button" data-sketch-remove="${index}" title="Remove entity">×</button></div>`;
                }).join('') || '<div class="empty-explorer">No entities yet.</div>';
            }
            function constraintsHtml() {
                return draft.constraints.map((constraint, index) => {
                    const value = constraint.value == null ? '' : constraint.value;
                    return `<div class="psk-row"><strong>${esc(constraint.type)}</strong> A <input name="c${index}_a" value="${esc(constraint.a?.entity || '')}"> B <input name="c${index}_b" value="${esc(constraint.b?.entity || '')}"> value <input name="c${index}_v" value="${esc(value)}"><button type="button" data-sketch-remove-c="${index}" title="Remove constraint">×</button></div>`;
                }).join('') || '<div class="empty-explorer">No constraints yet.</div>';
            }
            function render() {
                const host = document.getElementById('psk-entities');
                if (host) host.innerHTML = entitiesHtml();
                const constraints = document.getElementById('psk-constraints');
                if (constraints) constraints.innerHTML = constraintsHtml();
            }
            function collect() {
                const value = name => document.querySelector(`#modal [name="${name}"]`)?.value;
                const planeType = value('plane') || draft.plane?.type || 'xy';
                if (!ORIGIN[planeType] && planeType !== 'workplane' && planeType !== 'face') {
                    draft.plane = draft.plane?.type === 'face' ? draft.plane : { type: planeType };
                } else if (ORIGIN[planeType]) draft.plane = { type: planeType };
                draft.entities = draft.entities.map((entity, index) => {
                    const type = String(entity.type).toUpperCase();
                    if (type === 'CIRCLE' || type === 'ARC')
                        return { ...entity, center: toWorld(draft.plane, [number(value(`e${index}_cx`)), number(value(`e${index}_cy`))]), radius: Math.abs(number(value(`e${index}_r`), 1)) || 1 };
                    if (type === 'POINT')
                        return { ...entity, position: toWorld(draft.plane, [number(value(`e${index}_x`)), number(value(`e${index}_y`))]) };
                    const points = (entity.points || []).map((point, i) => toWorld(draft.plane, [number(value(`e${index}_x${i}`)), number(value(`e${index}_y${i}`))]));
                    return { ...entity, points };
                });
                draft.constraints = draft.constraints.map((constraint, index) => {
                    const a = value(`c${index}_a`), b = value(`c${index}_b`), v = value(`c${index}_v`);
                    const next = { ...constraint };
                    if (a != null && constraint.a) next.a = { ...constraint.a, entity: a };
                    if (b != null && constraint.b) next.b = { ...constraint.b, entity: b };
                    if (v !== '') next.value = v;
                    return next;
                });
            }
            const html = `<div class="dialog-note">Sketch coordinates are in the sketch plane. Add entities, dimension them, then Solve with the existing solver; Apply stores the solved geometry in the part.</div>
                <div class="form-grid"><div class="form-field"><label>Sketch plane</label><select name="plane">${planeOptions}</select></div></div>
                <h3>Entities</h3><div id="psk-entities" class="psk-list"></div>
                <div class="psk-actions"><button type="button" data-sketch-add="rectangle">+ Rectangle</button><button type="button" data-sketch-add="circle">+ Circle</button><button type="button" data-sketch-add="line">+ Line</button><button type="button" data-sketch-add="point">+ Point</button><button type="button" data-sketch-solve>Solve</button></div>
                <h3>Constraints</h3><div id="psk-constraints" class="psk-list"></div>
                <div class="psk-actions"><select name="new-constraint"><option value="horizontal">Horizontal</option><option value="vertical">Vertical</option><option value="coincident">Coincident</option><option value="distance">Distance</option><option value="radius">Radius</option><option value="diameter">Diameter</option></select><button type="button" data-sketch-add-c>+ Add constraint</button><button type="button" data-sketch-dimension>Dimension as dN</button></div>`;
            const form = this.dialog({ title: 'Edit sketch — ' + (draft.name || draft.id), html, wide: true,
                submit: 'Apply sketch', onSubmit: () => {
                    collect();
                    this.partSnapshot();
                    const target = part.sketch(sketchId);
                    Object.assign(target, clone(draft));
                    for (const parameter of pending) if (!part.parameters.some(row => row.name === parameter.name)) part.parameters.push(parameter);
                    this.doc.part = part.serialize();
                    return this.partRebuild(false, part).then(() => { this.refresh(); });
                } });
            // `dialog` shows synchronously; bind interactions to the modal only.
            const modal = document.querySelector('#modal');
            if (!modal) return form;
            const controller = new AbortController();
            if (this._sketchEditorAbort) this._sketchEditorAbort.abort();
            this._sketchEditorAbort = controller;
            const signal = controller.signal;
            const newEntity = kind => {
                const next = draft.entities.length + 1;
                if (kind === 'rectangle') return { id: 'e' + next, type: 'POLYLINE', closed: true,
                    points: [[0,0,0],[40,0,0],[40,25,0],[0,25,0]].map(p => toWorld(draft.plane, p)) };
                if (kind === 'circle') return { id: 'e' + next, type: 'CIRCLE', center: toWorld(draft.plane, [20,12]), radius: 5 };
                if (kind === 'point') return { id: 'e' + next, type: 'POINT', position: toWorld(draft.plane, [0,0]) };
                return { id: 'e' + next, type: 'LINE', points: [toWorld(draft.plane, [0,0]), toWorld(draft.plane, [30,0])] };
            };
            modal.addEventListener('click', event => {
                const add = event.target.closest('[data-sketch-add]');
                const remove = event.target.closest('[data-sketch-remove]');
                const removeC = event.target.closest('[data-sketch-remove-c]');
                const solve = event.target.closest('[data-sketch-solve]');
                const addC = event.target.closest('[data-sketch-add-c]');
                const dimension = event.target.closest('[data-sketch-dimension]');
                if (add) { collect(); draft.entities.push(newEntity(add.dataset.sketchAdd)); render(); }
                else if (remove) { collect(); draft.entities.splice(Number(remove.dataset.sketchRemove), 1); render(); }
                else if (removeC) { collect(); draft.constraints.splice(Number(removeC.dataset.sketchRemoveC), 1); render(); }
                else if (addC) {
                    collect();
                    const type = modal.querySelector('[name="new-constraint"]').value;
                    const constraint = { id: 'c' + (draft.constraints.length + 1), type };
                    if (type === 'radius' || type === 'diameter' || type === 'distance') {
                        const conic = draft.entities.find(e => ['CIRCLE','ARC'].includes(e.type));
                        constraint.a = { entity: conic?.id || draft.entities[0]?.id || '' };
                        constraint.value = type === 'distance' ? 20 : 5;
                        if (type === 'distance') constraint.b = { entity: draft.entities.at(-1)?.id || '' };
                    } else {
                        constraint.a = { entity: draft.entities[0]?.id || '' };
                        constraint.b = { entity: draft.entities[1]?.id || draft.entities[0]?.id || '' };
                    }
                    draft.constraints.push(constraint); render();
                } else if (dimension) {
                    collect();
                    const scratch = new K.PartDocument({ version: 1, parameters: part.parameters.concat(pending),
                        sketches: [draft], features: [] });
                    const constraint = draft.constraints.at(-1);
                    if (!constraint || constraint.value == null) return this.toast('Select a dimensional constraint first.');
                    const name = scratch.dimension(sketchId, constraint.id);
                    constraint.value = name;
                    for (const parameter of scratch.parameters) if (!part.parameters.some(row => row.name === parameter.name) && !pending.some(row => row.name === parameter.name)) pending.push(parameter);
                    draft.constraints[draft.constraints.length - 1] = constraint;
                    render(); this.toast('Dimension named ' + name + '.');
                } else if (solve) {
                    collect();
                    const scratch = new K.PartDocument({ version: 1, parameters: part.parameters.concat(pending),
                        sketches: [clone(draft)], features: [] });
                    const report = scratch.solveSketch(sketchId);
                    if (!report.converged) return this.toast('Solve did not converge: ' + report.status);
                    draft.entities = clone(scratch.sketch(sketchId).entities);
                    render(); this.toast('Sketch solved — ' + report.degreesOfFreedom + ' DOF left.');
                }
            }, { signal });
            render();
            return form;
        };
        const run = proto.run;
        K.Commands.register(async function (id, ...args) {
            if (id === 'part-sketch-edit') {
                this.cancel(false);
                const part = this.ensurePart(), picked = root.axion?.partSelectedRef;
                const target = args[0] || picked?.entity || part.sketches[0]?.id;
                if (!target || !part.sketch(target)) {
                    this.toast('Create a sketch first (PART SKETCH).'); return;
                }
                this.partSketchEditor(target); return;
            }
            return K.Commands.next(this, id, ...args);
        });
    };
    K.PartSketchEditor = { toWorld, toLocal, frame };
})(typeof window !== 'undefined' ? window : globalThis);
