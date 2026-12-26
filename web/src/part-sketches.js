/* Axion — editable sketch records for parametric parts.
   Geometry solving stays in constraints.js; the worker extracts profiles. */
(function(root){
'use strict';
const K=root.Axion||(root.Axion={}),Doc=K.PartDocument;
if(!Doc)throw Error('part-document.js must load before part-sketches.js');
const clone=value=>value==null?value:JSON.parse(JSON.stringify(value));
const ID=/^[A-Za-z][A-Za-z0-9_]{0,47}$/;
const ENTITY_TYPES=new Set(['POINT','LINE','POLYLINE','CIRCLE','ARC']);
const PLANES=Object.freeze({
  xy:{type:'xy'},xz:{type:'xz'},yz:{type:'yz'}
});
function nextId(list,prefix){let number=1;const used=new Set(list.map(item=>item&&item.id));while(used.has(prefix+number))number++;return prefix+number;}
function explicitPlane(plane){
  if(plane.origin&&plane.x&&plane.y)return {origin:clone(plane.origin),x:clone(plane.x),y:clone(plane.y)};
  /* XZ origin plane: x=+X, local y=-Z so the right-handed normal is +Y (TASK-3). */
  const frames={xy:[[0,0,0],[1,0,0],[0,1,0]],xz:[[0,0,0],[1,0,0],[0,0,-1]],yz:[[0,0,0],[0,1,0],[0,0,1]],
    /* Step 3 canonical aliases */ origin_xy:[[0,0,0],[1,0,0],[0,1,0]],origin_yz:[[0,0,0],[0,1,0],[0,0,1]],origin_xz:[[0,0,0],[1,0,0],[0,0,-1]]};
  const frame=frames[plane.type];
  if(!frame)throw Error('Sketch plane needs explicit origin and axes for solving.');
  return {origin:frame[0],x:frame[1],y:frame[2]};
}

/* Every sketch MUST be bound to a plane (Task 2): `origin` + `normal`. */
function planeOriginNormal(plane){
  const p=plane||{};
  let origin=Array.isArray(p.origin)?p.origin.slice(0,3):[0,0,0];
  const FRAMES={xy:[[1,0,0],[0,1,0]],xz:[[1,0,0],[0,0,-1]],yz:[[0,1,0],[0,0,1]],
    origin_xy:[[1,0,0],[0,1,0]],origin_xz:[[1,0,0],[0,0,-1]],origin_yz:[[0,1,0],[0,0,1]]};
  let x=Array.isArray(p.x)?p.x.slice(0,3):null, y=Array.isArray(p.y)?p.y.slice(0,3):null;
  let normal=Array.isArray(p.normal)?p.normal.slice(0,3):null;
  if(p.type&&FRAMES[p.type]){const f=FRAMES[p.type];x=x||f[0];y=y||f[1];}
  if(!origin.every(Number.isFinite))origin=[0,0,0];
  if(!normal){ if(x&&y)normal=[x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0]]; else normal=[0,0,1]; }
  const len=Math.hypot(normal[0],normal[1],normal[2])||1;
  normal=normal.map(v=>v/len);
  return {origin,normal};
}

Doc.prototype.addSketch=function(plane,name='',id=''){
  const chosen=id||nextId(this.sketches,'sk');
  if(this.sketches.some(item=>item.id===chosen))throw Error('Duplicate sketch id: '+chosen);
  if(!plane||typeof plane!=='object')throw Error('Invalid sketch plane.');
  const on=planeOriginNormal(plane);
  this.sketches.push({id:chosen,name:name||chosen,plane:clone(plane),origin:on.origin,normal:on.normal,entities:[],constraints:[],projected:[]});
  return chosen;
};
Doc.prototype.sketch=function(id){return this.sketches.find(item=>item.id===id)||null;};
Doc.prototype.removeSketch=function(id){
  const index=this.sketches.findIndex(item=>item.id===id);
  if(index<0)throw Error('Sketch not found: '+id);
  this.sketches.splice(index,1);
  return this;
};
Doc.prototype.setSketchPlane=function(id,plane){
  const sketch=this.sketch(id);
  if(!sketch||!plane||typeof plane!=='object')throw Error('Invalid sketch plane edit.');
  sketch.plane=clone(plane);
  const on=planeOriginNormal(plane); sketch.origin=on.origin; sketch.normal=on.normal;
  return this;
};
Doc.prototype.addSketchEntity=function(sketchId,entity,id=''){
  const sketch=this.sketch(sketchId);
  if(!sketch)throw Error('Sketch not found: '+sketchId);
  if(!entity||!ENTITY_TYPES.has(String(entity.type).toUpperCase()))throw Error('Unsupported sketch entity.');
  const item=clone(entity);
  item.type=String(item.type).toUpperCase();
  item.id=id||nextId(sketch.entities,'e');
  if(sketch.entities.some(other=>other.id===item.id))throw Error('Duplicate sketch entity id.');
  if(sketch.entities.length>=256)throw Error('Sketch entity limit is 256.');
  sketch.entities.push(item);
  return item.id;
};
Doc.prototype.removeSketchEntity=function(sketchId,entityId){
  const sketch=this.sketch(sketchId);
  if(!sketch)throw Error('Sketch not found: '+sketchId);
  const index=sketch.entities.findIndex(item=>item.id===entityId);
  if(index<0)throw Error('Sketch entity not found: '+entityId);
  sketch.entities.splice(index,1);
  const constraints=sketch.constraints.filter(item=>!Object.values(item).some(value=>value&&value.entity===entityId));
  if(constraints.length!==sketch.constraints.length)sketch.constraints=constraints;
  return this;
};
Doc.prototype.addSketchConstraint=function(sketchId,spec,id=''){
  const sketch=this.sketch(sketchId);
  if(!sketch||!spec||typeof spec.type!=='string')throw Error('Invalid sketch constraint.');
  if(sketch.constraints.length>=256)throw Error('Sketch constraint limit is 256.');
  const item=clone(spec);
  item.id=id||nextId(sketch.constraints,'c');
  if(sketch.constraints.some(other=>other.id===item.id))throw Error('Duplicate constraint id.');
  sketch.constraints.push(item);
  return item.id;
};
Doc.prototype.dimension=function(sketchId,constraintId,name=''){
  const sketch=this.sketch(sketchId);
  if(!sketch)throw Error('Sketch not found: '+sketchId);
  const constraint=sketch.constraints.find(item=>item.id===constraintId);
  if(!constraint||constraint.value==null)throw Error('Constraint has no dimension to name.');
  let chosen=name;
  if(chosen){
    if(!ID.test(chosen))throw Error('Invalid parameter name.');
    const existing=this.parameters.find(item=>item.name===chosen);
    if(!existing)this.parameters.push({name:chosen,expression:constraint.value});
  }else{
    const taken=new Set(this.parameters.map(item=>item.name));
    let number=1;
    while(taken.has('d'+number))number++;
    chosen='d'+number;
    this.parameters.push({name:chosen,expression:constraint.value});
  }
  if(this.parameters.length>128)throw Error('Parameter limit is 128.');
  constraint.value=chosen;
  this.scope();
  return chosen;
};
Doc.prototype.projectGeometry=function(sketchId,reference){
  const sketch=this.sketch(sketchId);
  if(!sketch||!reference||!['edge','face'].includes(reference.kind))throw Error('Invalid projected geometry reference.');
  if(sketch.projected.length>=64)throw Error('Projected geometry limit is 64.');
  const item=clone(reference);
  if(!item.id)item.id=nextId(sketch.projected,'p');
  sketch.projected.push(item);
  return item.id;
};
Doc.prototype.profileRef=function(sketchId,index=0){
  if(!this.sketch(sketchId))throw Error('Sketch not found: '+sketchId);
  return {sketch:sketchId,profile:index};
};
/* Solve one sketch with the existing planar solver. The solver is given a
   temporary Drawing whose single saved plane is this sketch's plane; only the
   solved coordinates are copied back, so solver math is untouched. */
Doc.prototype.solveSketch=function(id,options={}){
  const sketch=this.sketch(id);
  if(!sketch)throw Error('Sketch not found: '+id);
  if(!K.Drawing||!K.Constraints)throw Error('The planar solver is not available.');
  const probe=new K.Drawing(this.name+' / '+sketch.name);
  probe.units=this.units||'mm';
  probe.entities=clone(sketch.entities);
  probe.byId=new Map(probe.entities.map(entity=>[entity.id,entity]));
  const production=K.Production.ensure(probe);
  production.parametric={enabled:true,units:sketch.units||probe.units,plane:explicitPlane(sketch.plane),
    parameters:clone(this.parameters),constraints:clone(sketch.constraints)};
  const report=K.Constraints.solve(probe,options);
  if(report.converged&&options.apply!==false){
    const geometry=['points','position','center','radius','axisX','axisY','startAngle','endAngle'];
    for(const solved of probe.entities){
      const original=sketch.entities.find(entity=>entity.id===solved.id);
      if(!original)continue;
      for(const field of geometry)if(solved[field]!==undefined)original[field]=clone(solved[field]);
    }
  }
  return report;
};
Doc.PLANES=PLANES;
if(typeof module!=='undefined'&&module.exports)module.exports={PLANES};
})(typeof globalThis!=='undefined'?globalThis:this);
