/* Run: node tests/assembly-core-ui.test.js — assembly Browser + solve client. */
'use strict';
const assert=require('node:assert/strict');
const listeners={};
globalThis.document={addEventListener:(name,fn)=>((listeners[name]||=[]).push(fn))};
for(const file of ['math','geometry','model','csg','exchange','production','constraints','ui','assembly-core-ui'])require('../web/src/'+file+'.js');
const K=globalThis.Axion,U=K.UI,results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(error){results.push({name,status:'failed',error:error.message});console.error('FAIL',name,'\n ',error.stack);}}

function App(){}
App.prototype.renderBrowserTree=function(){return '<div></div>';};
App.prototype.invalidate=function(){this.invalidated=true;};
App.prototype.refresh=function(){};
K.installAssemblyCoreUI(App);

const doc=()=>({type:'assembly',name:'Asm',components:[
  {id:'plate',name:'Plate',grounded:true,status:'ok',source:{type:'part',path:'plate.axprt'}},
  {id:'pin',name:'Pin',status:'ok',source:{type:'part',path:'pin.axprt'}},
  {id:'sub',name:'Sub',status:'ok',source:{type:'assembly',path:'sub.axasm'}},
],constraints:[{id:'seat',type:'concentric'}],serialize(){return JSON.parse(JSON.stringify(this));}});

test('Browser shows components, constraints and subassemblies with Ground controls',()=>{
  const app=new App();app.doc=doc();
  const html=app.renderBrowserTree();
  assert.ok(html.includes('data-assembly-component="plate"'));
  assert.ok(html.includes('data-assembly-action="ground"'));
  assert.ok(html.includes('data-browser-toggle="assembly-constraints"'));
  assert.ok(html.includes('data-browser-toggle="assembly-subassemblies"'));
  assert.ok(html.includes('Ground'));
});

test('Ground button toggles state through one document',()=>{
  const app=new App();app.doc=doc();globalThis.axion=app;
  const click=listeners.click.at(-1);
  click({target:{closest:selector=>selector==='[data-assembly-action="ground"]'?{dataset:{component:'pin'}}:null}});
  assert.equal(app.doc.components[1].grounded,true);
  assert.equal(app.invalidated,true);
});

test('assemblySolve posts the assembly and caches transforms',()=>{
  const app=new App();app.doc=doc();
  const report={status:'ok',transforms:{pin:[1,0,0,10,0,1,0,0,0,0,1,0,0,0,0,1]}};
  globalThis.fetch=(url,options)=>{
    assert.equal(url,'/api/assembly/solve');
    assert.deepEqual(JSON.parse(options.body).assembly.components.length,3);
    return Promise.resolve({ok:true,json:()=>Promise.resolve(report)});
  };
  return app.assemblySolve().then(value=>{
    assert.equal(value.status,'ok');
    assert.deepEqual(app.doc.components[1].transform,report.transforms.pin);
  });
});

const failed=results.filter(item=>item.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','assembly-core-ui-results.json'),JSON.stringify(
  {suite:'Assembly core UI',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Assembly UI: ${results.length-failed} passed, ${failed} failed`);
process.exitCode=failed>0?1:0;
