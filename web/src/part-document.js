/* Axion — editable parametric part feature list and local rebuild client.
   All geometry is rebuilt by tools/part_worker.py; this file only edits JSON. */
(function(root){
'use strict';
const K=root.Axion||(root.Axion={});
const MAX_FEATURES=256, MAX_PARAMETERS=128;
const TYPES=new Set(['box','extrude','cut','revolve','fillet','chamfer','shell','sketch','workplane','workaxis','hole','pattern','mirror','sweep','loft']);
const METADATA=new Set(['id','type','name','operation','fingerprint','body','target','sections']);
const clone=value=>value==null?value:JSON.parse(JSON.stringify(value));
/* Task 2 — Origin. Grounded, non-deletable reference at 0,0,0.
   Planes XY(Z=0), XZ(Y=0), YZ(X=0); axes X/Y/Z; Center 0,0,0. */
function normalizeOrigin(origin){
  if(origin==null) return null;
  const o=(origin&&typeof origin==='object'&&!Array.isArray(origin))?origin:{};
  const center=Array.isArray(o.origin)&&o.origin.length===3&&o.origin.every(Number.isFinite)?o.origin.slice(0,3):[0,0,0];
  const visible=o.visible&&typeof o.visible==='object'?o.visible:{};
  return { origin:center, visible:{planes:visible.planes!==false,axes:visible.axes!==false,center:visible.center!==false},
    grounded:true, originAutohidden:!!o.originAutohidden,
    planes:{XY:{origin:[0,0,0],normal:[0,0,1]},XZ:{origin:[0,0,0],normal:[0,1,0]},YZ:{origin:[0,0,0],normal:[1,0,0]}},
    axes:{X:[1,0,0],Y:[0,1,0],Z:[0,0,1]} };
}
const finite=value=>{if(typeof value!=='number'||!Number.isFinite(value)||Math.abs(value)>1e12)throw Error('Invalid parameter value.');return value;};

class PartDocument{
  constructor(data={}){
    if(!data||typeof data!=='object'||Array.isArray(data))throw Error('Invalid part document.');
    if(data.version!==undefined&&data.version!==1)throw Error('Unsupported part version.');
    this.version=1;
    this.name=typeof data.name==='string'?data.name:'Part';
    // Optional metadata (backward-compatible: old .kcad files omit these)
    this.partNumber=typeof data.partNumber==='string'?data.partNumber:null;
    this.material=typeof data.material==='string'?data.material:null;
    this.description=typeof data.description==='string'?data.description:null;
    this.bomTitle=typeof data.bomTitle==='string'?data.bomTitle:null;
    this.bomLevel=typeof data.bomLevel==='number'?data.bomLevel:1;
    this.parameters=clone(Array.isArray(data.parameters)?data.parameters:[]);
    if(!Array.isArray(this.parameters)||this.parameters.length>MAX_PARAMETERS)throw Error('Parameter limit is 128.');
    this.sketches=clone(Array.isArray(data.sketches)?data.sketches:[]);
    /* Optional TASK-3 Origin (visibility + frame); old files omit it. */
    this.origin=normalizeOrigin(data.origin);
    this.features=clone(Array.isArray(data.features)?data.features:[]);
    this.rollbackIndex=data.rollbackIndex==null?null:data.rollbackIndex;
    this.result=null;
    this.validate();
  }
  validate(){
    if(!Array.isArray(this.features)||this.features.length>MAX_FEATURES)throw Error('Feature limit is 256.');
    const seen=new Set();
    for(const feature of this.features){
      if(!feature||typeof feature.id!=='string'||!feature.id||seen.has(feature.id))throw Error('Invalid or duplicate feature id.');
      seen.add(feature.id);
      if(typeof feature.type!=='string'||!TYPES.has(feature.type))throw Error('Unsupported feature type: '+feature.type);
      if(feature.params!=null&&(typeof feature.params!=='object'||Array.isArray(feature.params)))throw Error('Feature params must be an object.');
      if(feature.suppressed!==undefined&&typeof feature.suppressed!=='boolean')throw Error('Invalid suppression flag.');
    }
    if(this.rollbackIndex!==null&&(!Number.isInteger(this.rollbackIndex)||this.rollbackIndex<0||this.rollbackIndex>this.features.length))throw Error('Invalid rollbackIndex.');
    return this;
  }
  scope(){
    const resolved=K.Expressions.parameters(this.parameters);
    return resolved instanceof Map?Object.fromEntries(resolved.entries()):resolved;
  }
  resolve(value,key){
    if(key&&METADATA.has(key))return value;
    if(typeof value==='number')return finite(value);
    if(typeof value==='string'){
      const scope=this.scope();
      if(/^[A-Za-z][A-Za-z0-9_]{0,47}$/.test(value)&&Object.prototype.hasOwnProperty.call(scope,value))return scope[value];
      if(/[+\-*/^(),]/.test(value)||Object.keys(scope).some(name=>value.includes(name)))return K.Expressions.evaluate(value,name=>{
        if(!Object.prototype.hasOwnProperty.call(scope,name))throw Error('Unknown parameter: '+name);
        return scope[name];
      });
      return value;
    }
    if(Array.isArray(value))return value.map(item=>this.resolve(item));
    if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).map(([name,item])=>[name,this.resolve(item,name)]));
    return value;
  }
  feature(id){return this.features.find(item=>item.id===id)||null;}
  add(type,params={},name='',id=''){
    if(!TYPES.has(type))throw Error('Unsupported feature type: '+type);
    let chosen=id;
    if(!chosen){let number=1;while(this.feature('f'+number))number++;chosen='f'+number;}
    if(this.feature(chosen))throw Error('Duplicate feature id: '+chosen);
    const atMarker=this.rollbackIndex===this.features.length;
    this.features.push({id:chosen,type,name:name||type,suppressed:false,params:clone(params)});
    if(atMarker)this.rollbackIndex++;
    return this.validate(),chosen;
  }
  remove(id){
    const index=this.features.findIndex(item=>item.id===id);
    if(index<0)throw Error('Feature not found: '+id);
    this.features.splice(index,1);
    if(this.rollbackIndex!==null&&this.rollbackIndex>index)this.rollbackIndex--;
    return this.validate(),this;
  }
  update(id,patch){
    const feature=this.feature(id);
    if(!feature)throw Error('Feature not found: '+id);
    for(const [key,value] of Object.entries(patch)){
      if(key==='id')throw Error('Feature id cannot be changed.');
      feature[key]=clone(value);
    }
    return this.validate(),this;
  }
  dependencies(id){
    const feature=this.feature(id);
    if(!feature)return [];
    const keys=new Set(['sketch','sketchId','sketch_id','pathSketch','sourceSketch','body','target','source','feature','workplane','workPlane','axis','plane','toFace','toVertex','to_face','to_vertex']);
    const refs=new Set();
    if(typeof feature.sketch_id==='string'&&feature.sketch_id)refs.add(feature.sketch_id);
    const walk=value=>{
      if(Array.isArray(value)){value.forEach(walk);return;}
      if(!value||typeof value!=='object')return;
      for(const [key,item] of Object.entries(value)){
        if(keys.has(key)){
          const ref=item&&typeof item==='object'&&!Array.isArray(item)?item.id:item;
          if(typeof ref==='string'&&ref)refs.add(ref);
        }
        walk(item);
      }
    };
    walk(feature.params||{});
    return [...refs];
  }
  canMove(id,index){
    const from=this.features.findIndex(item=>item.id===id);
    if(from<0||!Number.isInteger(index)||index<0||index>=this.features.length)return 'Invalid feature move.';
    if(from===index)return null;
    const positions=new Map(this.features.map((item,i)=>[item.id,i]));
    for(const ref of this.dependencies(id)){
      const position=positions.get(ref);
      if(position!==undefined&&position>=index)return 'Cannot move '+id+' before '+ref+': the feature depends on it.';
    }
    for(let i=0;i<this.features.length;i++){
      if(i===from)continue;
      if(this.dependencies(this.features[i].id).includes(id)&&i<=index)return 'Cannot move '+id+' after '+this.features[i].id+': that feature depends on it.';
    }
    return null;
  }
  move(id,index){
    const reason=this.canMove(id,index);
    if(reason)throw Error(reason);
    const from=this.features.findIndex(item=>item.id===id);
    const [feature]=this.features.splice(from,1);
    this.features.splice(index,0,feature);
    if(this.rollbackIndex!==null){
      const limit=this.rollbackIndex;
      this.rollbackIndex=from<limit&&index>=limit?limit-1:from>=limit&&index<limit?limit+1:limit;
    }
    return this.validate(),this;
  }
  setSuppressed(id,value){return this.update(id,{suppressed:!!value});}
  setRollback(index){if(index!==null&&(!Number.isInteger(index)||index<0||index>this.features.length))throw Error('Invalid rollbackIndex.');this.rollbackIndex=index;return this;}
  parametersView(){
    const model=new Set();
    for(const sketch of this.sketches)for(const dim of sketch.dimensions||[])
      if(dim&&dim.driving!==false&&typeof dim.name==='string'&&dim.name)model.add(dim.name);
    return this.parameters.map(row=>({...row,kind:model.has(row.name)?'model':'user'}));
  }
  setParameter(name,expression){
    if(!/^[A-Za-z][A-Za-z0-9_]{0,47}$/.test(name))throw Error('Invalid parameter name.');
    const row=this.parameters.find(item=>item.name===name);
    if(row)row.expression=expression;
    else this.parameters.push({name,expression});
    if(this.parameters.length>MAX_PARAMETERS)throw Error('Parameter limit is 128.');
    this.scope();
    this.markParameterDependents(name);
    return this;
  }
  editParameter(name,expression,unit='',comment=''){
    const old=this.parameters.map(row=>({...row}));
    const index=old.findIndex(row=>row.name===name);
    if(index<0)old.push({name,expression,unit,comment});
    else {old[index].expression=expression;if(unit)old[index].unit=unit;if(comment)old[index].comment=comment;}
    K.Expressions.parameters(old);
    if(old.length>MAX_PARAMETERS)throw Error('Parameter limit is 128.');
    this.parameters=old;
    this.markParameterDependents(name);
    return this;
  }
  renameParameter(from,to){
    if(!/^[A-Za-z][A-Za-z0-9_]{0,47}$/.test(to))throw Error('Invalid parameter name.');
    const old=this.parameters.map(row=>({...row}));
    if(!old.some(row=>row.name===from))throw Error('Unknown parameter: '+from);
    if(from!==to&&old.some(row=>row.name===to))throw Error('Duplicate parameter name: '+to);
    const pattern=new RegExp('(?<![A-Za-z0-9_])'+from+'(?![A-Za-z0-9_])','g');
    const walk=value=>{
      if(typeof value==='string')return value.replace(pattern,to);
      if(Array.isArray(value))return value.map(walk);
      if(value&&typeof value==='object')return Object.fromEntries(Object.entries(value).map(([k,v])=>[k,walk(v)]));
      return value;
    };
    const next=old.map(row=>({...row,name:row.name===from?to:row.name,expression:walk(row.expression)}));
    K.Expressions.parameters(next);
    this.parameters=next;
    this.features=this.features.map(walk);
    this.sketches=this.sketches.map(walk);
    this.markParameterDependents(to);
    return this;
  }
  removeParameter(name){
    const next=this.parameters.filter(row=>row.name!==name).map(row=>({...row}));
    K.Expressions.parameters(next);
    this.parameters=next;
    this.markParameterDependents(name);
    return this;
  }
  markParameterDependents(name){
    for(const sketch of this.sketches)if(JSON.stringify(sketch).includes(name))sketch.status='needs_rebuild';
    for(const feature of this.features)if(JSON.stringify(feature).includes(name))feature.status='needs_rebuild';
    return this;
  }
  serialize(){return {version:1,name:this.name,partNumber:this.partNumber,material:this.material,description:this.description,bomTitle:this.bomTitle,bomLevel:this.bomLevel,parameters:clone(this.parameters),sketches:clone(this.sketches),features:clone(this.features),rollbackIndex:this.rollbackIndex,...(this.origin!=null?{origin:clone(this.origin)}:{})};}
  failedFeatures(){return (this.result&&this.result.features||[]).filter(item=>item.status==='error');}
  bodies(){return (this.result&&this.result.bodies)||[];}
  request(options={}){
    // The local worker is single-slot. Queue requests so a live preview cannot
    // collide with an Apply or a second preview and be rejected with HTTP 429.
    const execute=()=>{
      const body=JSON.stringify({part:this.serialize(),tolerance:options.tolerance==null?0.1:options.tolerance});
      const send=options.fetch||root.fetch;
      if(typeof send!=='function')return Promise.reject(Error('Local rebuild server is not available.'));
      return send('/api/part/rebuild',{method:'POST',headers:{'Content-Type':'application/json','X-Axion-Client':'1'},body}).then(response=>{
        if(!response.ok)throw Error('Local part rebuild failed ('+response.status+').');
        return response.json();
      }).then(data=>{
        if(data.error||!data.result)throw Error(data.error||'Invalid rebuild response.');
        this.result=data.result;
        return data.result;
      });
    };
    const pending=(this._queue||Promise.resolve()).then(execute,execute);
    this._queue=pending.catch(()=>{});
    return pending;
  }
}
K.PartDocument=PartDocument;
if(typeof module!=='undefined'&&module.exports)module.exports=PartDocument;
})(typeof globalThis!=='undefined'?globalThis:this);
