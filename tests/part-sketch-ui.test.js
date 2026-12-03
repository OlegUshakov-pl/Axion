/* Run: node tests/part-sketch-ui.test.js — sketch editor plane helpers and command. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','part-document','part-sketches','ui','commands','part-sketch-ui'])require('../web/src/'+file+'.js');
const K=globalThis.Axion,results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(error){results.push({name,status:'failed',error:error.message});console.error('FAIL',name,error.stack);}}

test('editor plane helpers round-trip local and world coordinates',()=>{
  const E=K.PartSketchEditor;
  for(const plane of [{type:'xy'},{type:'xz'},{type:'yz'},{type:'workplane',origin:[0,0,10],x:[1,0,0],y:[0,1,0]}]){
    const local=[12,-7];
    const world=E.toWorld(plane,local);
    const back=E.toLocal(plane,world);
    for(let i=0;i<2;i++)assert.ok(Math.abs(back[i]-local[i])<1e-9,`${JSON.stringify(plane)} ${back}`);
  }
  assert.deepEqual(E.toWorld({type:'xy'},[3,4]),[3,4,0]);
  assert.deepEqual(E.toWorld({type:'xz'},[3,4]),[3,0,-4]); /* XZ normal +Y */
  assert.deepEqual(E.toWorld({type:'yz'},[3,4]),[0,3,4]);
});

test('editor command and installer reuse the shared registry',()=>{
  const command=K.UI.get('part-sketch-edit');
  assert.equal(command.id,'part-sketch-edit');
  assert.ok(command.description.length>10);
  function App(){}
  App.prototype.run=async function(id){return 'legacy:'+id;};
  globalThis.window=globalThis;
  K.installPartSketchUI(App);
  const app=new App();
  return app.run('fit').then(value=>assert.equal(value,'legacy:fit'));
});

const failed=results.filter(item=>item.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-sketch-ui-results.json'),JSON.stringify(
  {suite:'part sketch editor helpers',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Part sketch editor: ${results.length-failed} passed, ${failed} failed`);
process.exitCode=failed>0?1:0;
