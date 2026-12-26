/* Axion — shared document state store.
 *
 * Browser tree, Timeline, Properties and status read from one snapshot instead
 * of reaching into ad-hoc app fields. `syncLocal` always reflects the live
 * document; `syncCore` additionally reads back document state from the Python
 * core through the local API when it is available.
 */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};

    const listeners = new Set();

    function snapshot(doc) {
        if (!doc) return null;
        const part = doc.part && Array.isArray(doc.part.features) ? doc.part : null;
        const production = doc.production || null;
        const spatial = production && production.spatial ? production.spatial : null;
        return {
            uuid: doc.id || null,
            name: doc.name || 'Untitled',
            type: doc.type || 'drawing2d',
            units: doc.units || 'mm',
            schemaVersion: 1,
            revision: doc.revision || 0,
            entityCount: Array.isArray(doc.entities) ? doc.entities.length : 0,
            layerCount: Array.isArray(doc.layers) ? doc.layers.length : 0,
            selectedCount: doc.selection ? doc.selection.size : 0,
            bodyCount: Array.isArray(doc.entities)
                ? doc.entities.filter(entity => entity && entity.solid).length : 0,
            featureCount: part ? part.features.length : 0,
            constraintCount: spatial && Array.isArray(spatial.constraints) ? spatial.constraints.length : 0,
            part: !!part,
        };
    }

    const DocumentState = {
        snapshot: null,
        core: null,
        listeners,
        subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
        set(next) {
            this.snapshot = next;
            for (const fn of listeners) { try { fn(next); } catch { } }
            return next;
        },
        syncLocal(doc) { return this.set(snapshot(doc)); },
        async syncCore(app) {
            const local = this.syncLocal(app && app.doc);
            const api = K.Api;
            if (api && typeof api.available === 'function') {
                try {
                    if (await api.available()) {
                        const info = await api.command('document.info').catch(() => null);
                        const geometry = await api.geometry().catch(() => null);
                        if (info) {
                            const enriched = {
                                ...local,
                                core: info,
                                bodyCount: geometry && typeof geometry.bodyCount === 'number'
                                    ? geometry.bodyCount : local.bodyCount
                            };
                            this.core = info;
                            return this.set(enriched);
                        }
                    }
                } catch { }
            }
            return local;
        }
    };

    K.DocumentState = DocumentState;
    K.documentSnapshot = snapshot;
})(typeof globalThis !== 'undefined' ? globalThis : this);
