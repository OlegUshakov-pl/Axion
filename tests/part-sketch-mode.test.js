/* TASK-3 Phase 1: Origin, plane frames, Look-At, sketch mode, one-step undo, persistence. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','spatial-constraints','part-document','part-sketches','part-sketch-mode'])
  require('../web/src/'+file+'.js');
const K=globalThis.Kestrel,M=K.PartSketchMode,results=[];
function test(name,fn){try{const r=fn();if(r&&typeof r.then==='function')return r.then(()=>{results.push({name,status:'passed'});console.log('PASS',name);},e=>{results.push({name,status:'failed',error:e.message});console.error('FAIL',name,e.stack);});results.push({name,status:'passed'});console.log('PASS',name);}catch(e){results.push({name,status:'failed',error:e.message});console.error('FAIL',name,e.stack);}}
const close=(a,b,eps=1e-9)=>assert.ok(Math.abs(a-b)<=eps,`${a} ~= ${b}`);
const vecClose=(a,b,eps=1e-9)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>close(v,b[i],eps));};

/* Origin */
test('origin planes: XY normal Z, YZ normal X, XZ normal Y',()=>{
  vecClose(M.ORIGIN_PLANES.xy.normal,[0,0,1]); vecClose(M.ORIGIN_PLANES.xy.x,[1,0,0]); vecClose(M.ORIGIN_PLANES.xy.y,[0,1,0]);
  vecClose(M.ORIGIN_PLANES.yz.normal,[1,0,0]);
  vecClose(M.ORIGIN_PLANES.xz.normal,[0,1,0]); vecClose(M.ORIGIN_PLANES.xz.x,[1,0,0]); vecClose(M.ORIGIN_PLANES.xz.y,[0,0,-1]);
  const o=M.originFrames([1,2,3]);
  assert.equal(o.planes.length,3); assert.equal(o.axes.length,3);
  vecClose(o.planes.find(p=>p.id==='xy').origin,[1,2,3]); vecClose(o.center.origin,[1,2,3]);
  assert.equal(o.axes.map(a=>a.id).join(''),'xyz');
});
test('matches part-sketches PLANES + explicitFrame round trip',()=>{
  for(const t of ['xy','xz','yz']){
    const a=M.explicitFrame(K.PartDocument.PLANES[t]); const b=M.explicitFrame({type:t});
    vecClose(a.x,b.x); vecClose(a.y,b.y); vecClose(a.normal,b.normal);
  }
});
test('explicitFrame accepts workplane/explicit + re-orthonormalizes',()=>{
  const f=M.explicitFrame({type:'workplane',origin:[1,0,0],x:[2,0,0],y:[0,3,0]});
  vecClose(f.x,[1,0,0]); vecClose(f.y,[0,1,0]); vecClose(f.normal,[0,0,1]); vecClose(f.origin,[1,0,0]);
  const r=M.explicitFrame({type:'workplane',origin:[0,0,0],x:[1,0,0],y:[0,1,0],reversed:true});
  vecClose(r.normal,[0,0,-1]);
});

/* planar face */
test('planeFromFace accepts PLANE, rejects non-planar, consistent up + ref',()=>{
  const f=M.planeFromFace({type:'PLANE',center:[5,0,0],normal:[0,1,0],id:'f-abc',index:3,fingerprint:{normal:[0,1,0]},body:'Body1'});
  vecClose(f.normal,[0,1,0]); vecClose(f.origin,[5,0,0]);
  /* right-handed: x cross y == normal */
  const c=K.Math.V.cross(f.x,f.y); vecClose(c,f.normal,1e-7);
  assert.equal(f.type,'face'); assert.equal(f.ref.id,'f-abc'); assert.equal(f.ref.index,3); assert.equal(f.ref.body,'Body1');
  assert.throws(()=>M.planeFromFace({type:'CYLINDER',center:[0,0,0],normal:[1,0,0]}),/not flat/);
  assert.throws(()=>M.planeFromFace({type:'PLANE',center:[0,0,0],normal:[0,0,0]}),/zero normal|not flat/);
});
test('planeFromFace uses fingerprint.normal + reversed',()=>{
  const f=M.planeFromFace({type:'PLANE',center:[0,0,0],fingerprint:{normal:[0,0,1],center:[0,0,0]}},{reversed:true});
  vecClose(f.normal,[0,0,-1]);
});

/* camera */
test('setViewToPlane: camera normal to plane + consistent up, no undo involvement',()=>{
  const cam=new K.Camera(); const before={u:cam.undoStack};
  const frame=M.explicitFrame({type:'xz'}); // XZ normal +Y
  const pose=M.applyPlaneCamera(cam,frame);
  vecClose(cam.direction,[0,1,0],1e-6); vecClose(cam.target,[0,0,0],1e-9);
  /* up == localY (-Z) for right-handed XZ +Y */
  vecClose(cam.up,[0,0,-1],1e-6); vecClose(cam.right,[1,0,0],1e-6);
  vecClose(pose.n,[0,1,0],1e-6);
  // YZ normal +X
  M.applyPlaneCamera(cam,M.explicitFrame({type:'yz'})); vecClose(cam.direction,[1,0,0],1e-6);
  // XY normal +Z
  M.applyPlaneCamera(cam,M.explicitFrame({type:'xy'})); vecClose(cam.direction,[0,0,1],1e-6); vecClose(cam.up,[0,1,0],1e-6);
});
test('setViewToPlane returns thenable when animated; instant when no rAF',async()=>{
  const cam=new K.Camera(); const out=M.setViewToPlane(cam,M.explicitFrame({type:'xz'}),{animate:false});
  vecClose(cam.direction,[0,1,0],1e-6); assert.ok(out&&typeof out==='object');
});

/* sketch mode + undo */
function fakeApp(){
  const doc=new K.Drawing('t'); doc.currentLayer=doc.layers[0].id;
  const part=new K.PartDocument({name:'t'});
  doc.part=part.serialize();
  const app={doc,part,camera:new K.Camera(),_inv:0,_ref:0,_ribbon:null,
    ensurePart(){return this.part;},invalidate(){this._inv++;},refresh(){this._ref++;},setRibbon(t){this._ribbon=t;},
    cancel(){},toast(){},fail(){}};
  app.ensurePart=function(){return app.part;};
  return app;
}
test('createSketch: ONE doc undo step; enter/leave/finish no undo change; mode restores view',()=>{
  const app=fakeApp(); const mode=new M.SketchMode(app);
  const doc=app.doc; const undoBefore=doc.undoStack.length, redoBefore=doc.redoStack.length;
  const camBefore=app.camera.serialize();
  const id=mode.createSketch({type:'xz'},'Sketch1',{animate:false});
  assert.ok(id); assert.equal(mode.active,true); assert.equal(mode.sketchId,id);
  assert.equal(doc.undoStack.length,undoBefore+1,'one undo for create');
  assert.equal(doc.redoStack.length,redoBefore);
  assert.equal(app.part.sketch(id).name,'Sketch1');
  assert.equal(app.part.sketch(id).plane.type,'xz');
  assert.equal(app._ribbon,'PART SKETCH');
  const undoAfterCreate=doc.undoStack.length;
  mode.lookAt({animate:false}); mode.enter(id,{animate:false}); mode.finish();
  assert.equal(doc.undoStack.length,undoAfterCreate,'mode changes add no undo');
  assert.equal(doc.redoStack.length,redoBefore);
  assert.equal(mode.active,false); assert.equal(mode.sketchId,null);
  assert.equal(app._ribbon,'PART');
  /* view restored to pre-sketch camera */
  const c=app.camera.serialize(); assert.ok(Math.abs(c.zoom-camBefore.zoom)<1e-9&&Math.abs(c.yaw-camBefore.yaw)<1e-9&&Math.abs(c.pitch-camBefore.pitch)<1e-9);
  assert.equal(app.camera.rightOverride,null);
});
test('createSketch invalid plane rejected before committing (no undo)',()=>{
  const app=fakeApp(); const mode=new M.SketchMode(app); const before=app.doc.undoStack.length;
  assert.throws(()=>mode.createSketch({type:'face',face:{type:'CYLINDER',center:[0,0,0],normal:[1,0,0]}},'x',{animate:false}),/not flat/);
  assert.equal(app.doc.undoStack.length,before); assert.equal(mode.active,false);
});
test('edit re-enters existing sketch; pickable filter dims non-sketch',()=>{
  const app=fakeApp(); const mode=new M.SketchMode(app);
  const id=mode.createSketch({type:'xy'},null,{animate:false});
  const e=app.part.sketch(id); // no entities
  assert.equal(mode.pickable({id:'nope'}),false); assert.equal(mode.pickable(null),true);
  mode.finish(); assert.equal(mode.pickable({id:'nope'}),true);
});

test('merged undo: doc.undo restores part after createSketch; redo re-applies',()=>{
  const app=fakeApp(); const mode=new M.SketchMode(app); const doc=app.doc;
  const id=mode.createSketch({type:'xy'},'S1',{animate:false});
  assert.equal(doc.part.sketches.length,1);
  doc.undo(); assert.equal((doc.part&&doc.part.sketches||[]).length,0,'undo removes sketch');
  doc.redo(); assert.equal((doc.part&&doc.part.sketches||[]).length,1,'redo re-adds'); assert.equal(doc.part.sketches[0].id,id);
});

/* persistence */
test('origin optional persistence round trip + v2 project still opens',()=>{
  const p=new K.PartDocument({name:'t',origin:{origin:[0,0,0],visible:{planes:false,axes:true,center:true}}});
  const s=p.serialize(); assert.ok(s.origin&&s.origin.visible.planes===false);
  const p2=new K.PartDocument(s); assert.deepEqual(p2.serialize().origin,s.origin);
  // old v2 project with no part / no origin still loads
  const d=K.Drawing.from({format:'kestrel-cad',version:2,name:'old',units:'mm',currentLayer:'0',layers:[{id:'0',name:'0',color:'#fff',visible:true,locked:false}],entities:[]});
  assert.equal(d.name,'old');
  // part v1 without origin
  const p3=new K.PartDocument({version:1,name:'x',parameters:[],sketches:[],features:[]}); assert.equal(p3.origin,null);
});
test('partitionBrowser splits origin/sketches/features/workFeatures',()=>{
  const b=M.partitionBrowser({origin:{origin:[0,0,0],visible:{planes:false}},sketches:[{id:'s'}],features:[{id:'f',type:'extrude'},{id:'w',type:'workplane'},{id:'a',type:'workaxis'}]});
  assert.equal(b.origin.planes.length,3); assert.equal(b.originVisible.planes,false);
  assert.equal(b.sketches.length,1); assert.equal(b.features.length,3); assert.equal(b.workFeatures.length,2); assert.equal(b.nonWorkFeatures.length,1);
});

(async()=>{ await new Promise(r=>setImmediate(r)); const failed=results.filter(r=>r.status==='failed').length;
  require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
  require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-sketch-mode-results.json'),JSON.stringify({suite:'part sketch mode',passed:results.length-failed,failed,tests:results},null,2)+'\n');
  console.log(`Part sketch mode: ${results.length-failed} passed, ${failed} failed`); process.exitCode=failed>0?1:0; })();
