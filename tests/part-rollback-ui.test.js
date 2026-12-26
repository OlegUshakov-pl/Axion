/* Run: node tests/part-rollback-ui.test.js — 4.3 End-of-Part rollback / suppression UI. */
'use strict';
const assert=require('node:assert/strict');
const listeners={};
const nodes={};
globalThis.document={
  querySelector:selector=>nodes[selector]||(nodes[selector]={innerHTML:'',textContent:''}),
  addEventListener:(name,fn)=>((listeners[name]||=[]).push(fn)),
  querySelectorAll:()=>[],
};
for(const file of ['math','geometry','model','csg','exchange','production','constraints','part-document','part-sketches','ui','fusion-ui','commands','part-ui'])require('../web/src/'+file+'.js');
const K=globalThis.Axion,U=K.UI,results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(error){results.push({name,status:'failed',error:error.message});console.error('FAIL',name,'\n ',error.stack);}}

const FEATURES=[
  {id:'s1',type:'sketch',name:'Sketch',params:{}},
  {id:'pad',type:'extrude',name:'Pad',params:{sketch:'s1',distance:10}},
  {id:'hole',type:'hole',name:'Hole',params:{sketch:'s1',body:'pad'}},
];
const part=()=>new K.PartDocument({version:1,features:FEATURES.map(f=>({...f,params:{...f.params}}))});

function App(){}
App.prototype.run=async function(id){return id;};
App.prototype.refresh=function(){};
App.prototype.toast=function(message){this.lastToast=message;};
App.prototype.partSnapshot=function(){};
App.prototype.partRebuild=function(){this.rebuilt=true;return Promise.resolve({});};
App.prototype.selectionChanged=function(){};
K.installPartUI(App);

test('End-of-Part marker is draggable and rendered at the rollback position',()=>{
  const app=new App();
  app.doc={part:{},selected:()=>[]};
  const p=part();p.setRollback(2);
  app.ensurePart=()=>p;
  app.refreshTimeline();
  const html=nodes['#timeline-items'].innerHTML;
  assert.ok(html.includes('data-rollback="marker"'));
  assert.ok(html.includes('draggable="true"'));
  const marker=html.indexOf('data-rollback="marker"');
  assert.ok(marker>html.indexOf('data-feature="pad"'));
  assert.ok(marker<html.indexOf('data-feature="hole"'));
});

test('Browser tree exposes suppression action for every feature',()=>{
  function BrowserApp(){}
  BrowserApp.prototype.renderBrowserTree=function(){return '<div></div>';};
  K.installPartUI(BrowserApp);
  const app=new BrowserApp();
  app.doc={part:{},selected:()=>[]};
  const p=part();p.result={bodies:[],features:[]};
  app.ensurePart=()=>p;
  const html=app.renderBrowserTree();
  assert.ok(html.includes('data-browser-toggle="part-features"'));
  assert.equal((html.match(/data-part-feature-action="suppress"/g)||[]).length,3);
});

test('dropping End-of-Part on a feature sets rollback and rebuilds',()=>{
  const app=new App();
  const p=part();p.setRollback(3);
  app.doc={part:{rollbackIndex:3},selected:()=>[]};
  app.ensurePart=()=>p;
  app.partRebuild=()=>{app.rebuilt=true;return Promise.resolve({});};
  globalThis.axion=app;
  const drag=listeners.dragstart.at(-1);
  const marker={closest:sel=>sel==='[data-rollback]'?{dataset:{rollback:'marker'}}:null};
  drag({target:marker,dataTransfer:{effectAllowed:''}});
  const target={closest:sel=>sel==='#timeline [data-feature]'?{dataset:{feature:'pad'}}:null};
  const drop=listeners.drop.at(-1);
  drop({target,preventDefault(){}});
  assert.equal(p.rollbackIndex,2);
  assert.equal(app.rebuilt,true);
});

test('illegal reorder is rejected with an actionable reason',()=>{
  const p=part();
  assert.match(p.canMove('pad',0),/depends on it/);
  assert.throws(()=>p.move('pad',0),/depends on it/);
  assert.deepEqual(p.features.map(f=>f.id),['s1','pad','hole']);
  assert.equal(p.canMove('s1',0),null);
});

test('suppression in Browser and Timeline stays in sync through one PartDocument',()=>{
  const app=new App();
  const p=part();
  app.doc={part:{},selected:()=>[]};
  app.ensurePart=()=>p;
  app.result={bodies:[],features:[]};
  app.refreshTimeline();
  const html=nodes['#timeline-items'].innerHTML;
  assert.ok(html.includes('data-feature="hole"'));
  p.setSuppressed('hole',true);
  assert.equal(p.feature('hole').suppressed,true);
  p.result={bodies:[],features:[{id:'hole',status:'skipped'}]};
  app.refreshTimeline();
  assert.match(nodes['#timeline-items'].innerHTML,/class="timeline-item skipped"/);
  p.setSuppressed('hole',false);
  assert.equal(p.feature('hole').suppressed,false);
});

const failed=results.filter(item=>item.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-rollback-ui-results.json'),JSON.stringify(
  {suite:'End-of-Part rollback UI',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Rollback UI: ${results.length-failed} passed, ${failed} failed`);
process.exitCode=failed>0?1:0;
