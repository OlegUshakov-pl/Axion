/* Run: node tests/part-parameters-ui.test.js — 4.4 Parameters panel. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','part-document','part-sketches','ui','fusion-ui','commands','part-ui'])require('../web/src/'+file+'.js');
const K=globalThis.Axion,results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(error){results.push({name,status:'failed',error:error.message});console.error('FAIL',name,'\n ',error.stack);}}

const base=()=>new K.PartDocument({version:1,
  parameters:[{name:'Width',expression:60,unit:'mm',comment:''},{name:'d1',expression:'Width/3',unit:'mm',comment:''}],
  features:[{id:'f1',type:'extrude',params:{sketch:'s1',distance:'Width/2'}}],
  sketches:[{id:'s1',dimensions:[{id:'d1',name:'d1',value:'Width/3',driving:true}],entities:[],constraints:[],projected:[]}]});

test('parametersView marks driving sketch dimensions as model rows',()=>{
  const rows=base().parametersView();
  assert.deepEqual(rows.map(r=>r.kind),['user','model']);
  assert.equal(rows.find(r=>r.name==='Width').unit,'mm');
});

test('editParameter updates expression and flags dependent features',()=>{
  const part=base();
  part.editParameter('Width','80','mm','plate width');
  assert.equal(part.scope().Width,80);
  assert.equal(part.parameters[0].comment,'plate width');
  assert.equal(part.features[0].status,'needs_rebuild');
  assert.equal(part.sketches[0].status,'needs_rebuild');
});

test('circular reference is rejected without changing the table',()=>{
  const part=base();
  part.editParameter('B',1); part.editParameter('C','B');
  assert.throws(()=>part.editParameter('B','C'),/cycle|parameter/i);
  assert.equal(part.parameters.find(r=>r.name==='B').expression,1);
});

test('renameParameter updates feature and sketch references',()=>{
  const part=base();
  part.renameParameter('Width','W');
  assert.equal(part.features[0].params.distance,'W/2');
  assert.equal(part.sketches[0].dimensions[0].value,'W/3');
  assert.equal(part.parameters[0].name,'W');
});

test('parameter dialog renders Name/Value/Expression/Unit and rebuilds on submit',()=>{
  function App(){}
  App.prototype.run=async function(){};
  App.prototype.partSnapshot=function(){};
  App.prototype.toast=function(){};
  K.installPartUI(App);
  const app=new App(),part=base();
  app.ensurePart=()=>part;
  app.partRebuild=function(){this.rebuilt=true;return {then:fn=>{fn();}};};
  app.doc={part:{},selected:()=>[]};
  let captured=null;
  app.dialog=capturedDialog=>{captured=capturedDialog;};
  app.partParameterDialog();
  assert.ok(captured.html.includes('Expression')&&captured.html.includes('Unit'));
  assert.ok(captured.html.includes('name="expression0"'));
  assert.ok(captured.html.includes('newName'));
  captured.onSubmit({expression0:'100',unit0:'mm',comment0:'',rename0:'',expression1:'100/3',unit1:'mm',comment1:'',rename1:'',newName:'Depth',newExpression:'5',newUnit:'mm',newComment:''});
  assert.equal(app.rebuilt,true);
  assert.equal(part.scope().Width,100);
  assert.equal(part.scope().Depth,5);
});

const failed=results.filter(item=>item.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-parameters-ui-results.json'),JSON.stringify(
  {suite:'Part parameters panel',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Parameters UI: ${results.length-failed} passed, ${failed} failed`);
process.exitCode=failed>0?1:0;
