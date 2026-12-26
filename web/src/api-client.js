/* Axion — thin local JSON API client. No geometry logic. */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};
    const HEADERS = { 'Content-Type': 'application/json', 'X-Axion-Client': '1' };

    function signal() {
        return typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function'
            ? AbortSignal.timeout(10000) : undefined;
    }

    async function decode(response) {
        let data;
        try { data = await response.json(); } catch { data = {}; }
        if (!response.ok) throw Error((data && data.error) || ('API request failed (' + response.status + ')'));
        return data;
    }

    async function post(path, payload) {
        const response = await fetch(path, {
            method: 'POST', headers: HEADERS,
            body: JSON.stringify(payload || {}), signal: signal()
        });
        return decode(response);
    }

    async function get(path) {
        const response = await fetch(path, { method: 'GET', signal: signal() });
        return decode(response);
    }

    K.Api = {
        async available() {
            try {
                const health = await get('/api/health');
                return health.status === 'ok' && health.application === 'Axion';
            } catch {
                return false; // Standalone Axion.html has no local API.
            }
        },
        version() {
            return get('/api/health');
        },
        newDocument(type, name = 'Untitled', units = 'mm') {
            return post('/api/document/new', { type, name, units });
        },
        openDocument(path) {
            return post('/api/document/open', { path });
        },
        saveDocument(path) {
            return post('/api/document/save', { path });
        },
        command(command, args = {}) {
            return post('/api/command', { command, args });
        },
        rebuild(part, tolerance) {
            return post('/api/rebuild', { part, tolerance });
        },
        geometry() {
            return get('/api/geometry');
        },
        project(direction = 'top') {
            return post('/api/view/project', { direction });
        },
        section(origin, normal) {
            return post('/api/view/section', { origin, normal });
        }
    };
})(typeof globalThis !== 'undefined' ? globalThis : this);
