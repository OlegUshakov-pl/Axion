/* Kestrel CAD — workspace definitions. A workspace only filters ribbon tabs;
   command registration, dispatch and undo history are deliberately untouched. */
(function (root) {
    'use strict';
    const K = root.Kestrel;
    const config = {
        MODEL: { label: 'Model', defaultTab: 'SOLID', tabs: ['SOLID', 'PART', 'SURFACE', 'MESH', 'SKETCH', 'UTILITIES'] },
        DRAWING: { label: 'Drawing', defaultTab: 'DRAFTING', tabs: ['SKETCH', 'DRAFTING', 'UTILITIES', 'VIEWS'] },
        ASSEMBLY: { label: 'Assembly', defaultTab: 'ASSEMBLY', tabs: ['ASSEMBLY', 'SOLID', 'MESH', 'UTILITIES'] }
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
    K.Workspaces = { config, order, aliases, contains, resolveTab, commandWorkspace };
})(typeof window !== 'undefined' ? window : globalThis);
