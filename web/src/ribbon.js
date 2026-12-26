/* Axion — contextual ribbon module. */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    K.Ribbon = {
        refresh(app) { return app.refreshRibbon(); },
        setTab(app, tab) { return app.setRibbon(tab); }
    };
})(typeof globalThis !== 'undefined' ? globalThis : this);
