/* Run: node tests/part-ui.test.js — part ribbon commands and panel field mapping. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','part-document','part-sketches','ui','fusion-ui','commands','part-ui'])require('../web/src/'+file+'.js');
const K=globalThis.Axion,U=K.UI,results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(error){results.push({name,status:'failed',error:error.message});console.error('FAIL',name,'\n ',error.stack);}}

test('part commands and the PART ribbon group reuse the existing registry',()=>{
  for(const id of ['part-new','part-sketch','part-extrude','part-revolve','part-hole','part-fillet','part-chamfer','part-shell','part-pattern','part-mirror','part-sweep','part-loft','part-rebuild','part-parameters','part-select-body','part-select-face','part-select-edge','part-select-vertex']){
    const command=U.get(id);
    assert.equal(command.id,id);
    assert.ok(command.description.length>10&&command.icon,id);
  }
  assert.ok(U.groups.PART.some(g=>g.name==='CREATE'&&g.large.includes('part-extrude')));
  assert.ok(U.groups.PART.some(g=>g.name==='MODIFY'&&g.large.includes('part-fillet')));
  assert.ok(U.groups.PART.some(g=>g.name==='SELECT'&&g.columns.flat().includes('part-select-face')));
  assert.ok(U.tabOrder.includes('PART'));
});

test('installPartUI wraps run and installs reusable panel helpers',()=>{
  function App(){}
  App.prototype.run=async function(id){return 'legacy:'+id;};
  K.installPartUI(App);
  for(const name of ['ensurePart','partRebuild','partFields','readPartFields','attachPartPanel','partFeaturePanel','partParameterDialog'])
    assert.equal(typeof App.prototype[name],'function',name);
  const app=new App();
  return app.run('fit').then(value=>assert.equal(value,'legacy:fit'));
});

test('named parameters reuse the existing expression scope',()=>{
  const part=new K.PartDocument({version:1,features:[]});
  part.setParameter('w',60);
  part.setParameter('half','w/2');
  assert.equal(part.scope().w,60);
  assert.equal(part.scope().half,30);
  assert.equal(part.resolve('w/2'),30);
});

test('feature names are editable without changing geometry, ids or parameters',()=>{
  const part=new K.PartDocument({version:1,features:[{id:'f1',type:'extrude',name:'Extrude',suppressed:false,params:{distance:10,operation:'new'}}]});
  part.update('f1',{name:'Base extrusion'});
  const feature=part.feature('f1');
  assert.equal(feature.id,'f1');
  assert.equal(feature.name,'Base extrusion');
  assert.equal(feature.type,'extrude');
  assert.equal(feature.params.distance,10);
  assert.equal(feature.suppressed,false);
  assert.equal(part.serialize().features[0].name,'Base extrusion');
});

test('feature fields parse parameters, topology references and work planes',()=>{
  function App(){}
  App.prototype.run=async()=>{};
  App.prototype.field=(name,label,value)=>`<div class="form-field"><label>${label}</label><input name="${name}" value="${value}"></div>`;
  K.installPartUI(App);
  const app=new App(),part=new K.PartDocument({version:1,sketches:[{id:'sk1',name:'Profile',plane:{type:'xy'},entities:[],constraints:[],projected:[]}],features:[]});
  app.ensurePart=()=>part;
  part.result={bodies:[{edges:[{id:'e-a1b2',fingerprint:{type:'LINE'}}],faces:[{id:'f-c3d4',fingerprint:{type:'PLANE'}}]}],features:[]};
  const html=app.partFields('part-extrude',{},part);
  assert.ok(html.html.includes('name="sketch"')&&html.html.includes('name="distance"'));
  const extrude=app.readPartFields('part-extrude',{sketch:'sk1',distance:'12',operation:'cut',profile:'0'},part);
  assert.equal(extrude.distance,12);
  assert.equal(extrude.operation,'cut');
  assert.deepEqual(extrude.vector,[0,0,12]);
  part.parameters.push({name:'w',expression:60});
  const expression=app.readPartFields('part-extrude',{sketch:'sk1',distance:'w/2',operation:'new',profile:'0'},part);
  assert.equal(expression.distance,'w/2');
  assert.deepEqual(expression.vector,[0,0,'w/2']);
  const fillet=app.readPartFields('part-fillet',{radius:'3',edges:'e-a1b2,7'},part);
  assert.deepEqual(fillet.edges,[{id:'e-a1b2',fingerprint:{type:'LINE'}},7]);
  const plane=app.readPartFields('part-workplane',{x:'1',y:'2',z:'30'},part);
  assert.deepEqual(plane.origin,[1,2,30]);
  assert.deepEqual(plane.x,[1,0,0]);
  assert.equal(plane.z,undefined);
});

test('part-fillet and part-chamfer switch the selection filter to edges',()=>{
  function App(){
    this.doc={part:null,name:'Test',selected:()=>[]};
    this.partSelectedRef={kind:'edge',entity:'b1',index:2};
  }
  App.prototype.ensurePart=function(){
    this.part=new K.PartDocument({version:1,features:[],sketches:[]});
    return this.part;
  };
  App.prototype.run=async()=>{};
  App.prototype.cancel=()=>{};
  App.prototype.refreshStatus=function(){this.statusSynced=this.selectionKind;};
  K.installPartUI(App);
  const app=new App();
  app.partFeaturePanel=function(id){this.opened=id;};
  K.Commands.dispatch(app,'part-fillet',[]);
  assert.equal(app.selectionKind,'edge');
  assert.equal(app.opened,'part-fillet');
  assert.equal(app.hoverFace,null);
  assert.equal(app.partSelectedRef.kind,'edge');
  const chamferApp=new App();
  chamferApp.partFeaturePanel=function(id){this.opened=id;};
  K.Commands.dispatch(chamferApp,'part-chamfer',[]);
  assert.equal(chamferApp.selectionKind,'edge');
  assert.equal(chamferApp.opened,'part-chamfer');
  const shellApp=new App();
  shellApp.partFeaturePanel=function(id){this.opened=id;};
  K.Commands.dispatch(shellApp,'part-shell',[]);
  assert.equal(shellApp.selectionKind,'face');
  assert.equal(shellApp.opened,'part-shell');
});

test('selection geometry becomes a sketch without touching the drawing',()=>{
  function App(){}
  App.prototype.run=async()=>{};
  K.installPartUI(App);
  const app=new App();
  app.doc={selected:()=>[{id:'l1',type:'LINE',points:[[0,0,0],[20,0,0]]},{id:'c1',type:'CIRCLE',center:[10,5,0],radius:3}],production:{ucs:{origin:[0,0,0],x:[1,0,0],y:[0,1,0]}}};
  const part=new K.PartDocument({version:1,features:[]});
  const id=app.partSelectionSketch(part);
  assert.equal(part.sketches.length,1);
  assert.deepEqual(part.sketches[0].entities.map(e=>e.id),['l1','c1']);
  assert.equal(part.sketches[0].plane.type,'workplane');
  assert.equal(id,'sk1');
});

const failed=results.filter(item=>item.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-ui-results.json'),JSON.stringify(
  {suite:'parametric part ribbon and panel',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Part UI: ${results.length-failed} passed, ${failed} failed`);
process.exitCode=failed>0?1:0;
