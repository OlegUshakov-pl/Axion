/* Axion — client-side container for the native .axprt / .axasm / .axdrw files.
 *
 * This module only packages and unpacks the ZIP container described in
 * docs/FORMATS.md. It contains no geometry, feature or solver logic: the
 * payload is the editor's ordinary serializable document, and the Python core
 * is the authority for the schema. The layout below deliberately mirrors
 * axion/core/formats/common.py so standalone Axion.html can save and open
 * native files without the local server.
 */
(function (root) {
    'use strict';
    const K = root.Axion = root.Axion || {};

    const FORMAT = 'axion';
    const APPLICATION = 'Axion';
    const SCHEMA_VERSION = 1;
    const MANIFEST_ENTRY = 'manifest.json';
    const DOCUMENT_ENTRY = 'document.json';
    const MAX_PAYLOAD_BYTES = 256 * 1024 * 1024;
    const TYPE_TO_EXTENSION = { part: '.axprt', assembly: '.axasm', drawing: '.axdrw' };
    const EXTENSION_TO_TYPE = { '.axprt': 'part', '.axasm': 'assembly', '.axdrw': 'drawing' };
    const ANNOTATION_TYPES = new Set(['TEXT', 'MTEXT', 'DIMENSION', 'DIMALIGNED', 'HATCH',
        'LEADER', 'POSITION', 'TABLE', 'ATTDEF', 'ATTRIB']);

    /* CRC-32 (IEEE 802.3), built once. */
    const CRC_TABLE = (() => {
        const table = new Uint32Array(256);
        for (let n = 0; n < 256; n++) {
            let c = n;
            for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
            table[n] = c >>> 0;
        }
        return table;
    })();
    function crc32(bytes) {
        let crc = 0xFFFFFFFF;
        for (let i = 0; i < bytes.length; i++) crc = CRC_TABLE[(crc ^ bytes[i]) & 0xFF] ^ (crc >>> 8);
        return (crc ^ 0xFFFFFFFF) >>> 0;
    }

    const encoder = new TextEncoder();
    const decoder = new TextDecoder('utf-8');
    const u16 = value => value & 0xFFFF;
    function write16(view, offset, value) { view.setUint16(offset, value, true); }
    function write32(view, offset, value) { view.setUint32(offset, value >>> 0, true); }

    function dosDateTime(date) {
        const time = (date.getHours() & 31) << 11 | (date.getMinutes() & 63) << 5 | (date.getSeconds() / 2 & 31);
        const day = ((date.getFullYear() - 1980) & 127) << 9 | ((date.getMonth() + 1) & 15) << 5 | (date.getDate() & 31);
        return { time: time & 0xFFFF, date: Math.max(day, 0x21) & 0xFFFF };
    }

    function concat(parts) {
        let length = 0;
        for (const part of parts) length += part.length;
        const result = new Uint8Array(length);
        let offset = 0;
        for (const part of parts) { result.set(part, offset); offset += part.length; }
        return result;
    }

    /* Minimal ZIP writer using stored (uncompressed) entries. Native payloads
       are JSON, and browsers can write a 64 MiB archive without a compressor. */
    function zip(entries, when) {
        const { time, date } = dosDateTime(when);
        const locals = [], centrals = [];
        let offset = 0;
        for (const entry of entries) {
            const name = encoder.encode(entry.name);
            const data = entry.data;
            const crc = crc32(data);
            const local = new Uint8Array(30 + name.length + data.length);
            const lv = new DataView(local.buffer);
            write32(lv, 0, 0x04034B50); write16(lv, 4, 20); write16(lv, 6, 0x0800);
            write16(lv, 8, 0); write16(lv, 10, time); write16(lv, 12, date);
            write32(lv, 14, crc); write32(lv, 18, data.length); write32(lv, 22, data.length);
            write16(lv, 26, name.length); write16(lv, 28, 0);
            local.set(name, 30); local.set(data, 30 + name.length);
            locals.push(local);

            const central = new Uint8Array(46 + name.length);
            const cv = new DataView(central.buffer);
            write32(cv, 0, 0x02014B50); write16(cv, 4, 20); write16(cv, 6, 20);
            write16(cv, 8, 0x0800); write16(cv, 10, 0); write16(cv, 12, time); write16(cv, 14, date);
            write32(cv, 16, crc); write32(cv, 20, data.length); write32(cv, 24, data.length);
            write16(cv, 28, name.length); write16(cv, 30, 0); write16(cv, 32, 0);
            write16(cv, 34, 0); write16(cv, 36, 0); write32(cv, 38, 0); write32(cv, 42, offset);
            central.set(name, 46);
            centrals.push(central);
            offset += local.length;
        }
        const centralSize = centrals.reduce((n, c) => n + c.length, 0);
        const end = new Uint8Array(22);
        const ev = new DataView(end.buffer);
        write32(ev, 0, 0x06054B50); write16(ev, 4, 0); write16(ev, 6, 0);
        write16(ev, 8, entries.length); write16(ev, 10, entries.length);
        write32(ev, 12, centralSize); write32(ev, 16, offset); write16(ev, 20, 0);
        return concat([...locals, ...centrals, end]);
    }

    async function inflateRaw(bytes) {
        if (typeof DecompressionStream === 'undefined')
            throw Error('Opening compressed Axion files requires a browser with DecompressionStream support.');
        const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
        return new Uint8Array(await new Response(stream).arrayBuffer());
    }

    async function unzip(bytes) {
        const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
        let eocd = -1;
        for (let i = bytes.length - 22; i >= 0; i--) {
            if (view.getUint32(i, true) === 0x06054B50) { eocd = i; break; }
        }
        if (eocd < 0) throw Error('The file is not a valid Axion ZIP document.');
        const count = view.getUint16(eocd + 10, true);
        let cursor = view.getUint32(eocd + 16, true);
        const entries = new Map();
        for (let index = 0; index < count; index++) {
            if (cursor + 46 > bytes.length || view.getUint32(cursor, true) !== 0x02014B50)
                throw Error('The Axion document has a damaged central directory.');
            const method = view.getUint16(cursor + 10, true);
            const compressedSize = view.getUint32(cursor + 20, true);
            const nameLength = view.getUint16(cursor + 28, true);
            const extraLength = view.getUint16(cursor + 30, true);
            const commentLength = view.getUint16(cursor + 32, true);
            const localOffset = view.getUint32(cursor + 42, true);
            const name = decoder.decode(bytes.subarray(cursor + 46, cursor + 46 + nameLength));
            if (localOffset + 30 > bytes.length || view.getUint32(localOffset, true) !== 0x04034B50)
                throw Error('The Axion document has a damaged file entry: ' + name + '.');
            const localNameLength = view.getUint16(localOffset + 26, true);
            const localExtraLength = view.getUint16(localOffset + 28, true);
            const start = localOffset + 30 + localNameLength + localExtraLength;
            const raw = bytes.subarray(start, start + compressedSize);
            entries.set(name, method === 0 ? raw : await inflateRaw(raw));
            cursor += 46 + nameLength + extraLength + commentLength;
        }
        return entries;
    }

    function uuid() {
        if (globalThis.crypto && typeof globalThis.crypto.randomUUID === 'function')
            return globalThis.crypto.randomUUID();
        return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
            const r = Math.random() * 16 | 0, v = c === 'x' ? r : (r & 0x3 | 0x8);
            return v.toString(16);
        });
    }

    function normalizedType(type, legacy) {
        const declared = legacy && legacy.documentType;
        const value = type || declared || 'drawing2d';
        if (value === 'drawing2d' || value === 'drawing') return 'drawing';
        if (value === 'part' || value === 'assembly') return value;
        throw Error('Unsupported document type for a native file: ' + value + '.');
    }

    /* Build the `data` payload expected by axion.core. `legacy` keeps the full
       editor document so every field survives a round trip. */
    function payloadFor(legacy, type) {
        const production = legacy.production || {};
        const spatial = production.spatial || {};
        const part = legacy.part || {};
        const entities = Array.isArray(legacy.entities) ? legacy.entities : [];
        const data = {
            sheets: Array.isArray(production.sheets || production.layouts) ? (production.sheets || production.layouts) : [],
            views: Array.isArray(production.views) ? production.views : [],
            entities,
            layers: Array.isArray(legacy.layers) ? legacy.layers : [],
            annotations: entities.filter(e => e && ANNOTATION_TYPES.has(e.type)),
            production,
            camera: legacy.camera || null,
            sourceDocument: legacy.sourceDocument || null,
            features: Array.isArray(part.features) ? part.features : [],
            sketches: Array.isArray(part.sketches) ? part.sketches : [],
            parameters: Array.isArray(part.parameters) ? part.parameters : [],
            bodies: entities.filter(e => e && e.solid != null),
            workFeatures: Array.isArray(part.workFeatures) ? part.workFeatures : [],
            components: entities.filter(e => e && (e.type === 'INSERT' || e.part != null)),
            constraints: Array.isArray(spatial.constraints) ? spatial.constraints : [],
            legacy
        };
        if (type === 'part') {
            delete data.components; delete data.constraints;
        } else if (type === 'assembly') {
            delete data.features; delete data.sketches; delete data.workFeatures;
        }
        return data;
    }

    function jsonBytes(value) { return encoder.encode(JSON.stringify(value, null, 2) + '\n'); }

    function pack(legacy, options = {}) {
        if (!legacy || typeof legacy !== 'object') throw Error('A native file needs a serialized document.');
        const type = normalizedType(options.type, legacy);
        const now = new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
        const id = options.uuid || legacy.uuid || uuid();
        const name = String(options.name || legacy.name || 'Untitled');
        const units = String(options.units || legacy.units || 'mm');
        const manifest = {
            format: FORMAT, type, schemaVersion: SCHEMA_VERSION, uuid: id, units,
            created: options.created || now, modified: options.modified || now,
            application: APPLICATION, applicationVersion: root.AXION_VERSION || '0.1.0'
        };
        const document = {
            uuid: id, name, units, metadata: legacy.metadata || { title: '', author: '', description: '', custom: {} },
            schemaVersion: SCHEMA_VERSION, created: manifest.created, modified: manifest.modified,
            documentType: type, data: payloadFor(legacy, type)
        };
        const bytes = zip([
            { name: MANIFEST_ENTRY, data: jsonBytes(manifest) },
            { name: DOCUMENT_ENTRY, data: jsonBytes(document) }
        ], new Date(manifest.modified));
        if (bytes.length > MAX_PAYLOAD_BYTES) throw Error('The native document exceeds the 256 MiB safety limit.');
        return bytes;
    }

    async function unpack(bytes) {
        if (!(bytes instanceof Uint8Array) && !(bytes instanceof ArrayBuffer))
            throw Error('openNative expects the bytes of an Axion document.');
        const data = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
        if (data.length > MAX_PAYLOAD_BYTES) throw Error('The native document exceeds the 256 MiB safety limit.');
        const entries = await unzip(data);
        const manifestEntry = entries.get(MANIFEST_ENTRY), documentEntry = entries.get(DOCUMENT_ENTRY);
        if (!manifestEntry || !documentEntry) throw Error('The file is missing manifest.json or document.json.');
        let manifest, document;
        try {
            manifest = JSON.parse(decoder.decode(manifestEntry));
            document = JSON.parse(decoder.decode(documentEntry));
        } catch (error) {
            throw Error('Invalid JSON in the Axion document: ' + error.message);
        }
        if (!manifest || manifest.format !== FORMAT) throw Error('This is not an Axion document (missing axion format).');
        if (!TYPE_TO_EXTENSION[manifest.type]) throw Error('Unknown document type: ' + manifest.type + '.');
        if (manifest.schemaVersion > SCHEMA_VERSION)
            throw Error('Document schema version ' + manifest.schemaVersion + ' is newer than this application supports.');
        if (document.documentType && document.documentType !== manifest.type)
            throw Error('manifest.type does not match document.json.');
        const payload = document.data || {};
        const legacy = payload.legacy;
        if (!legacy || typeof legacy !== 'object') throw Error('The document has no editable Axion record.');
        return {
            legacy: {
                ...legacy,
                format: 'kestrel-cad', version: 4,
                documentType: manifest.type === 'drawing' ? (legacy.documentType || 'drawing') : manifest.type,
                name: document.name || legacy.name || 'Untitled',
                units: document.units || legacy.units || 'mm'
            },
            info: {
                type: manifest.type, uuid: manifest.uuid, name: document.name || legacy.name,
                units: document.units || legacy.units, applicationVersion: manifest.applicationVersion || null
            }
        };
    }

    function extensionFor(type) { return TYPE_TO_EXTENSION[type === 'drawing2d' ? 'drawing' : type] || '.axdrw'; }
    function isNative(name) { return !!EXTENSION_TO_TYPE[String(name || '').toLowerCase().match(/\.[^.]+$/)?.[0]]; }
    function typeForExtension(name) {
        const match = String(name || '').toLowerCase().match(/\.[^.]+$/);
        return match ? EXTENSION_TO_TYPE[match[0]] || null : null;
    }

    K.NativeFormat = {
        FORMAT, SCHEMA_VERSION, TYPE_TO_EXTENSION, EXTENSION_TO_TYPE,
        extensionFor, isNative, typeForExtension, pack, unpack, zip, unzip, crc32, newUuid: uuid
    };
    if (typeof module !== 'undefined' && module.exports) module.exports = K.NativeFormat;
})(typeof globalThis !== 'undefined' ? globalThis : this);
