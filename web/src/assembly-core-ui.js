/* Axion — assembly Browser, Ground, constraint solve and BOM actions.
   Thin client: geometry/constraint solving happens in axion.core via /api. */
(function (root) {
  'use strict';
  const K = root.Axion || (root.Axion = {});
  const esc = value => String(value == null ? '' : value).replace(/[&<>"']/g,
    char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);

  function installAssemblyCoreUI(App) {
    const proto = App.prototype;
    const baseBrowser = proto.renderBrowserTree;
    proto.renderBrowserTree = function (query = '') {
      const html = baseBrowser.call(this, query);
      const doc = this.doc;
      if (!doc || (doc.type || doc.documentType) !== 'assembly') return html;
      const components = doc.components || [];
      const constraints = doc.constraints || [];
      const subassemblies = components.filter(item => item.source && item.source.type === 'assembly');
      const section = (id, label, rows) => `<div class="browser-section"><button class="browser-section-head" data-browser-toggle="${id}">${label}<small>${rows.length}</small></button><div class="browser-children">${rows.join('') || '<div class="empty-explorer">None.</div>'}</div></div>`;
      const componentRows = components.map(item => {
        const icon = item.status === 'broken_link' ? '!' : item.grounded ? 'lock' : 'solid';
        return `<div class="browser-row browser-view" data-assembly-component="${esc(item.id)}">${K.UI.icon(icon)}<span>${esc(item.name || item.id)}</span><small>${esc(item.status || 'ok')}</small><button data-assembly-action="ground" data-component="${esc(item.id)}" title="Toggle Ground">${item.grounded ? 'Unlock' : 'Ground'}</button></div>`;
      });
      const constraintRows = constraints.map(item => `<div class="browser-row browser-view">${K.UI.icon('link')}<span>${esc(item.type)}</span><small>${esc(item.id)}</small></div>`);
      return html.replace(/<\/div>\s*$/, section('assembly-components', 'Components', componentRows)
        + section('assembly-constraints', 'Constraints', constraintRows)
        + section('assembly-subassemblies', 'Subassemblies', subassemblies.map(item => `<div class="browser-row">${K.UI.icon('assembly')}<span>${esc(item.name || item.id)}</span></div>`))
        + '</div>');
    };

    proto.assemblySolve = async function () {
      const response = await fetch('/api/assembly/solve', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ assembly: this.doc.serialize() }),
      });
      if (!response.ok) throw Error('Assembly solve failed (' + response.status + ').');
      const report = await response.json();
      this.doc.spatialReport = report;
      if (report && report.transforms) {
        for (const component of this.doc.components || []) {
          if (report.transforms[component.id]) component.transform = report.transforms[component.id];
        }
      }
      this.invalidate();
      return report;
    };

    if (typeof document !== 'undefined') document.addEventListener('click', event => {
      const button = event.target.closest('[data-assembly-action="ground"]');
      const app = root.axion;
      if (!button || !app || !app.doc || (app.doc.type || app.doc.documentType) !== 'assembly') return;
      const component = (app.doc.components || []).find(item => item.id === button.dataset.component);
      if (!component) return;
      component.grounded = !component.grounded;
      app.invalidate();
      app.refresh && app.refresh();
    });
  }

  K.installAssemblyCoreUI = installAssemblyCoreUI;
  K.AssemblyCoreUI = { installAssemblyCoreUI };
  if (typeof module !== 'undefined' && module.exports) module.exports = K.AssemblyCoreUI;
})(typeof globalThis !== 'undefined' ? globalThis : this);
