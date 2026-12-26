/* Axion — viewport module. Rendering stays in renderer.js. */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    K.Viewport = {
        renderer(app) { return app.renderer; },
        invalidate(app) { return app.invalidate(); },
        fit(app, animate) { return app.fit(animate); }
    };
})(typeof globalThis !== 'undefined' ? globalThis : this);
