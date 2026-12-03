/* Axion — Properties panel module. */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    K.Properties = {
        refresh(app) { return app.refreshInspector(); }
    };
})(typeof globalThis !== 'undefined' ? globalThis : this);
