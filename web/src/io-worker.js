'use strict';
importScripts('math.js', 'geometry.js', 'model.js', 'exchange.js', 'production.js','kernel.js', 'constraints.js','spatial-constraints.js','dynamic-blocks.js','fonts.js','unicode-bidi.js','mtext.js','source-document.js','productivity.js','fields.js');
self.onmessage = event => { const { id, action, payload, name } = event.data; try {
    const result = action === 'parse-dxf' ? Axion.Exchange.parseDXF(payload, name) : action === 'write-dxf' ? Axion.Exchange.writeDXF(payload) : action === 'preserve-dxf' ? Axion.SourceDocument.exportPreserved(payload) : action === 'binary-dxf' ? Axion.SourceDocument.toBinary(Axion.Exchange.writeDXF(payload)) : null;
    if (result === null)
        throw Error('Unknown worker action.');
    self.postMessage({ id, result });
}
catch (error) {
    self.postMessage({ id, error: error.message });
} };
