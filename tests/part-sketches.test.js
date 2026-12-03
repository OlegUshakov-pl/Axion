/* Run: node tests/part-sketches.test.js — editable part sketch records. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','part-document','part-sketches'])require('../web/src/'+file+'.js');
const K=globalThis.Kestrel,PartDocument=K.PartDocument,results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(error){results.push({name,status:'failed',error:error.message});console.error('FAIL',name,'\n ',error.stack);}}
const part=()=>new PartDocument({version:1,parameters:[{name:'w',expression:60},{name:'h',expression:40}],features:[]});

test('sketch records store a plane, entities, constraints and projections',()=>{
  const doc=part(),id=doc.addSketch(K.PartDocument.PLANES.xy,'Plate profile');
  assert.equal(id,'sk1');
  assert.deepEqual(doc.sketch(id).plane,{type:'xy'});
  assert.equal(doc.addSketchEntity(id,{type:'line',points:[[0,0,0],['w',0,0]]}),'e1');
  assert.equal(doc.sketch(id).entities[0].type,'LINE');
  assert.equal(doc.addSketchEntity(id,{type:'circle',center:['w/2','h/2',0],radius:5}),'e2');
  doc.addSketchConstraint(id,{type:'distance',a:{entity:'e1'},b:{entity:'e2'},value:60},'d1c');
  const name=doc.dimension(id,'d1c');
  assert.equal(name,'d1');
  assert.equal(doc.sketch(id).constraints[0].value,'d1');
  assert.equal(doc.scope().d1,60);
  assert.deepEqual(doc.serialize(),new PartDocument(doc.serialize()).serialize());
});

test('dimension names stay unique across sketches and reuse an explicit name',()=>{
  const doc=part(),first=doc.addSketch(K.PartDocument.PLANES.xy,'A'),second=doc.addSketch(K.PartDocument.PLANES.xz,'B');
  doc.addSketchConstraint(first,{type:'radius',a:{entity:'e1'},value:4});
  doc.addSketchConstraint(second,{type:'radius',a:{entity:'e2'},value:7});
  assert.equal(doc.dimension(first,'c1'),'d1');
  assert.equal(doc.dimension(second,'c1'),'d2');
  assert.equal(doc.dimension(second,'c1','thickness'),'thickness');
  assert.equal(doc.parameters.filter(row=>row.name==='thickness').length,1);
  assert.equal(doc.scope().d2,7);
});

test('projected geometry and profile references are recorded literally',()=>{
  const doc=part(),id=doc.addSketch(K.PartDocument.PLANES.xy);
  const reference={kind:'edge',id:'e-a1b2c3d4e5',fingerprint:{type:'LINE',center:[60,0,5]},body:'Plate'};
  assert.equal(doc.projectGeometry(id,reference),reference.id);
  assert.deepEqual(doc.sketch(id).projected[0],reference);
  assert.deepEqual(doc.profileRef(id,1),{sketch:id,profile:1});
  const feature=doc.add('extrude',doc.profileRef(id,0),'Plate');
  assert.deepEqual(doc.feature(feature).params,{sketch:id,profile:0});
});

test('sketch edits remove dependent constraints and reject invalid records',()=>{
  const doc=part(),id=doc.addSketch(K.PartDocument.PLANES.yz);
  doc.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[1,0,0]]},'l1');
  doc.addSketchConstraint(id,{type:'horizontal',a:{entity:'l1'}},'h1');
  assert.throws(()=>doc.addSketch(K.PartDocument.PLANES.xy,'dup',id),/Duplicate/);
  assert.throws(()=>doc.addSketchEntity(id,{type:'PYTHON'}),/Unsupported/);
  assert.throws(()=>doc.projectGeometry(id,{kind:'vertex'}),/Invalid/);
  doc.removeSketchEntity(id,'l1');
  assert.equal(doc.sketch(id).entities.length,0);
  assert.equal(doc.sketch(id).constraints.length,0);
  doc.setSketchPlane(id,{type:'workplane',origin:[0,0,5],x:[1,0,0],y:[0,1,0]});
  assert.equal(doc.sketch(id).plane.type,'workplane');
  doc.removeSketch(id);
  assert.equal(doc.sketches.length,0);
});

test('a sketch is solved on its own plane with the existing solver',()=>{
  const doc=new PartDocument({version:1,parameters:[{name:'d1',expression:2}],features:[]});
  const id=doc.addSketch(K.PartDocument.PLANES.xy,'Constrained');
  doc.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[3,4,0]]},'l1');
  doc.addSketchEntity(id,{type:'CIRCLE',center:[10,10,0],radius:1},'c1');
  doc.addSketchConstraint(id,{type:'coincident',a:{entity:'l1',point:1},b:{entity:'c1',point:'center'}},'join');
  doc.addSketchConstraint(id,{type:'horizontal',a:{entity:'l1'}},'flat');
  doc.addSketchConstraint(id,{type:'radius',a:{entity:'c1'},value:'d1'},'radius');
  const report=doc.solveSketch(id);
  assert.equal(report.converged,true,JSON.stringify(report));
  const line=doc.sketch(id).entities.find(entity=>entity.id==='l1');
  const circle=doc.sketch(id).entities.find(entity=>entity.id==='c1');
  assert.ok(Math.abs(line.points[1][1]-line.points[0][1])<1e-6);
  for(let axis=0;axis<3;axis++)assert.ok(Math.abs(circle.center[axis]-line.points[1][axis])<1e-6);
  assert.ok(Math.abs(circle.radius-2)<1e-6);
});

const failed=results.filter(item=>item.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-sketches-results.json'),JSON.stringify(
  {suite:'parametric part sketch editor',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Part sketches client: ${results.length-failed} passed, ${failed} failed`);
process.exitCode=failed>0?1:0;
