/* Axion — document lifecycle helpers backed by K.DocumentState. */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    K.Document = {
        snapshot(doc) { return K.DocumentState ? K.DocumentState.syncLocal(doc) : null; },
        subscribe(fn) { return K.DocumentState ? K.DocumentState.subscribe(fn) : (() => { }); },
        current() { return K.DocumentState ? K.DocumentState.snapshot : null; }
    };
})(typeof globalThis !== 'undefined' ? globalThis : this);
