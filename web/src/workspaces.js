/* Axion — workspace definitions. A workspace only filters ribbon tabs;
   command registration, dispatch and undo history are deliberately untouched. */
(function (root) {
    'use strict';
    const K = root.Axion;
    const config = {
        MODEL: { label: 'Model', defaultTab: 'SOLID', tabs: ['SOLID', 'PART', 'SURFACE', 'MESH', 'SKETCH', 'UTILITIES', 'HELP'] },
        DRAWING: { label: 'Drawing', defaultTab: 'DRAFTING', tabs: ['SKETCH', 'DRAFTING', 'UTILITIES', 'VIEWS', 'HELP'] },
        ASSEMBLY: { label: 'Assembly', defaultTab: 'ASSEMBLY', tabs: ['ASSEMBLY', 'SOLID', 'MESH', 'UTILITIES', 'HELP'] }
    };
    const order = ['MODEL', 'DRAWING', 'ASSEMBLY'];
    /* Legacy ribbon names still used by a few older commands. */
    const aliases = {
        Home: 'SKETCH', Model: 'MESH', Blocks: 'DRAFTING', Solids: 'SOLID',
        Parametric: 'SKETCH', Assembly: 'ASSEMBLY', Exchange: 'UTILITIES',
        Drafting: 'DRAFTING', Text: 'DRAFTING', Productivity: 'DRAFTING',
        View: 'UTILITIES', Manage: 'UTILITIES', Insert: 'UTILITIES', Annotate: 'DRAFTING'
    };
    const contains = (workspace, tab) => !!config[workspace] && config[workspace].tabs.includes(tab);
    const resolveTab = (workspace, tab) => aliases[tab] || tab;

    /* Task 1 — Document Types. The ribbon depends on the document type, not on
       a free-standing workspace switch. `tabs: null` keeps the full legacy
       ribbon (used by 2D Drawing legacy documents). */
    const docTypes = {
        part: {
            label: 'Part', typeLabel: 'Part', workspace: 'MODEL',
            tabs: ['PART', 'SKETCH', 'SOLID', 'SURFACE', 'UTILITIES', 'HELP'], defaultTab: 'PART'
        },
        assembly: {
            label: 'Assembly', typeLabel: 'Assembly', workspace: 'ASSEMBLY',
            tabs: ['ASSEMBLY', 'UTILITIES', 'HELP'], defaultTab: 'ASSEMBLY'
        },
        drawing: {
            label: 'Drawing', typeLabel: 'Drawing', workspace: 'DRAWING',
            tabs: ['DRAFTING', 'ANNOTATE', 'UTILITIES', 'HELP'], defaultTab: 'DRAFTING'
        },
        drawing2d: {
            label: '2D Drawing', typeLabel: '2D Drawing', workspace: 'DRAWING',
            tabs: null, defaultTab: 'DRAFTING'
        }
    };
    const DEFAULT_DOC_TYPE = 'drawing2d';
    function normalizeDocType(type) { return Object.prototype.hasOwnProperty.call(docTypes, type) ? type : DEFAULT_DOC_TYPE; }
    function docTypeOf(doc) { return normalizeDocType(doc && doc.type); }
    function typeLabel(type) { const t = docTypes[normalizeDocType(type)]; return t ? t.typeLabel : 'Drawing'; }
    function workspaceFor(doc) { return docTypes[docTypeOf(doc)].workspace; }
    /* Command ids that require a part/solid or assembly context; shown disabled
       with a tooltip when the active document cannot use them. */
    const PART_COMMANDS = new Set([
        'part-new', 'part-sketch', 'part-extrude', 'part-revolve', 'part-hole', 'part-fillet', 'part-chamfer',
        'part-shell', 'part-pattern', 'part-mirror', 'part-sweep', 'part-loft', 'part-workplane', 'part-workaxis',
        'part-rebuild', 'part-parameters', 'part-undo', 'part-redo', 'part-select-body', 'part-select-face',
        'part-select-edge', 'part-select-vertex', 'part-create-sketch', 'part-edit-sketch', 'part-finish-sketch',
        'part-look-at', 'part-create-sketch-xy', 'part-create-sketch-xz', 'part-create-sketch-yz', 'part-sketch-edit',
        'extrude', 'revolve', 'union', 'subtract', 'intersect', 'box', 'cylinder', 'sphere', 'cone', 'torus', 'section',
        'transform3d', 'PARTEXT', 'PARTREV'
    ]);
    const ASSEMBLY_COMMANDS = new Set([
        '3dmate', '3dconstraint', '3ddim', '3dfix', '3dsolve', 'drivejoint', 'jointlimits', 'spatial-manage',
        'assembly-mate', 'assembly-flush', 'assembly-coincident', 'assembly-concentric', 'assembly-angle', 'assembly-ground', 'insert-component'
    ]);
    function commandAllowed(docType, id) {
        const type = normalizeDocType(docType);
        const command = String(id || '').toUpperCase();
        const lower = String(id || '').toLowerCase();
        const isPartCmd = PART_COMMANDS.has(lower) || PART_COMMANDS.has(id) || command.startsWith('PART-') || command.startsWith('PART') && !command.startsWith('PARTNER');
        if (type === 'drawing') {
            if (isPartCmd || ASSEMBLY_COMMANDS.has(lower)) return false;
            if (command.startsWith('SPATIAL-') || command.startsWith('SOLID')) return false;
            return true;
        }
        if (type === 'drawing2d') return true; /* legacy keeps every command */
        if (type === 'assembly') {
            if (isPartCmd && !ASSEMBLY_COMMANDS.has(lower)) return false;
            return true;
        }
        /* part */
        if (ASSEMBLY_COMMANDS.has(lower) || command.startsWith('SPATIAL-')) return false;
        return true;
    }
    function allowedTabs(docType, workspace) {
        const t = docTypes[normalizeDocType(docType)];
        const base = config[workspace || t.workspace];
        if (!base) return [];
        if (t.tabs == null) return base.tabs.slice(); /* legacy 2D: full ribbon for its workspace */
        return t.tabs.slice();
    }
    function tabAllowed(docType, workspace, tab) {
        const resolved = resolveTab(workspace, tab);
        const list = allowedTabs(docType, workspace);
        return list.includes(resolved);
    }

    /* Typed commands may reveal their workspace; execution itself is never gated. */
    function commandWorkspace(id) {
        const command = String(id || '').toUpperCase();
        if (command.startsWith('PART-') || command.startsWith('SOLID') ||
            ['EXTRUDE', 'REVOLVE', 'UNION', 'SUBTRACT', 'INTERSECT', 'BOX', 'CYLINDER',
             'SPHERE', 'CONE', 'TORUS', 'SECTION', 'TRANSFORM3D'].includes(command)) return 'MODEL';
        if (command.startsWith('SPATIAL-') ||
            ['3DMATE', '3DCONSTRAINT', '3DDIM', '3DFIX', '3DSOLVE', 'DRIVEJOINT', 'JOINTLIMITS'].includes(command)) return 'ASSEMBLY';
        return null;
    }
    K.Workspaces = {
        config, order, aliases, contains, resolveTab, commandWorkspace,
        docTypes, DEFAULT_DOC_TYPE, normalizeDocType, docTypeOf, typeLabel, workspaceFor,
        allowedTabs, tabAllowed, commandAllowed, PART_COMMANDS, ASSEMBLY_COMMANDS
    };
})(typeof window !== 'undefined' ? window : globalThis);
