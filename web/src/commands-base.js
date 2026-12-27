/* Axion — base command handler extracted from app.js. */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    const U = K.UI, G = K.Geo, W = K.Workspaces;
    const { V, M, EPS, TAU, angle, sweep, lineIntersection, segmentDistance, inside, polygonArea, faceNormal } = K.Math;
    const $ = id => document.getElementById(id), esc = U.escape;
    const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
    const UNIT_LABELS = { mm: 'Millimeters', cm: 'Centimeters', m: 'Meters', in: 'Inches', ft: 'Feet', unitless: 'Unitless' };
    const UNIT_MM = { mm: 1, cm: 10, m: 1000, in: 25.4, ft: 304.8, unitless: 1 };
    K.CommandsBase = async function (id, ...args) {
            $('file-menu').hidden = true;
            $('context-menu').hidden = true;
            $('marking-menu').hidden = true;
            $('command-suggestions').hidden = true;
            if (!this.doc)
                return;
            if (['line', 'polyline', 'rectangle', 'circle', 'arc', 'ellipse', 'spline', 'point', 'dimension', 'dim-vertical', 'dim-horizontal', 'dim-angular', 'dim-radius', 'dim-diameter', 'centerline', 'centermark', 'measure', 'move', 'copy', 'rotate', 'scale', 'mirror', 'trim', 'extend', 'match'].includes(id)) {
                this.startTool(id, args[0] || {});
                return;
            }
            if (['box', 'cylinder', 'sphere', 'cone', 'torus'].includes(id)) {
                this.primitiveDialog(id);
                return;
            }
            if (id.startsWith('view-')) {
                const viewId = id.slice(5);
                // Generate view block from the current part solid
                if (!this.doc || !this.doc.part) {
                    this.log('View', 'No part document open');
                    this.setView(viewId);
                    return;
                }
                const solid = this.doc.part.result?.bodies?.[0]?.solid;
                if (!solid) {
                    this.log('View', 'No native solid available');
                    this.setView(viewId);
                    return;
                }
                // Create view block geometry based on view type
                const layerName = `V-${viewId}`;
                let layer = this.doc.layers.find(l => l.name === layerName);
                if (!layer) {
                    layer = this.doc.addLayer(layerName, '#a0a0a0');
                }
                const viewBlockId = K.uid('view-');
                let geometryCreated = false;
                switch (viewId) {
                    case 'top': case 'top-view':
                        geometryCreated = this._createTopView(solid, layer, viewBlockId);
                        break;
                    case 'front': case 'front-view':
                        geometryCreated = this._createFrontView(solid, layer, viewBlockId);
                        break;
                    case 'right': case 'right-view':
                        geometryCreated = this._createRightView(solid, layer, viewBlockId);
                        break;
                    case 'left': case 'left-view':
                        geometryCreated = this._createLeftView(solid, layer, viewBlockId);
                        break;
                    case 'back': case 'back-view':
                        geometryCreated = this._createBackView(solid, layer, viewBlockId);
                        break;
                    case 'top-view': // alternative name
                    case 'iso': case 'iso-view':
                        geometryCreated = this._createIsometricView(solid, layer, viewBlockId);
                        break;
                    case 'section': case 'section-view':
                        geometryCreated = this._createSectionView(solid, layer, viewBlockId);
                        break;
                    case 'detail': case 'detail-view':
                        geometryCreated = this._createDetailView(solid, layer, viewBlockId);
                        break;
                    case 'update-view':
                        this._updateAllViews();
                        break;
                    default:
                        this.setView(viewId);
                        return;
                }
                if (geometryCreated) {
                    this.doc.transaction(`Create ${viewId} view`, () => {
                        this.doc.addGeometry({ type: 'INSERT', layer: layer.id, transform: this.camera.serialize() });
                    });
                    this.log('View', `${viewId} view created`);
                }
                this.setView(viewId);
                this.invalidate();
                return;
            }
            if (id === 'insert-component') {
                if (args && (args[0] || args.file)) { await this.insertComponentFromFile(args[0], args.file); return; }
                await this.insertComponentFromFile();
                return;
            }
            if (id === 'set-ground') {
                this._setGround();
                return;
            }
            if (id === 'mass-properties') {
                this._computeMassProperties();
                return;
            }
            if (id === 'move-component') {
                this._moveComponent();
                return;
            }
            if (id === 'rotate-component') {
                this._rotateComponent();
                return;
            }
            if (id === 'ground-component') {
                this._setGround();
                return;
            }
            if (id === 'generate-bom') {
                this._generateBOM();
                return;
            }
            if (id === 'generate-balloon') {
                this._addBalloon();
                return;
            }
            if (id === 'check-interference') {
                this._checkInterference();
                return;
            }
            if (id === 'step-export') {
                this._stepExport();
                return;
            }
            if (id === 'add-rigid-joint') {
                this._addRigidJoint();
                return;
            }
            if (id === 'add-revolute-joint') {
                this._addRevoluteJoint();
                return;
            }
            if (id === 'add-planar-joint') {
                this._addPlanarJoint();
                return;
            }
            if (['wireframe', 'shaded-edges', 'shaded', 'xray'].includes(id)) {
                this.setStyle(id);
                return;
            }
            if (['grid', 'snap', 'osnap', 'ortho', 'polar', 'lineweights'].includes(id)) {
                this.settings[id] = !this.settings[id];
                if (id === 'ortho' && this.settings.ortho)
                    this.settings.polar = false;
                if (id === 'polar' && this.settings.polar)
                    this.settings.ortho = false;
                this.log(id.toUpperCase(), this.settings[id] ? 'On' : 'Off');
                this.savePreferences();
                this.refreshStatus();
                this.invalidate();
                return;
            }
            switch (id) {
                case 'new':
                /* `new` keeps its legacy meaning: a blank document; it is a
                   2D Drawing (legacy) under Task 1 document types. */
                case 'new-drawing2d':
                    await this.newDocument('drawing2d');
                    break;
                case 'new-part':
                    await this.newDocument('part');
                    break;
                case 'new-assembly':
                    await this.newDocument('assembly');
                    break;
                case 'new-drawing':
                    await this.newDocument('drawing');
                    break;
                case 'open':
                case 'insert':
                    if (id === 'open' && window.isSecureContext && typeof window.showOpenFilePicker === 'function') {
                        try {
                            const [handle] = await window.showOpenFilePicker({ multiple: false, types: [{ description: 'Axion documents and CAD drawings', accept: { 'application/octet-stream': ['.axprt', '.axasm', '.axdrw', '.dwg', '.kst'], 'application/dxf': ['.dxf'], 'application/json': ['.kcad', '.json'] } }] });
                            this.openFile(await handle.getFile(), 'open', handle).catch(x => this.fail(x));
                            break;
                        }
                        catch (error) {
                            if (error?.name !== 'SecurityError' && error?.name !== 'NotAllowedError') {
                                if (error?.name === 'AbortError')
                                    break;
                                throw error;
                            }
                        }
                    }
                    this.importMode = id;
                    $('file-input').click();
                    break;
                case 'save':
                    await this.saveNative();
                    break;
                case 'save-legacy':
                    await this.saveLegacy();
                    break;
                case 'export-dxf':
                    await this.exportDXF();
                    break;
                case 'export-dwg':
                    await this.exportDWG();
                    break;
                case 'export-svg':
                    this.svgDialog();
                    break;
                case 'export-png':
                    this.exportPNG();
                    break;
                case 'print':
                    this.printDialog();
                    break;
                case 'undo': {
                    this.cancel(false);
                    const label = this.doc.undo();
                    this.log('Undo', label || 'Nothing to undo.');
                    break;
                }
                case 'redo': {
                    this.cancel(false);
                    const label = this.doc.redo();
                    this.log('Redo', label || 'Nothing to redo.');
                    break;
                }
                case 'fit':
                    this.fit();
                    break;
                case 'zoomin':
                    this.camera.zoomAt(1.35);
                    this.invalidate();
                    break;
                case 'zoomout':
                    this.camera.zoomAt(1 / 1.35);
                    this.invalidate();
                    break;
                case 'pan':
                case 'orbit': {
                    const previous = this.navMode;
                    this.cancel(false);
                    this.navMode = previous === id ? null : id;
                    if (id === 'orbit' && this.workspace === '2d' && this.navMode) {
                        this.workspace = '3d';
                        this.renderer.style = this.doc.entities.some(e => e.type === 'MESH') ? 'shaded-edges' : 'wireframe';
                    }
                    this.log('Navigate', this.navMode ? (id === 'pan' ? 'Drag to pan. Escape returns to selection.' : 'Drag to orbit. Escape returns to selection.') : 'Selection mode.');
                    this.refreshRibbon();
                    break;
                }
                case 'perspective':
                    this.camera.perspective = !this.camera.perspective;
                    this.camera.update();
                    this.refreshStatus();
                    this.invalidate();
                    break;
                case 'view-home':
                    this.camera.setView('iso');
                    $('view-select').value = 'iso';
                    this.workspace = '3d';
                    this.fit(false);
                    this.refresh();
                    this.invalidate();
                    this.log('View', 'Home view: isometric, fitted to extents.');
                    break;
                case 'look-at':
                    this.startTool('look-at');
                    break;
                case 'display-settings':
                    this.settingsDialog();
                    break;
                case 'grid-snaps':
                    this.unitsDialog();
                    break;
                case 'settings':
                    this.settingsDialog();
                    break;
                case 'theme':
                    this.theme = this.theme === 'dark' ? 'light' : 'dark';
                    this.applyTheme();
                    this.savePreferences();
                    break;
                case 'toggle-explorer':
                    $('workbench').classList.toggle('hide-explorer');
                    break;
                case 'toggle-properties':
                    $('workbench').classList.toggle('hide-properties');
                    break;
                case 'toggle-command-line':
                    this.setCommandLineVisible(!this.commandLineVisible);
                    break;
                case 'toggle-timeline':
                    this.setTimelineLayout({ collapsed: !this.timelineLayout?.collapsed });
                    break;
                case 'timeline-dock-left': this.setTimelineLayout({ dock: 'left' }); break;
                case 'timeline-dock-right': this.setTimelineLayout({ dock: 'right' }); break;
                case 'timeline-dock-bottom': this.setTimelineLayout({ dock: 'bottom' }); break;
                case 'command-history': {
                    if (!this.commandLineVisible) this.setCommandLineVisible(true);
                    const h = $('command-dock').offsetHeight;
                    document.documentElement.style.setProperty('--command-height', h > 150 ? '103px' : '240px');
                    break;
                }
                case 'selectall':
                    this.doc.selection = new Set(this.doc.entities.filter(e => this.doc.editable(e)).map(e => e.id));
                    this.selectionChanged();
                    break;
                case 'clear-selection':
                    this.doc.selection.clear();
                    this.cancel(false);
                    this.selectionChanged();
                    break;
                case 'erase':
                    this.erase();
                    break;
                case 'color-bylayer': {
                    const selected = this.doc.selected(true);
                    if (selected.length)
                        this.doc.transaction('Color by layer', () => selected.forEach(e => this.doc.replace(e.id, { ...e, color: 'bylayer' })));
                    else {
                        this.defaults.color = 'bylayer';
                        this.refreshInspector();
                        this.refreshRibbon();
                        this.savePreferences();
                    }
                    break;
                }
                case 'polygon':
                    this.dialog({ title: 'Regular polygon', html: `<p>Choose the number of sides, then pick a center and radius in the viewport.</p><div class="form-grid">${this.field('sides', 'Number of sides', 6, 'number', 'min="3" max="128" step="1"')}</div>`, submit: 'Place polygon', onSubmit: f => { this.startTool('polygon', { sides: Math.round(finite(f.sides, 'Sides', 3, 128)) }); } });
                    break;
                case 'text':
                    this.textDialog();
                    break;
                case 'hatch': {
                    const selected = this.doc.selected(true).filter(G.closed);
                    if (selected.length)
                        this.hatchDialog(selected);
                    else
                        this.startTool('hatch');
                    break;
                }
                case 'offset':
                    this.offsetDialog();
                    break;
                case 'fillet':
                case 'chamfer':
                    this.cornerDialog(id);
                    break;
                case 'array':
                    this.arrayDialog();
                    break;
                case 'join':
                    this.join();
                    break;
                case 'explode':
                    this.explode();
                    break;
                case 'group': {
                    /* In part-sketch mode the selection holds sketch entity ids,
                       which are not doc.entities — group those in the sketch. */
                    const mode = this.sketchMode ? this.sketchMode() : null;
                    if (mode && mode.active) {
                        const part = this.ensurePart ? this.ensurePart() : (mode.part ? mode.part() : null);
                        const sketch = part && part.sketch ? part.sketch(mode.sketchId) : null;
                        const targets = sketch ? sketch.entities.filter(e => this.doc.selection.has(e.id)) : [];
                        if (targets.length < 2)
                            throw Error('Select at least two sketch objects to group.');
                        const groupId = K.uid('group');
                        this.doc.transaction('Create group', () => {
                            const fresh = K.PartDocument ? new K.PartDocument(K.clone(part.serialize())) : part;
                            const sk = fresh.sketch(mode.sketchId);
                            for (const e of sk.entities)
                                if (this.doc.selection.has(e.id)) { e.group = groupId; e.groupName = 'Group'; }
                            this.doc.part = fresh.serialize();
                        });
                        if (K.PartDocument) { this.part = new K.PartDocument(this.doc.part || { name: this.doc.name }); this.partDoc = this.doc; }
                        this.log('GROUP', targets.length + ' sketch object(s) grouped.');
                        if (this.toast) this.toast(targets.length + ' sketch object(s) grouped.');
                        break;
                    }
                    /* Drawing objects: named-group dialog (groupDialog). Without
                       it the click only grouped silently and the autosave status
                       was the sole visible reaction. */
                    if (typeof this.groupDialog === 'function') { this.groupDialog(); break; }
                    const selected = this.doc.selected(true);
                    if (selected.length < 2)
                        throw Error('Select at least two objects to group.');
                    const groupId = K.uid('group');
                    this.doc.transaction('Create group', () => {
                        selected.forEach(e => this.doc.replace(e.id, { ...e, group: groupId, groupName: 'Group' }));
                    });
                    this.log('GROUP', selected.length + ' object(s) grouped.');
                    if (this.toast) this.toast(selected.length + ' object(s) grouped.');
                    break;
                }
                case 'ungroup': {
                    const mode = this.sketchMode ? this.sketchMode() : null;
                    if (mode && mode.active) {
                        const part = this.ensurePart ? this.ensurePart() : (mode.part ? mode.part() : null);
                        const sketch = part && part.sketch ? part.sketch(mode.sketchId) : null;
                        const targets = sketch ? sketch.entities.filter(e => this.doc.selection.has(e.id) && e.group) : [];
                        if (!targets.length)
                            throw Error('Select grouped sketch objects first.');
                        this.doc.transaction('Ungroup', () => {
                            const fresh = K.PartDocument ? new K.PartDocument(K.clone(part.serialize())) : part;
                            const sk = fresh.sketch(mode.sketchId);
                            const groups = new Set(targets.map(e => e.group));
                            for (const e of sk.entities)
                                if (e.group && groups.has(e.group)) { delete e.group; delete e.groupName; }
                            this.doc.part = fresh.serialize();
                        });
                        if (K.PartDocument) { this.part = new K.PartDocument(this.doc.part || { name: this.doc.name }); this.partDoc = this.doc; }
                        this.log('UNGROUP', targets.length + ' sketch object(s) ungrouped.');
                        if (this.toast) this.toast(targets.length + ' sketch object(s) ungrouped.');
                        break;
                    }
                    const selected = this.doc.selected(true);
                    if (!selected.length)
                        throw Error('Select grouped objects first.');
                    this.doc.transaction('Ungroup', () => { const groups = new Set(selected.map(e => e.group)); for (const e of this.doc.entities)
                        if (e.group && groups.has(e.group) && this.doc.editable(e)) {
                            const out = { ...e };
                            delete out.group;
                            delete out.groupName;
                            this.doc.replace(e.id, out);
                        } });
                    if (this.toast) this.toast('Selection ungrouped.');
                    break;
                }
                case 'area':
                    this.measureArea();
                    break;
                case 'extrude': {
                    const selected = this.doc.selected(true).filter(G.closed);
                    if (selected.length)
                        this.extrudeDialog(selected);
                    else
                        this.startTool('extrude');
                    break;
                }
                case 'revolve':
                    this.revolveDialog();
                    break;
                case 'union':
                case 'subtract':
                case 'intersect':
                    await this.booleanOperation(id);
                    break;
                case 'section':
                    this.sectionDialog();
                    break;
                case 'transform3d':
                    this.transform3dDialog();
                    break;
                case 'layers':
                    this.layerDialog();
                    break;
                case 'new-layer':
                    this.newLayerDialog();
                    break;
                case 'all-layers-on':
                    this.doc.transaction('Show all layers', () => this.doc.layers.forEach(l => l.visible = true));
                    break;
                case 'units':
                    this.unitsDialog();
                    break;
                case 'filter':
                    this.filterDialog();
                    break;
                case 'audit':
                    this.auditDialog();
                    break;
                case 'purge': {
                    const used = new Set(this.doc.entities.map(e => e.layer));
                    used.add('0');
                    used.add(this.doc.currentLayer);
                    const count = this.doc.layers.filter(l => !used.has(l.id)).length;
                    if (count) {
                        this.doc.transaction('Purge layers', () => this.doc.layers = this.doc.layers.filter(l => used.has(l.id)));
                        this.toast(`Removed ${count} unused layers.`);
                    }
                    else
                        this.toast('No unused layers to purge.');
                    break;
                }
                case 'demo-2d':
                    this.addDocument(K.Examples.courtyard());
                    this.workspace = '2d';
                    this.camera.setView('top');
                    this.renderer.style = 'wireframe';
                    this.defaults.textHeight = 160;
                    this.defaults.dimensionHeight = 10;
                    this.setRibbon('Home');
                    this.fit(false);
                    this.refresh();
                    break;
                case 'demo-3d':
                    this.addDocument(K.Examples.fixture());
                    this.setWorkspace('3d');
                    this.defaults.textHeight = 5;
                    this.defaults.dimensionHeight = 5;
                    break;
                case 'benchmark':
                    this.benchmarkDialog();
                    break;
                case 'diagnostics':
                    this.diagnosticsDialog();
                    break;
                case 'download-diagnostics':
                    this.download(JSON.stringify(this.diagnosticData(), null, 2), 'axion-diagnostics.json', 'application/json');
                    break;
                case 'dwg-setup':
                    await this.dwgDialog();
                    break;
                case 'help':
                    this.helpDialog();
                    break;
                case 'about':
                    await this.aboutDialog();
                    break;
                case 'palette':
                    this.openPalette();
                    break;
                case 'close-tool':
                    this.closePolyline();
                    break;
                case 'finish-tool':
                    this.finishTool();
                    break;
                case 'cancel-tool':
                    this.cancel();
                    break;
                case 'rotate-reference':
                    this.startTool('rotate', { mode: 'point' });
                    break;
                case 'roughness':
                case 'roughness-16':
                case 'roughness-32':
                case 'roughness-63':
                case 'roughness-125':
                    this.startTool('roughness', args[0]?.value ? args[0] : { value: ({ 'roughness-16': 'Ra 1.6', 'roughness-32': 'Ra 3.2', 'roughness-63': 'Ra 6.3', 'roughness-125': 'Ra 12.5' })[id] || 'Ra 3.2', style: 'plain', flipped: false });
                    break;
                case 'roughness-no-removal':
                    this.startTool('roughness', { value: '', style: 'no-removal', flipped: false });
                    break;
                case 'position':
                    if (args[0]?.number !== undefined)
                        this.startTool('position', args[0]);
                    else
                        this.positionDialog();
                    break;
                case 'dimension-tolerance':
                    this.toleranceDialog();
                    break;
                case 'roughness-settings':
                    this.roughnessDialog();
                    break;
                case 'position-settings':
                    this.positionDialog(true);
                    break;
                case 'repeat-last': {
                    const last = this.lastCommand;
                    if (!last) {
                        this.toast('No command to repeat yet.', true);
                        break;
                    }
                    this.log('REPEAT', last.label + ' — ' + last.id.toUpperCase());
                    await this.run(last.id, K.clone(last.params || {}));
                    break;
                }
                case 'copy-clipboard':
                    this.copyClipboard();
                    break;
                case 'paste':
                    this.pasteClipboard();
                    break;
                default: throw Error('Unknown command: ' + id);
            }
        
    };
})(typeof globalThis !== 'undefined' ? globalThis : this);
