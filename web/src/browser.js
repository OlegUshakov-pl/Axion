/* Axion — Browser tree module. Renders real document state from K.DocumentState. */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    K.Browser = {
        render(app, query = '') { return app.renderBrowserTree(query); },
        refresh(app, query = '') { app.refreshExplorer(); return app.renderBrowserTree(query); }
    };
})(typeof globalThis !== 'undefined' ? globalThis : this);
