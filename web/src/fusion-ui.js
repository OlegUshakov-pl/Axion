/* Axion — Fusion-inspired workspace layout. No framework, no external assets.
   The legacy ribbon groups stay registered so every existing command remains reachable. */
(function (root) {
    'use strict';
    const U = root.Axion.UI;

    U.addIcons({
        'finish': 'm5 4h4v16H5zM19 4h-4v16h4zM11 12h2',
        'rotate-cw': 'M20 12a8 8 0 1 1-3-6M20 4v6h-6',
        'rotate-ccw': 'M4 12a8 8 0 1 0 3-6M4 4v6h6',
        'home': 'm3 11 9-8 9 8M6 10v10h12V10M10 20v-6h4v6',
        'lookat': 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0M12 9v6M9 12h6',
        'display': 'M3 4h18v13H3zM8 20h8M12 17v3M6 8h5v5H6zM14 8h4M14 12h4',
        'marking': 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M12 3v6M12 15v6M3 12h6M15 12h6M6 6l4 4M14 14l4 4M18 6l-4 4M10 14l-4 4',
        'timeline': 'M3 12h18M6 8v8M12 6v12M18 8v8',
        'bulb': 'M9 18h6M10 21h4M12 2a6 6 0 0 0-4 10v3h8v-3a6 6 0 0 0-4-10Z',
        'solid': 'm12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10',
        'surface': 'm3 15 9-5 9 5-9 5zM3 11l9-5 9 5M3 7l9-5 9 5',
        'mesh': 'M3 3h18v18H3zM3 9h18M3 15h18M9 3v18M15 3v18',
        'sketch': 'M4 20 20 4M4 4h3v3H4zM17 17h3v3h-3zM4 4l3 3M17 17l3 3',
        'assembly': 'M4 4h6v6H4zM14 4h6v6h-6zM9 14h6v6H9zM7 10v2h10v-2M12 12v2',
        'utilities': 'm10 2-1 3-3 1-3-1-2 4 3 2v3l-3 2 2 4 3-1 3 1 1 3h4l1-3 3-1 3 1 2-4-3-2v-3l3-2-2-4-3 1-3-1-1-3zM16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0'
    });

    for (const [id, label, alias, icon, description] of [
        ['finish-tool', 'Finish sketch', 'ENTER', 'finish', 'Finish the active sketch tool'],
        ['close-tool', 'Close profile', 'CLOSE', 'check', 'Close the current chain and finish'],
        ['cancel-tool', 'Cancel sketch', 'ESC', 'close', 'Discard the active sketch operation'],
        ['look-at', 'Look at', 'LOOKAT', 'lookat', 'Aim the camera at a picked point'],
        ['display-settings', 'Display settings', 'DISPLAY', 'display', 'Toggle grid and visual style controls'],
        ['grid-snaps', 'Grid and snaps', 'SNAPS', 'grid', 'Open grid and object snap settings']
    ]) if (!U.commands.some(c => c.id === id)) U.commands.push({ id, label, alias, icon, description });

    const legacy = U.groups;
    const take = (tab, names) => (legacy[tab] || []).filter(g => !names || names.includes(g.name));
    const rename = (list, map) => list.map(g => ({ ...g, name: map[g.name] || g.name }));

    U.groups.SOLID = rename([...take('Solids'), ...take('Model', ['Boolean operations', 'Create'])], {
        'Native primitives': 'CREATE', 'Profiles': 'CREATE', 'Boolean operations': 'MODIFY',
        'Boolean': 'MODIFY', 'Create': 'CONSTRUCT', 'Edges and sections': 'MODIFY',
        'Surfaces and analysis': 'INSPECT', 'Exchange': 'INSERT', 'Mesh solids': 'CREATE'
    });
    U.groups.SURFACE = rename([...take('Solids', ['Surfaces and analysis', 'Edges and sections', 'Profiles']), ...take('View', ['Visual styles']), ...take('Model', ['Visual style'])], {
        'Surfaces and analysis': 'CREATE', 'Edges and sections': 'MODIFY', 'Profiles': 'CONSTRUCT',
        'Visual styles': 'DISPLAY', 'Visual style': 'DISPLAY'
    });
    U.groups.MESH = rename(take('Model'), {
        'Mesh solids': 'CREATE', 'Create': 'CONSTRUCT', 'Boolean operations': 'MODIFY',
        'Modify': 'MODIFY', 'Visual style': 'DISPLAY', 'Navigate': 'NAVIGATE'
    });
    U.groups.SKETCH = rename([...take('Home'), ...take('Parametric')], {
        'Draw': 'CREATE', 'Modify': 'MODIFY', 'Annotation': 'ANNOTATE', 'Layers': 'LAYERS',
        'Properties': 'PROPERTIES', 'Selection': 'SELECT', 'Geometric': 'CONSTRAIN',
        'Dimensions and parameters': 'DIMENSIONS', 'Solve and inspect': 'INSPECT', 'Example': 'EXAMPLE'
    });
    U.groups.DRAFTING = rename([...take('Drafting'), ...take('Annotate'), ...take('Text'), ...take('Blocks'), ...take('Productivity'), ...take('Parametric')], {
        'Blocks': 'CREATE', 'Reusable content': 'CREATE', 'Dynamic behavior': 'MODIFY',
        'Geometric': 'CONSTRAIN', 'Dimensions and parameters': 'PARAMETERS', 'Solve and inspect': 'INSPECT',
        'Annotation': 'ANNOTATE', 'Dimensions': 'DIMENSIONS', 'Text': 'TEXT',
        'Patterns': 'CREATE', 'Layer & style': 'LAYERS', 'Output': 'INSERT',
        'Text resources': 'INSERT', 'Associative annotations': 'ANNOTATE', 'Text search': 'INSPECT',
        'Selection and quantities': 'INSPECT', 'Curve stations': 'CONSTRUCT', 'Curve editing': 'MODIFY',
        'Layer states': 'LAYERS', 'Linked schedules': 'INSERT', 'Example': 'EXAMPLE',
        'Surface finish': 'ANNOTATE', 'Positions': 'ANNOTATE', 'Tolerance & rotate': 'ANNOTATE',
        'Paper': 'INSERT', 'References': 'INSERT'
    });
    U.groups.ASSEMBLY = rename([...take('Assembly'), ...take('Solids', ['Surfaces and analysis'])], {
        'Spatial constraints': 'ASSEMBLE', 'Design': 'CONSTRUCT', 'Surfaces and analysis': 'INSPECT'
    });
    U.groups.UTILITIES = rename([...take('Manage'), ...take('View'), ...take('Insert'), ...take('Exchange'), ...take('Productivity')], {
        'Drawing': 'CREATE', 'Maintenance': 'MODIFY', 'Performance': 'INSPECT',
        'Interoperability': 'INSERT', 'Learn': 'HELP', 'Standard views': 'NAVIGATE',
        'Visual styles': 'DISPLAY', 'Navigation': 'NAVIGATE', 'Workspace': 'OPTIONS',
        'Capture': 'INSERT', 'Drawing': 'INSERT', 'Exchange': 'INSERT', 'Organization': 'CREATE',
        'Example drawings': 'EXAMPLE', 'Local workspace': 'OPTIONS',
        'Original and edited source': 'INSERT', 'Regenerate supported objects': 'INSERT',
        'Native planar B-reps': 'INSERT', 'Selection and quantities': 'INSPECT',
        'Curve stations': 'CONSTRUCT', 'Curve editing': 'MODIFY', 'Layer states': 'LAYERS',
        'Linked schedules': 'INSERT', 'Dimensions and parameters': 'DIMENSIONS'
    });
    U.groups.PART = [
        { name: 'SKETCH', large: ['part-sketch', 'part-sketch-edit'], columns: [['part-workplane', 'part-workaxis'], ['part-new', 'part-parameters']] },
        { name: 'CREATE', large: ['part-extrude', 'part-revolve'], columns: [['part-hole'], ['part-pattern', 'part-mirror'], ['part-sweep', 'part-loft']] },
        { name: 'MODIFY', large: ['part-fillet', 'part-chamfer'], columns: [['part-shell', 'part-rebuild'], ['part-undo', 'part-redo']] },
        { name: 'SELECT', columns: [['part-select-body', 'part-select-face'], ['part-select-edge', 'part-select-vertex']] }
    ];
    U.groups['FINISH SKETCH'] = [
        { name: 'SKETCH', large: ['finish-tool', 'close-tool', 'cancel-tool'], columns: [['repeat-last', 'undo', 'redo']] },
        { name: 'SELECT', columns: [['selectall', 'clear-selection'], ['group', 'ungroup']] },
        { name: 'CONSTRAIN', columns: [['gc-horizontal', 'gc-vertical', 'gc-coincident'], ['gc-parallel', 'gc-perpendicular', 'gc-tangent']] },
        { name: 'LAYERS', custom: 'layers' }
    ];

    /* ANNOTATE tab (Task 1: Drawing ribbon = DRAFTING + ANNOTATE + UTILITIES).
       Reuses the legacy Annotate groups; commands are never removed. */
    U.groups.ANNOTATE = rename([...take('Annotate')], {
        'Dimensions': 'DIMENSIONS', 'Text': 'TEXT', 'Patterns': 'CREATE',
        'Layer & style': 'LAYERS', 'Output': 'INSERT'
    });
    if (!U.groups.ANNOTATE.length) U.groups.ANNOTATE = rename([...take('DRAFTING', ['ANNOTATE', 'DIMENSIONS'])], {});
    if (!U.groups.ANNOTATE.length) U.groups.ANNOTATE = [{ name: 'ANNOTATE', columns: [['dimension', 'dim-vertical', 'dim-horizontal'], ['dim-angular', 'dim-radius', 'dim-diameter'], ['text', 'centerline', 'centermark']] }];

    /* HELP tab (spec item #3): Utilities-level Help with About. */
    U.groups.HELP = [
        { name: 'ABOUT', large: ['about'], columns: [['help', 'settings']] },
        { name: 'RESOURCES', columns: [['palette', 'toggle-command-line'], ['demo-2d', 'demo-3d', 'theme']] }
    ];
    U.tabOrder = ['SOLID', 'PART', 'SURFACE', 'MESH', 'SKETCH', 'DRAFTING', 'ANNOTATE', 'ASSEMBLY', 'UTILITIES', 'HELP'];

    // Safety net: no legacy command disappears from the visible workspace.
    const visible = new Set([...U.tabOrder, 'FINISH SKETCH'].flatMap(tab => U.groups[tab] || []).flatMap(g => [...(g.large || []), ...(g.columns || []).flat()]));
    const missing = [...new Set(Object.values(legacy).flat().flatMap(g => [...(g.large || []), ...(g.columns || []).flat()]))].filter(id => !visible.has(id) && U.commands.some(c => c.id === id));
    if (missing.length) {
        const columns = [];
        for (let i = 0; i < missing.length; i += 4) columns.push(missing.slice(i, i + 4));
        U.groups.UTILITIES.push({ name: 'MORE COMMANDS', columns });
    }

    U.sketchTools = new Set(['line', 'polyline', 'rectangle', 'circle', 'arc', 'ellipse', 'spline', 'polygon', 'point',
        'trim', 'extend', 'fillet', 'chamfer', 'offset', 'move', 'copy', 'rotate', 'scale', 'mirror', 'array',
        'dimension', 'dim-vertical', 'dim-horizontal', 'dim-angular', 'dim-radius', 'dim-diameter', 'hatch', 'text']);
})(typeof window !== 'undefined' ? window : globalThis);
