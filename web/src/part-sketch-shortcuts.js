/* Kestrel CAD — TASK-3 Phase 5 shortcuts (additive aliases; no app changes to
   key handling or menus; existing shortcuts unchanged). `S`/`F6`/`D` are also
   bound by part-sketch-mode/part-sketch-constrain. */
(function (root) {
    'use strict';
    const K = root.Kestrel || (root.Kestrel = {});
    const U = K.UI;
    const ALIASES = {
        'part-create-sketch': ['S'],
        'part-dimension': ['D'],
        'part-sketch-line': ['L', 'PSLINE'],
        'part-sketch-circle': ['C', 'PSCIRCLE'],
        'part-extrude': ['E', 'PARTEXT'],
        'part-extrude-sketch': ['E'],
        'part-look-at': ['F6'],
        'part-finish-sketch': ['FINISHSKETCH']
    };
    const SHORTCUTS = Object.freeze({ createSketch: 'S', line: 'L', circle: 'C', dimension: 'D', extrude: 'E', cancel: 'Esc', lookAt: 'F6' });
    /* contextual viewport menu spec (existing app menu kept; these are listed). */
    const CTX = {
        idle: [['part-create-sketch', 'Create Sketch'], ['part-extrude', 'Extrude'], ['part-hole', 'Hole'], ['part-fillet', 'Fillet'], ['part-workplane', 'Work plane'], ['part-select-face', 'Filter: face'], ['part-select-edge', 'Filter: edge']],
        sketch: [['part-sketch-line', 'Line'], ['part-sketch-circle', 'Circle'], ['part-sketch-rectangle', 'Rectangle'], ['part-dimension', 'Dimension'], ['part-sketch-construction', 'Construction'], ['part-constraint-add', 'Add constraint'], ['part-finish-sketch', 'Finish Sketch'], ['part-look-at', 'Look At'], ['part-sketch-edit', 'Edit Sketch']],
        command: [['cancel', 'Cancel'], ['finish-tool', 'Finish tool'], ['part-look-at', 'Look At']]
    };

    function installPartSketchShortcuts() {
        if (!U) return;
        for (const id in ALIASES) {
            const c = U.commands.find(x => x.id === id); if (!c) continue;
            const cur = String(c.alias || '').split(' · '); for (const a of ALIASES[id]) if (!cur.includes(a)) cur.push(a); c.alias = cur.join(' · ');
        }
        if (!U.commands.some(c => c.id === 'part-extrude')) U.commands.push({ id: 'part-extrude', label: 'Extrude', alias: 'PARTEXT · E', icon: 'extrude', description: 'Extrude a sketch profile into a native feature' });
    }
    K.installPartSketchShortcuts = installPartSketchShortcuts;
    K.PartSketchShortcuts = { ALIASES, SHORTCUTS, CTX };
    if (typeof module !== 'undefined' && module.exports) module.exports = K.PartSketchShortcuts;
})(typeof globalThis !== 'undefined' ? globalThis : this);
