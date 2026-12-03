/* Axion — operation history Timeline driven by real document state. */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    const esc = value => K.UI.escape(value);

    function timelineIcon(label) {
        const l = String(label || '').toLowerCase();
        if (l.includes('native') || l.includes('solid')) return 'solid';
        if (l.includes('extrude')) return 'extrude';
        if (l.includes('fillet')) return 'fillet';
        if (l.includes('chamfer')) return 'chamfer';
        if (l.includes('erase') || l.includes('delete')) return 'erase';
        if (l.includes('copy') || l.includes('array')) return 'copy';
        if (l.includes('move')) return 'move';
        if (l.includes('rotate')) return 'rotate';
        if (l.includes('dimension')) return 'dimension';
        if (l.includes('text')) return 'text';
        if (l.includes('layer')) return 'layers';
        if (l.includes('hatch')) return 'hatch';
        if (l.includes('sketch') || l.includes('line')) return 'sketch';
        return 'history';
    }

    function timelineDiff(before, after) {
        const previous = new Map(before.entities.map(e => [e.id, JSON.stringify(e)]));
        return after.entities.filter(e => previous.get(e.id) !== JSON.stringify(e)).map(e => e.id);
    }

    function render(app) {
        const doc = app.doc;
        const container = document.getElementById('timeline-items');
        if (!doc || !container) return;
        const state = K.DocumentState ? K.DocumentState.syncLocal(doc) : null;
        const entries = [
            { label: 'Document', kind: 'start', i: -1 },
            ...doc.undoStack.map((item, i) => ({ label: item.label, kind: 'done', i })),
            ...doc.redoStack.slice().reverse().map((item, j) => ({ label: item.label, kind: 'undone', i: doc.undoStack.length + j }))
        ];
        container.innerHTML = entries.map((entry, index) =>
            `${index ? '<span class="timeline-connector"></span>' : ''}` +
            `<button class="timeline-item ${entry.kind} ${app.timelineIndex === index ? 'selected' : ''}" ` +
            `data-timeline="${index}" data-label="${esc(entry.label)}" title="${esc(entry.label)}">` +
            `${K.UI.icon(timelineIcon(entry.label))}<span>${esc(entry.label)}</span></button>`
        ).join('');
        const hint = document.getElementById('timeline-hint');
        if (hint) hint.textContent = app.timelineIndex != null
            ? 'Operation selected · double-click for details'
            : 'Click an operation · double-click for details';
        return state;
    }

    K.Timeline = { render, timelineIcon, timelineDiff };
})(typeof globalThis !== 'undefined' ? globalThis : this);
