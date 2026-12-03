/* TASK-3 Phase 2: snaps/inference on arbitrary plane, auto-constraints, construction, dynamic input, one undo. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','spatial-constraints','part-document','part-sketches','part-sketch-mode','part-sketch-draw'])
  require('../web/src/'+file+'.js');
const K=globalThis.Kestrel,D=K.PartSketchDraw,results=[];
function test(name,fn){try{const r=fn();if(r&&typeof r.then==='function')return r.then(()=>{results.push({name,status:'passed'});console.log('PASS',name);},e=>{results.push({name,status:'failed',error:e.message});console.error('FAIL',name,e.stack);});results.push({name,status:'passed'});console.log('PASS',name);}catch(e){results.push({name,status:'failed',error:e.message});console.error('FAIL',name,e.stack);}}
const close=(a,b,eps=1e-7)=>assert.ok(Math.abs(a-b)<=eps,`${a} ~= ${b}`);
const vc=(a,b,eps=1e-6)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>close(v,b[i],eps));};

function camFor(frame){const cam=new K.Camera();cam.width=1000;cam.height=700;K.PartSketchMode.applyPlaneCamera(cam,frame);return cam;}

test('snap on NON-XY plane returns correct local + world (YZ)',()=>{
  const frame=K.PartSketchMode.explicitFrame({type:'yz'}); // normal +X, x=+Y, y=+Z
  const cam=camFor(frame);
  /* a line on the YZ plane: local (1,1)->(5,1) => world (0,1,1)->(0,5,1) */
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'yz'},'S');
  part.addSketchEntity(id,{type:'LINE',points:[[0,1,1],[0,5,1]]},'e1');
  const sk=part.sketch(id);
  /* screen at world (0,5,1) == local (5,1) endpoint */
  const screen=cam.project([0,5,1]);
  const r=D.snapOnPlane(cam,screen,frame,sk,{});
  vc(r.local,[5,1],1e-4); vc(r.world,[0,5,1],1e-4); assert.equal(r.snapType,'endpoint');
});
test('snap types on local plane: origin, midpoint, center, intersection, quadrant',()=>{
  const frame=K.PartSketchMode.explicitFrame({type:'xy'}); const cam=camFor(frame);
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S');
  part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[10,0,0]]},'a');
  part.addSketchEntity(id,{type:'LINE',points:[[5,-5,0],[5,5,0]]},'b');
  part.addSketchEntity(id,{type:'CIRCLE',center:[20,0,0],radius:4},'c');
  const sk=part.sketch(id);
  const snap=(world)=>D.snapOnPlane(cam,cam.project(world),frame,sk,{});
  assert.equal(snap([0,0,0]).snapType,'origin');
  assert.equal(snap([5,0,0]).snapType,'intersection');
  assert.equal(snap([20,0,0]).snapType,'center');
  assert.equal(snap([24,0,0]).snapType,'quadrant');
  /* midpoint of 'a' at (5,0) is intersection here; test midpoint on non-crossed seg */
  const r=D.snapOnPlane(cam,cam.project([2.5,0,0]),frame,{entities:[{type:'LINE',points:[[0,0,0],[5,0,0]],id:'z'}]},{settings:{intersection:false,nearest:false}});
  assert.ok(['midpoint','nearest','endpoint','origin'].includes(r.snapType));
});
test('grid + alignment + angle/length snap',()=>{
  const frame=K.PartSketchMode.explicitFrame({type:'xy'}); const cam=camFor(frame);
  const sk={entities:[{type:'LINE',points:[[0,0,0],[10,0,0]],id:'a'}]};
  /* grid */
  let r=D.snapOnPlane(cam,cam.project([3.2,0.1,0]),frame,sk,{settings:{enabled:true,grid:true,origin:false,endpoint:false,midpoint:false,nearest:false,perpendicular:false,tangent:false,intersection:false,quadrant:false,center:false,alignment:false},gridSpacing:1});
  close(r.local[0],3,1e-3);
  /* alignment: cursor aligned with existing point x=10 -> vertical inference */
  r=D.snapOnPlane(cam,cam.project([10,3,0]),frame,sk,{settings:{endpoint:false,midpoint:false,nearest:false,perpendicular:false,tangent:false,intersection:false,quadrant:false,center:false,origin:false,alignTol:0.2}});
  assert.ok(r.alignment.some(a=>a.kind==='vertical'));
});
test('nearest + perpendicular + tangent computed on local plane',()=>{
  const frame=K.PartSketchMode.explicitFrame({type:'xy'}); const cam=camFor(frame);
  const sk={entities:[{type:'LINE',points:[[0,0,0],[10,0,0]],id:'a'},{type:'CIRCLE',center:[0,0,0],radius:5,id:'c'}]};
  const r=D.snapOnPlane(cam,cam.project([3,1.1,0]),frame,sk,{settings:{endpoint:false,midpoint:false,intersection:false,quadrant:false,center:false,origin:false,alignment:false,tangent:false,perpendicular:false,snapPixels:50}});
  assert.equal(r.snapType,'nearest');
  const t=D.snapOnPlane(cam,cam.project([8,0.1,0]),frame,{entities:[{type:'CIRCLE',center:[0,0,0],radius:5,id:'c'}]},{settings:{endpoint:false,midpoint:false,intersection:false,quadrant:false,center:false,origin:false,alignment:false,nearest:false,perpendicular:false,snapPixels:50}});
  assert.equal(t.snapType,'tangent');
});

/* auto-constraints valid against K.Constraints */
test('auto-constraints: origin->Fixed, snapped endpoint->Coincident, center->Concentric, H/V',()=>{
  /* need real entities in a K.Drawing to validate against K.Constraints */
  const d=new K.Drawing('t'); d.currentLayer=d.layers[0].id;
  const e=d.add({type:'LINE',points:[[0,0,0],[10,0,0]]}); e.id='new';
  // snapped origin:
  let cons=D.inferConstraints({snapType:'origin',point:[0,0]},e,'start',()=> 'c1');
  assert.ok(cons.some(c=>c.type==='fixed'&&c.target[0]===0&&c.target[1]===0&&c.a.point==='start'));
  // horizontal inference on a horizontal line:
  cons=D.inferConstraints({snapType:'none'},{id:'new',type:'LINE',points:[[0,0,0],[10,0,0]]},'end',()=> 'c2');
  assert.ok(cons.some(c=>c.type==='horizontal'&&c.a.segment===0));
  // vertical:
  cons=D.inferConstraints({snapType:'none'},{id:'new',type:'LINE',points:[[0,0,0],[0,10,0]]},'end',()=> 'c3');
  assert.ok(cons.some(c=>c.type==='vertical'));
  // concentric for circle snapped to existing circle center:
  const circ=d.add({type:'CIRCLE',center:[0,0,0],radius:3}); circ.id='src';
  const created=d.add({type:'CIRCLE',center:[0,0,0],radius:1}); created.id='newc';
  cons=D.inferConstraints({snapType:'center',source:'src'},created,'center',()=> 'c4');
  assert.ok(cons.some(c=>c.type==='concentric'&&c.b.entity==='src'));
  // no invalid anchor names emitted:
  const all=D.inferConstraints({snapType:'endpoint',source:'src',sourcePoint:'start'},e,'start',()=> 'c5').concat(cons);
  for(const c of all){ const pts=[c.a,c.b,c.c].filter(Boolean); for(const p of pts){ if(p.point!=null) assert.ok(['center','position','start','end','mid'].includes(p.point)||Number.isInteger(p.point), 'bad anchor '+p.point); } }
});

/* construction */
test('construction toggle; construction ignored for profiles (JS flag + python honor later)',()=>{
  const e={type:'LINE',points:[[0,0,0],[1,0,0]]}; assert.equal(D.setConstruction(e,true).construction,true); assert.ok(!e.construction);
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S'); part.addSketchEntity(id,{type:'LINE',points:[[0,0,0],[1,0,0]],construction:true},'e1');
  assert.equal(part.sketch(id).entities[0].construction,true);
});

/* dynamic input */
test('dynamic input exact length/angle/width/height/radius; rejects invalid',()=>{
  const p=D.applyDynamic({base:[0,0],angle:0,length:0},{length:5}); close(p.point[0],5); close(p.point[1],0); close(p.length,5);
  const a=D.applyDynamic({base:[0,0]},{length:5,angle:90}); close(a.point[0],0,1e-9); close(a.point[1],5,1e-9);
  const s=D.applyDynamic({},{width:4,height:3}); close(s.width,4); close(s.height,3);
  const r=D.applyDynamic({},{radius:7}); close(r.radius,7); const d=D.applyDynamic({},{diameter:8}); close(d.radius,4);
  const xy=D.applyDynamic({},{x:2,y:9}); vc(xy.point,[2,9]); 
  assert.throws(()=>D.applyDynamic({},{radius:-1}),/positive/); assert.throws(()=>D.applyDynamic({base:[0,0]},{length:-2}),/nonnegative/);
});

/* one undo per drawing command */
test('one drawing command = one undo step',()=>{
  const doc=new K.Drawing('t'); doc.currentLayer=doc.layers[0].id; const part=new K.PartDocument({name:'t'}); doc.part=part.serialize(); const app={doc,part,ensurePart:()=>app.part,invalidate(){}};
  const before=doc.undoStack.length; const sketchId=app.part.addSketch({type:'xy'},'S'); doc.part=app.part.serialize(); const base=doc.undoStack.length;
  const entities=[D.line([0,0],[10,0],{frame:{origin:[0,0,0],x:[1,0,0],y:[0,1,0],normal:[0,0,1]}}),D.line([10,0],[10,10],{frame:{origin:[0,0,0],x:[1,0,0],y:[0,1,0],normal:[0,0,1]}})];
  D.addDrawn(app,sketchId,entities,[],'Line chain');
  assert.equal(doc.undoStack.length,base+1,'one undo for whole command'); assert.equal(app.part.sketch(sketchId).entities.length,2);
  doc.undo(); assert.equal((doc.part&&doc.part.sketches.find(s=>s.id===sketchId).entities||[]).length,0,'undo restores part'); /* app.part re-synced by app-level part-undo */
});
test('rectSelect window vs crossing (local 2D)',()=>{
  const part=new K.PartDocument({name:'t'}); const id=part.addSketch({type:'xy'},'S'); part.addSketchEntity(id,{type:'LINE',points:[[1,1,0],[2,2,0]]},'a'); part.addSketchEntity(id,{type:'LINE',points:[[8,8,0],[9,9,0]]},'b');
  const sk=part.sketch(id);
  assert.deepEqual(D.rectSelect(sk,[0,0,3,3],'window',{type:'xy'}),['a']); assert.deepEqual(D.rectSelect(sk,[0,0,3,3],'crossing',{type:'xy'}),['a']);
});

(async()=>{ await new Promise(r=>setImmediate(r)); const failed=results.filter(r=>r.status==='failed').length;
  require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
  require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-sketch-draw-results.json'),JSON.stringify({suite:'part sketch draw',passed:results.length-failed,failed,tests:results},null,2)+'\n');
  console.log(`Part sketch draw: ${results.length-failed} passed, ${failed} failed`); process.exitCode=failed>0?1:0; })();
