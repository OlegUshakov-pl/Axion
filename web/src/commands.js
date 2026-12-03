/* Axion — single command dispatcher.
 *
 * Every command enters through App.prototype.run. Feature UI modules register
 * handlers with K.Commands.register(...); handlers call
 * K.Commands.next(this, id, ...args) to delegate, and the base command switch
 * is used when no registered handler claims a command.
 */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    const handlers = [];
    const chains = new WeakMap();
    let baseRun = null;

    function invoke(app, id, args) {
        const stack = chains.get(app) || [];
        const index = stack.length ? stack[stack.length - 1] : 0;
        const handler = handlers[index];
        if (!handler) {
            if (typeof baseRun !== 'function') throw Error('No base command handler is registered.');
            return baseRun.call(app, id, ...args);
        }
        if (stack.length) stack[stack.length - 1] = index + 1;
        else { stack.push(index + 1); chains.set(app, stack); }
        return handler.call(app, id, ...args);
    }

    function dispatch(app, id, args) {
        const stack = chains.get(app) || [];
        stack.push(0);
        chains.set(app, stack);
        try {
            return invoke(app, id, Array.isArray(args) ? args : []);
        } finally {
            stack.pop();
            if (!stack.length) chains.delete(app);
        }
    }

    K.Commands = {
        install(App, fallback) {
            baseRun = fallback;
            App.prototype.run = function (id, ...args) { return dispatch(this, id, args); };
            return this;
        },
        register(handler) {
            if (typeof handler === 'function') handlers.push(handler);
            return this;
        },
        next(app, id, ...args) {
            return invoke(app, id, args);
        },
        dispatch,
        get size() { return handlers.length; }
    };
})(typeof globalThis !== 'undefined' ? globalThis : this);
