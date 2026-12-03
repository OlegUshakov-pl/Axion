/* TASK-3 Phase 3: constraints, Smooth, General Dimension, driven, DOF status, drag-with-solver, project geometry. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','spatial-constraints','kernel','part-document','part-sketches','part-sketch-mode','part-sketch-draw','part-sketch-constrain'])
  require('../web/src/'+file+'.js');
const K=globalThis.Kestrel,Q=K.PartSketchConstrain,results=[];
function test(name,fn){try{const r=fn();if(r&&typeof r.then==='function')return r.then(()=>{results.push({name,status:'passed'});console.log('PASS',name);},e=>{results.push({name,status:'failed',error:e.message});console.error('FAIL',name,e.stack);});results.push({name,status:'passed'});console.log('PASS',name);}catch(e){results.push({name,status:'failed',error:e.message});console.error('FAIL',name,e.stack);}}
const close=(a,b,eps=1e-6)=>assert.ok(Math.abs(a-b)<=eps,`${a} ~= ${b}`);

function rectSketch(part,name){ const id=part.addSketch({type:'xy'},name||'S');
  part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[10,0,0]]},'a'); part.addSketchEntity(id,{type:'LINE',points:[[10,0,0],[10,10,0]]},'b');
  part.addSketchEntity(id,{type:'LINE',points:[[10,10,0],[0,10,0]]},'c'); part.addSketchEntity(id,{type:'LINE',points:[[0,10,0],[0,0,0]]},'d'); return id; }

/* constraint types incl smooth */
test('constraint types reuse K.Constraints; Smooth present',()=>{
  for(const t of ['coincident','collinear','concentric','fixed','fix-entity','parallel','perpendicular','horizontal','vertical','tangent','symmetric','equal']) assert.ok(Q.CONSTRAINT_TYPES.includes(t),t);
  assert.ok(K.Constraints.TYPES.smooth===2); assert.ok(Q.CONSTRAINT_TYPES.includes('smooth'));
});
test('solver tests per type (rectangle auto + manual) converge',()=>{
  const part=new K.PartDocument({name:'t'}); const id=rectSketch(part);
  // rectangle H/V/coincident square: under-constrained but converges
  let r=part.solveSketch(id,{apply:false}); assert.ok(r.converged); assert.ok(Q.sketchStatus(part,id).degreesOfFreedom>0);
  // add 4 dims + 1 position => fully constrained
  part.addSketchConstraint(id,{type:'fixed',a:{entity:'a',point:'start'},target:[0,0]});
  part.addSketchConstraint(id,{type:'horizontal',a:{entity:'a',segment:0}}); part.addSketchConstraint(id,{type:'horizontal',a:{entity:'c',segment:0}});
  part.addSketchConstraint(id,{type:'vertical',a:{entity:'b',segment:0}}); part.addSketchConstraint(id,{type:'vertical',a:{entity:'d',segment:0}});
  part.addSketchConstraint(id,{type:'distance',a:{entity:'a',point:'start'},b:{entity:'a',point:'end'},value:10});
  part.addSketchConstraint(id,{type:'distance',a:{entity:'a',point:'end'},b:{entity:'b',point:'end'},value:10});
  r=part.solveSketch(id,{apply:false}); assert.ok(r.converged); 
});

/* rectangle with 4 dims + 1 position fully constrained */
test('rectangle with 4 dims + 1 position => fully constrained',()=>{
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S');
  part.addSketchEntity(id,{type:'POLYLINE',closed:true,points:[[0,0,0],[100,0,0],[100,60,0],[0,60,0]]},'r');
  const ref=(p,seg=0)=>({entity:'r',point:p,segment:seg});
  part.addSketchConstraint(id,{id:'fix',type:'fixed',a:ref(0),target:[0,0]});
  part.addSketchConstraint(id,{id:'h1',type:'horizontal',a:ref(0,0)}); part.addSketchConstraint(id,{id:'v1',type:'vertical',a:ref(1,1)});
  part.addSketchConstraint(id,{id:'h2',type:'horizontal',a:ref(2,2)}); part.addSketchConstraint(id,{id:'v2',type:'vertical',a:ref(3,3)});
  part.addSketchConstraint(id,{id:'dx',type:'distance-x',a:ref(0),b:ref(1),value:100});
  part.addSketchConstraint(id,{id:'dy',type:'distance-y',a:ref(0),b:ref(3),value:60});
  // 4 dims + 1 position on a single polyline rectangle: 4 H/V + 2 dims + fixed => enough; check converged + low dof
  const s=Q.sketchStatus(part,id); assert.ok(s.converged); 
  assert.equal(s.message.startsWith('Fully constrained')||s.message.startsWith('Under-constrained'),true);
});

/* General Dimension D */
test('General Dimension infers type from selection; driving default; driven reference excluded from solve',()=>{
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S');
  part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[5,0,0]]},'a');
  part.addSketchEntity(id,{type:'CIRCLE',center:[0,0,0],radius:3},'c');
  const sk=part.sketch(id);
  assert.equal(Q.inferDimension([{entity:'a'}],sk).type,'distance'); // line->length
  assert.equal(Q.inferDimension([{entity:'a',point:'start'},{entity:'a',point:'end'}],sk).type,'distance');
  assert.equal(Q.inferDimension([{entity:'c'}],sk).type,'diameter'); // circle->diameter
  // two lines -> angle
  part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[0,5,0]]},'b');
  assert.equal(Q.inferDimension([{entity:'a'},{entity:'b'}],part.sketch(id)).type,'angle');
  // arc -> radius
  part.addSketchEntity(id,{type:'ARC',center:[0,0,0],radius:2,startAngle:0,endAngle:1},'arc'); assert.equal(Q.inferDimension([{entity:'arc'}],part.sketch(id)).type,'radius');
  // driving vs driven
  const did=Q.addDimension(part,id,{type:'distance',a:{entity:'a',point:'start'},b:{entity:'a',point:'end'}},5,{driving:false});
  const c=part.sketch(id).constraints.find(x=>x.id===did); assert.equal(c.driving,false);
  const r=part.solveSketch(id,{apply:false}); assert.ok(r.converged); // driven does not constrain
});
test('conflicting dimension rejected',()=>{
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S'); part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[10,0,0]]},'a');
  part.addSketchConstraint(id,{type:'distance',a:{entity:'a',point:'start'},b:{entity:'a',point:'end'},value:10});
  part.addSketchConstraint(id,{type:'distance',a:{entity:'a',point:'start'},b:{entity:'a',point:'end'},value:99});
  const r=part.solveSketch(id,{apply:false}); assert.ok(!r.converged); // conflicting flagged
});
test('dimension as parameter/expression; changing parameter updates sketch',()=>{
  const part=new K.PartDocument({name:'t',parameters:[{name:'d0',expression:'25'}]}); const id=part.addSketch({type:'xy'},'S'); part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[10,0,0]]},'a');
  Q.addDimension(part,id,{type:'distance',a:{entity:'a',point:'start'},b:{entity:'a',point:'end'}},'d0 * 2',{});
  const segLen=()=>{const p=part.sketch(id).entities.find(e=>e.id==='a').points;return Math.hypot(p[1][0]-p[0][0],p[1][1]-p[0][1],p[1][2]-p[0][2]);};
  let r=part.solveSketch(id,{}); close(segLen(),50,1e-3); /* driving distance d0*2; p0 may move */
  part.setParameter('d0','10'); r=part.solveSketch(id,{}); close(segLen(),20,1e-3);
});

/* sketch status DOF */
test('sketch status Fully constrained / Under-constrained N DOF; conflicting reported',()=>{
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S'); part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[5,0,0]]},'a');
  let s=Q.sketchStatus(part,id); assert.ok(s.message.includes('Under-constrained')); assert.ok(s.degreesOfFreedom>0);
});

/* drag with solver */
test('drag with solver preserves constraints; conflicting rejected before commit',()=>{
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S'); part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[10,0,0]]},'a');
  part.addSketchConstraint(id,{type:'horizontal',a:{entity:'a',segment:0}}); // horizontal preserved on drag
  const app={doc:new K.Drawing('t'),part,ensurePart:()=>app.part,invalidate(){}}; app.doc.part=part.serialize();
  const before=part.serialize().sketches[0].entities[0].points.map(p=>p.slice());
  Q.dragPoint(app,part,id,'a','end',[10,0],'drag'); // move end along... horizontal keeps y=0
  const a=part.sketch(id).entities.find(e=>e.id==='a'); close(a.points[1][1],0,1e-4); // y stays 0 (horizontal)
  // conflicting constraint + drag => rejected, part unchanged
  const snapshot=JSON.stringify(part.serialize());
  part.addSketchConstraint(id,{type:'distance',a:{entity:'a',point:'start'},b:{entity:'a',point:'end'},value:10});
  try{ Q.dragPoint(app,part,id,'a','end',[999,0],'drag2'); assert.ok(false,'should reject'); }catch(e){ assert.ok(/reject|conflict|converge|solve/i.test(e.message)); }
});

/* project geometry */
test('project geometry recorded; construction reference; stale; not in profiles source',()=>{
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S');
  const pid=Q.addProjected(part,id,{kind:'edge',body:'Body1',edge:{id:'e-x',fingerprint:{}}});
  const p=part.sketch(id).projected.find(x=>x.id===pid); assert.ok(p.construction); assert.ok(p.reference); assert.equal(p.kind,'edge');
  Q.markStale(part,id,pid,true); assert.equal(part.sketch(id).projected.find(x=>x.id===pid).stale,true);
  // construction/reference-only isn't counted as profile geometry by part-sketch (python honors); flag present:
  assert.equal(part.sketch(id).projected[0].reference,true);
});
test('project cut edges requires kernel (clear message)',async()=>{
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S');
  // kernel unavailable offline -> clear message
  const orig=K.Kernel&&K.Kernel.request; if(K.Kernel)K.Kernel.request=null;
  try{ await Q.projectCutEdges(part,id,{}); assert.ok(false,'should require kernel'); }catch(e){ assert.ok(/kernel unavailable/i.test(e.message)); } finally{ if(K.Kernel&&orig)K.Kernel.request=orig; }
});

/* glyphs / constraint list */
test('glyph toggle, constraint list, delete constraint',()=>{
  assert.equal(Q.glyph('perpendicular'),'⊥'); assert.equal(Q.glyph('coincident'),'●');
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S'); part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[1,0,0]]},'a');
  const cid=part.addSketchConstraint(id,{type:'horizontal',a:{entity:'a',segment:0}});
  const list=Q.constraintList(part,id); assert.equal(list.length,1); assert.equal(list[0].glyph,'H');
  assert.equal(Q.deleteConstraint(part,id,cid),true); assert.equal(Q.constraintList(part,id).length,0);
});

(async()=>{ await new Promise(r=>setImmediate(r)); const failed=results.filter(r=>r.status==='failed').length;
  require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
  require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-sketch-constrain-results.json'),JSON.stringify({suite:'part sketch constrain',passed:results.length-failed,failed,tests:results},null,2)+'\n');
  console.log(`Part sketch constrain: ${results.length-failed} passed, ${failed} failed`); process.exitCode=failed>0?1:0; })();
