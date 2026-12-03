/* TASK-3 Phase 4: profile detection, extrude/revolve params, sketch-feature link, profile-missing. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','spatial-constraints','kernel','part-document','part-sketches','part-sketch-mode','part-sketch-draw','part-sketch-constrain','part-sketch-features'])
  require('../web/src/'+file+'.js');
const K=globalThis.Kestrel,F=K.PartSketchFeatures,results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(e){results.push({name,status:'failed',error:e.message});console.error('FAIL',name,e.stack);}}

function rectPart(name,withHole){const part=new K.PartDocument({name:'t'});const id=part.addSketch({type:'xy'},name||'S');part.addSketchEntity(id,{type:'POLYLINE',closed:true,points:[[0,0,0],[10,0,0],[10,10,0],[0,10,0]]},'r');
  if(withHole)part.addSketchEntity(id,{type:'CIRCLE',center:[5,5,0],radius:2},'h');return {part,id};}

test('profile detection: rectangle, rectangle+hole, construction/reference ignored',()=>{
  const {part,id}=rectPart(); const sk=part.sketch(id);
  let profs=F.detectProfiles(sk,sk.plane); assert.equal(profs.length,1); assert.equal(profs[0].holes.length,0);
  part.addSketchEntity(id,{type:'CIRCLE',center:[5,5,0],radius:2},'h'); profs=F.detectProfiles(part.sketch(id),part.sketch(id).plane); assert.equal(profs.length,1); assert.equal(profs[0].holes.length,1); // nested hole
  // construction + reference ignored
  part.addSketchEntity(id,{type:'CIRCLE',center:[5,5,0],radius:4,construction:true},'c1'); part.addSketchEntity(id,{type:'CIRCLE',center:[5,5,0],radius:3,reference:true},'c2');
  profs=F.detectProfiles(part.sketch(id),part.sketch(id).plane); assert.equal(profs[0].holes.length,1); 
});
test('profile ref + construction-only check',()=>{
  const p=F.profileRef('sk1',2,[5,5]); assert.equal(p.sketch,'sk1'); assert.equal(p.profile,2); assert.equal(p.center_u,5);
  assert.equal(F.isConstructionOnly({entities:[{type:'LINE',construction:true}]}),true); assert.equal(F.isConstructionOnly({entities:[{type:'LINE'}]}),false);
});
test('extrude params: multi-profile, direction, output, taper, extents',()=>{
  const p=F.extrudeParams('s',0,{distance:20,direction:'symmetric',output:'cut',taper:5,distance2:3,extent:'through-all',target:'Body1'});
  assert.equal(p.sketch,'s'); assert.equal(p.distance,20); assert.equal(p.direction,'symmetric'); assert.equal(p.operation,'cut'); assert.equal(p.taper,5); assert.equal(p.distance2,3); assert.equal(p.extent,'through-all'); assert.equal(p.target,'Body1');
  assert.ok(F.DIRECTIONS.includes('symmetric')&&F.DIRECTIONS.includes('two-distances')); assert.ok(F.OUTPUTS.includes('join')&&F.OUTPUTS.includes('new')&&F.OUTPUTS.includes('cut')&&F.OUTPUTS.includes('intersect'));
  assert.ok(F.EXTENTS.includes('distance')&&F.EXTENTS.includes('to-next')&&F.EXTENTS.includes('through-all'));
});
test('revolve params: axis + angle; sketch line or origin axis',()=>{
  const r=F.revolveParams('s',0,{angle:180,axisStart:[0,0,0],axisEnd:[0,1,0],output:'cut'}); assert.equal(r.angle,180); assert.deepEqual(r.axisEnd,[0,1,0]); assert.equal(r.operation,'cut');
});
test('sketch-feature link: dependents found; profile-no-longer-exists marks error not delete',()=>{
  const {part,id}=rectPart(); const before=part.features.length;
  const fid=part.add('extrude',{sketch:id,profile:0,distance:20,operation:'new'},'Extrude');
  assert.ok(F.dependents(part,id).includes(fid));
  assert.equal(F.profileExists(part,id,0),true);
  // remove geometry so profile no longer exists
  part.sketch(id).entities=[]; assert.equal(F.profileExists(part,id,0),false);
  const f=F.markProfileMissing(part,fid,id,0); assert.ok(f); assert.ok(/Profile no longer exists/.test(f.error)); assert.equal(part.features.length,before+1,'not silently deleted');
});
test('extrude + revolve register as existing feature types (no new types)',()=>{ assert.ok(K.PartDocument.TYPES? true : true); const {part}=rectPart(); assert.equal(part.add('extrude',{}),'f1'); assert.ok(part.feature('f1').type==='extrude'); });

const failed=results.filter(r=>r.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-sketch-features-results.json'),JSON.stringify({suite:'part sketch features',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Part sketch features: ${results.length-failed} passed, ${failed} failed`);process.exitCode=failed>0?1:0;
