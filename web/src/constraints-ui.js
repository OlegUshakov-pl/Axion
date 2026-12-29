/* Planar constraint authoring, named parameters and explicit solver diagnostics. */
(function(root){
'use strict';
const K=root.Axion,C=K.Constraints,E=K.Expressions,P=K.Production,U=K.UI,esc=U.escape;
const cmds=[['constraint-add','Add constraint','GEOMCONSTRAINT','ortho'],['constraint-manage','Manage constraints','CONSTRAINTS','properties'],['parameter-edit','Parameters','PARAMETERS','table'],['constraint-solve','Solve sketch','SOLVE','snap'],['constraint-toggle','Enable / disable solving','CONSTRAINTMODE','lock'],['constraint-hints','Constraint bars','SHOWCONSTRAINTS','text'],['constraint-clear','Remove constraints','DELCONSTRAINT','delete']];
for(const[id,label,alias,icon]of cmds)U.commands.push({id,label,alias,icon,description:label+' — planar sketch parameters'});
for(const type of ['horizontal','vertical','coincident','parallel','perpendicular','tangent','concentric','equal','fixed'])U.commands.push({id:'gc-'+type,label:type[0].toUpperCase()+type.slice(1),alias:'GC'+type.replace('-','').toUpperCase(),icon:'ortho',description:'Create '+type+' geometric constraint'});
U.groups.Parametric=[{name:'Geometric',columns:[['gc-horizontal','gc-vertical','gc-coincident'],['gc-parallel','gc-perpendicular','gc-tangent'],['gc-concentric','gc-equal','gc-fixed']]},{name:'Dimensions and parameters',large:['constraint-add','parameter-edit']},{name:'Solve and inspect',large:['constraint-solve'],columns:[['constraint-manage','constraint-toggle','constraint-clear'],['constraint-hints']]}];
function select(key,label,rows,value){return `<div class="form-field"><label>${esc(label)}</label><select name="${key}">${rows.map(([v,t])=>`<option value="${esc(v)}"${String(v)===String(value)?' selected':''}>${esc(t)}</option>`).join('')}</select></div>`;}
const notice='<div class="dialog-note">Lines, straight polylines, points, circles and arcs on one saved sketch plane. Point anchors: start, end, mid, center, position, or a zero-based vertex index. Segment indices are zero-based. Tangency to an arc uses its underlying circle. Failed edits roll back.</div>';
function reportHTML(r){return `<table class="report-table"><tr><td>Status</td><td>${esc(r.status)}</td></tr><tr><td>Participating variables / equations</td><td>${r.variables} / ${r.equations}</td></tr><tr><td>Numerical rank / degrees of freedom</td><td>${r.rank} / ${r.degreesOfFreedom}</td></tr><tr><td>Redundant equations</td><td>${r.redundantEquations}</td></tr><tr><td>Maximum normalized residual</td><td>${r.maxResidual??0}</td></tr></table><p>Rank describes the local Jacobian, not a proof of global constraint independence. Unreferenced geometry is not included. Failure to converge is not a proof that a sketch has no solution.</p>`;}
K.installConstraintsUI=function(App){

  const draw=App.prototype.drawOverlay;
  App.prototype.drawOverlay=function(ctx){
   draw.call(this,ctx);this.constraintIconBounds=[];const st=C.state(this.doc);if(!st||this.constraintHints===false||this.sheet)return;
   const anchor=(r,segment=false)=>{const e=this.doc.byId.get(r.entity);if(!e||!this.doc.visible(e))return null;
   if(e.center){if(e.type==='ARC'&&['start','end','mid'].includes(r.point))return K.Geo.conicPoint(e,r.point==='end'?e.endAngle:r.point==='mid'?(e.startAngle||0)+K.Math.sweep(e.startAngle||0,e.endAngle)/2:e.startAngle||0);return e.center;}
   if(e.position)return e.position;const i=r.segment||0;if(segment||r.point==='mid')return K.Math.V.lerp(e.points[i],e.points[(i+1)%e.points.length],.5);return e.points[r.point==='end'?e.points.length-1:Number.isInteger(r.point)?r.point:0];
  };
  let values;try{values=E.parameters(st.parameters);}catch(_){return;}
  const cells=new Map();ctx.save();ctx.font='11px "Segoe UI",sans-serif';ctx.textBaseline='middle';ctx.setLineDash([]);
  for(const c of st.constraints.slice(0,128)){
   if(c.suppressed)continue;const a=anchor(c.a,['horizontal','vertical','parallel','perpendicular','collinear','equal','angle'].includes(c.type));if(!a)continue;const b=c.b?anchor(c.b):null,p=this.camera.project(b?K.Math.V.lerp(a,b,.5):a);if(p[0]<0||p[1]<0||p[0]>this.renderer.width||p[1]>this.renderer.height)continue;
   const k=Math.round(p[0]/28)+':'+Math.round(p[1]/28),n=cells.get(k)||0;cells.set(k,n+1);let text=({horizontal:'H',vertical:'V',fixed:'FIX', 'fix-entity':'FIX',coincident:'●',parallel:'∥',perpendicular:'⊥',equal:'=',concentric:'◎',tangent:'T'})[c.type]||c.type;
   if(['distance','distance-x','distance-y','radius','diameter','angle'].includes(c.type)){try{const value=E.evaluate(c.value,name=>values.get(name));text=String(c.value)+' = '+Number(value.toFixed(4))+(c.type==='angle'?'°':' '+(st.units||this.doc.units));}catch(_){text='Invalid expression';}}
   const w=ctx.measureText(text).width+12,x=Math.max(2,Math.min(this.renderer.width-w-2,p[0]+12)),y=Math.max(10,Math.min(this.renderer.height-12,p[1]-18-n*22));
   ctx.fillStyle=this.theme==='light'?'#e1f2f6':'#152d3a';ctx.fillRect(x,y-9,w,18);ctx.strokeStyle=st.enabled?'#54bfce':'#88929d';ctx.strokeRect(x,y-9,w,18);    ctx.fillStyle=this.theme==='light'?'#164a57':'#c2eff5';ctx.fillText(text,x+6,y);this.constraintIconBounds.push({id:c.id,x,y,w,h:18});
  }ctx.restore();
 };
  /* ---- constraint pick tool (click button, then pick points one by one) ---- */
  const SEG_TYPES=new Set(['horizontal','vertical','parallel','perpendicular','collinear','angle']);
  function gcPickLabel(st){const i=st.refs.length,ord=['first','second','third'][i]||(i+1);let noun='point';
   if(SEG_TYPES.has(st.type))noun='segment';
   else if(['radius','diameter','concentric'].includes(st.type))noun='circle/arc';
   else if(st.type==='tangent'||st.type==='equal')noun='line or circle';
   else if(st.type==='point-on-line'||st.type==='midpoint')noun=i===0?'point':'segment';
   else if(st.type==='point-on-circle')noun=i===0?'point':'circle';
   else if(st.type==='symmetric')noun=i<2?'point':'axis segment';
   return st.type+': pick '+ord+' '+noun;}
  function resolvePick(app,entities,p){
   const V=K.Math.V,tol=Math.max(14/(app.camera?.zoom||1),1e-9);let best=null;
   const consider=c=>{if(!best||c.dist<best.dist)best=c;};
   const segNear=(a,b)=>{const ab=V.sub(b,a),L=V.dot(ab,ab),t=L?Math.max(0,Math.min(1,V.dot(V.sub(p,a),ab)/L)):0;return V.add(a,V.mul(ab,t));};
   for(const e of entities){
    if(!['LINE','POLYLINE','POINT','CIRCLE','ARC'].includes(e.type))continue;
    if(e.points&&e.points.length){
     const pts=e.points,n=pts.length,closed=!!e.closed;
     pts.forEach((q,i)=>consider({entity:e,dist:V.dist(p,q),kind:'vertex',index:i,anchor:q,segment:closed?i%n:Math.min(i,Math.max(0,n-2))}));
     const segCount=closed?n:n-1;
     for(let i=0;i<segCount;i++){const a=pts[i],b=pts[(i+1)%n],q=segNear(a,b);consider({entity:e,dist:V.dist(p,q),kind:'segment',segment:i,anchor:q});const mid=V.lerp(a,b,.5);consider({entity:e,dist:V.dist(p,mid),kind:'mid',segment:i,anchor:mid});}
    }else if(e.center){
     consider({entity:e,dist:V.dist(p,e.center),kind:'center',anchor:e.center});
     const axes=K.Geo.conicAxes(e),r=V.len(axes.x);
     if(e.type==='ARC'){for(const nm of ['start','end','mid']){const ang=nm==='start'?(e.startAngle||0):nm==='end'?(e.endAngle??Math.PI*2):(e.startAngle||0)+K.Math.sweep(e.startAngle||0,e.endAngle??Math.PI*2)/2;const q=K.Geo.conicPoint(e,ang);consider({entity:e,dist:V.dist(p,q),kind:nm,anchor:q});}}
     const dir=V.sub(p,e.center);if(V.len(dir)>1e-9){const q=V.add(e.center,V.mul(V.norm(dir),r));consider({entity:e,dist:V.dist(p,q),kind:'edge',anchor:q});}
    }else if(e.position)consider({entity:e,dist:V.dist(p,e.position),kind:'position',anchor:e.position});
   }
   return best&&best.dist<=tol?best:null;
  }
  function segRefOf(hit){const e=hit.entity;if(!e.points||e.points.length<2)throw Error('Pick a point on a line or polyline segment.');return{entity:e.id,point:'start',segment:hit.segment??hit.index??0};}
  function pointRefOf(hit){const e=hit.entity,r={entity:e.id};
   if(hit.kind==='center')r.point='center';
   else if(hit.kind==='position')r.point='position';
   else if(hit.kind==='mid'||hit.kind==='segment'){r.point='mid';r.segment=hit.segment;}
   else if(hit.kind==='vertex')r.point=hit.index;
   else if(['start','end'].includes(hit.kind))r.point=hit.kind;
   else if(hit.kind==='edge')r.point='center';
   else r.point='start';
   return r;}
  function conicRefOf(hit){const e=hit.entity;if(!e.center)throw Error('Pick a circle or arc.');return{entity:e.id,point:'center'};}
  function refForPick(type,hit,idx){
   if(SEG_TYPES.has(type))return segRefOf(hit);
   if(type==='radius'||type==='diameter')return conicRefOf(hit);
   if(type==='concentric')return conicRefOf(hit);
   if(type==='tangent'||type==='equal')return hit.entity.center?conicRefOf(hit):segRefOf(hit);
   if(type==='point-on-line'||type==='midpoint')return idx===0?pointRefOf(hit):segRefOf(hit);
   if(type==='point-on-circle')return idx===0?pointRefOf(hit):conicRefOf(hit);
   if(type==='symmetric')return idx<2?pointRefOf(hit):segRefOf(hit);
   return pointRefOf(hit);
  }
  function applyPick(app,st,inSketch,part,mode){
   const{type,refs,picks}=st,doc=app.doc,V=K.Math.V;
   const spec={type};['a','b','c'].slice(0,refs.length).forEach((k,i)=>spec[k]=refs[i]);
   const frame=inSketch?(mode.plane):((C.state(doc)?.plane)||P.ensure(doc).ucs);
   const inv=K.Math.M.inverse(P.frame(frame)),local=p=>K.Math.M.point(inv,p).slice(0,2);
   if(['distance','distance-x','distance-y','radius','diameter','angle'].includes(type)){
    const unitFactor=inSketch?1:(P.MM[doc.units]||1)/(P.MM[C.state(doc)?.units||doc.units]||1),rnd=v=>Number((v*unitFactor).toFixed(6));
    if(type==='radius'||type==='diameter'){const r=V.len(K.Geo.conicAxes(picks[0].entity).x);spec.value=rnd(type==='radius'?r:2*r);}
    else if(type==='angle'){const dir=h=>{const pts=h.entity.points,i=h.segment??0;const a=local(pts[i%pts.length]),b=local(pts[(i+1)%pts.length]);return[b[0]-a[0],b[1]-a[1]];};const d1=dir(picks[0]),d2=dir(picks[1]);spec.value=Number((Math.atan2(d1[0]*d2[1]-d1[1]*d2[0],d1[0]*d2[0]+d1[1]*d2[1])*180/Math.PI).toFixed(6));}
    else{const pa=local(picks[0].anchor),pb=local(picks[1].anchor);spec.value=rnd(type==='distance'?Math.hypot(pb[0]-pa[0],pb[1]-pa[1]):type==='distance-x'?pb[0]-pa[0]:pb[1]-pa[1]);}
   }
   if(type==='fixed'&&inSketch)spec.target=local(picks[0].anchor);
   if(inSketch){
    if(!K.PartDocument)throw Error('Part sketch constraint support is not loaded.');
    const fresh=new K.PartDocument(K.clone(part.serialize()));
    const add=K.PartSketchConstrain?(f)=>K.PartSketchConstrain.addConstraint(f,mode.sketchId,spec):(f)=>f.addSketchConstraint(mode.sketchId,spec);
    doc.transaction('Add '+type+' constraint',()=>{add(fresh);fresh.solveSketch(mode.sketchId,{});doc.part=fresh.serialize();});
    app.part=fresh;app.partDoc=doc;
    app.toast&&app.toast('Constraint applied: '+type);
    return;
   }
   C.add(doc,spec);
   app.toast('Constraint applied: '+type+' \u00b7 '+doc.constraintReport.status+'; '+doc.constraintReport.degreesOfFreedom+' degrees of freedom.');
  }
  const oldPrompt=App.prototype.prompt;
  App.prototype.prompt=function(){if(this.tool?.id==='gc-pick'&&this.gcPick)return gcPickLabel(this.gcPick);return oldPrompt.call(this);};
  const oldAcceptPoint=App.prototype.acceptPoint;
  App.prototype.acceptPoint=function(p,screen=null){
   if(this.tool?.id!=='gc-pick')return oldAcceptPoint.call(this,p,screen);
   const st=this.gcPick;if(!st){this.cancel(false);return;}
   const mode=this.sketchMode?this.sketchMode():null,inSketch=!!(mode&&mode.active);
   const part=inSketch?(this.ensurePart?this.ensurePart():(mode.part?mode.part():null)):null;
   const sketch=inSketch&&part&&part.sketch?part.sketch(mode.sketchId):null;
   const entities=inSketch?(sketch?.entities||[]):this.doc.entities;
   let hit=null;try{hit=resolvePick(this,entities,p);}catch(e){this.fail(e);return;}
   if(!hit){const m='No geometry near the cursor \u2014 pick a point on a line, polyline, circle, arc or point.';if(this.toast)this.toast(m);this.log('CONSTRAIN',m);return;}
   let ref;try{ref=refForPick(st.type,hit,st.refs.length);}catch(e){if(this.toast)this.toast(e.message,true);this.log('CONSTRAIN',e.message);return;}
   st.picks.push(hit);st.refs.push(ref);
   this.updateToolPrompt();this.invalidate();
   if(st.refs.length>=st.need){const done=st;this.gcPick=null;try{applyPick(this,done,inSketch,part,mode);}catch(e){this.cancel(false);this.fail(e);return;}this.cancel(false);}
  };
 const prior=App.prototype.run;
 K.Commands.register(async function (id,...args) {
  if(!cmds.some(c=>c[0]===id)&&!id.startsWith('gc-'))return K.Commands.next(this, id, ...args);
  /* Commands started from the context menu must close it (the base handler
     normally does this), or the open menu swallows the first pick click. */
  const menu=document.getElementById('context-menu');if(menu)menu.hidden=true;
  this.cancel(false);const app=this,doc=this.doc,field=(...a)=>this.field(...a),s=C.state(doc),sel=doc.selected(true);
   if(id==='constraint-add'||id.startsWith('gc-')){
    const skm=this.sketchMode?this.sketchMode():null, geomList=(skm&&skm.active)?(((this.ensurePart?this.ensurePart():null)?.sketch?.(skm.sketchId)?.entities)||[]):doc.entities;
    if(!geomList.some(e=>['LINE','POLYLINE','POINT','CIRCLE','ARC'].includes(e.type)))throw Error('Draw sketch geometry first.');
    const type=id.startsWith('gc-')?id.slice(3):'distance';
    if(!C.TYPES[type])throw Error('Unknown constraint: '+type);
    /* Pick-first flow: press the constraint button, then pick the points /
       segments one by one in the viewport; the constraint applies on the
       last pick. */
    this.gcPick={type,need:C.TYPES[type],refs:[],picks:[]};
    this.tool={id:'gc-pick',points:[],params:{type},stage:'points'};
    this.log('CONSTRAIN',gcPickLabel(this.gcPick)+'.');
    this.updateToolPrompt();this.refreshRibbon();this.invalidate();
    const vp=document.getElementById('viewport');if(vp)vp.focus({preventScroll:true});
    return;
   }
  if(id==='parameter-edit'){
   const rows=s?.parameters||[],values=E.parameters(rows);
   this.dialog({title:'Named parameters',wide:true,html:`<p>Length constraints interpret values in <strong>${esc(s?.units||doc.units)}</strong>. Use dependent expressions such as <code>Width / 2</code>. Trigonometric functions use radians; <code>deg</code> converts degrees.</p><table class="report-table"><thead><tr><th>Name</th><th>Expression</th><th>Value</th><th>Delete</th></tr></thead><tbody>${rows.map((r,i)=>`<tr><td>${esc(r.name)}</td><td><input name="expression${i}" value="${esc(r.expression)}" maxlength="512" aria-label="Expression for ${esc(r.name)}"></td><td>${values.get(r.name)}</td><td><input type="checkbox" name="remove${i}" aria-label="Delete ${esc(r.name)}"></td></tr>`).join('')}</tbody></table><div class="form-grid">${field('name','New parameter name','','text','maxlength="48"')}${field('expression','New parameter expression','100','text','maxlength="512"')}</div><div class="dialog-note">Deleting a referenced parameter, introducing a cycle, or making the sketch inconsistent rejects the whole edit. Saving a .kcad file preserves parameters and constraints.</div>`,onSubmit:f=>doc.transaction('Edit sketch parameters',()=>{const st=C.state(doc,true);st.parameters=rows.filter((r,i)=>!f['remove'+i]).map(r=>({name:r.name,expression:f['expression'+rows.indexOf(r)]}));if(f.name.trim())st.parameters.push({name:f.name.trim(),expression:f.expression});E.parameters(st.parameters);})});return;
  }
  if(id==='constraint-manage'){
   const rows=s?.constraints||[];if(!rows.length){app.toast('No sketch constraints.');return;}
   this.dialog({title:'Constraint manager',wide:true,html:notice+`<p>Solving is ${s.enabled?'enabled':'disabled'}. Values use ${esc(s.units||doc.units)} and degrees.</p><table class="report-table"><thead><tr><th>Constraint / reference</th><th>Expression</th><th>Suppress</th><th>Delete</th></tr></thead><tbody>${rows.map((c,i)=>`<tr><td>${esc(c.type)}<br><small>${esc(c.a.entity)}${c.b?' → '+esc(c.b.entity):''}</small></td><td>${['distance','distance-x','distance-y','radius','diameter','angle'].includes(c.type)?`<input name="value${i}" value="${esc(c.value)}" maxlength="512" aria-label="Dimension ${i+1}">`:'—'}</td><td><input type="checkbox" name="suppress${i}" ${c.suppressed?'checked':''} aria-label="Suppress ${i+1}"></td><td><input type="checkbox" name="delete${i}" aria-label="Delete ${i+1}"></td></tr>`).join('')}</tbody></table>`,onSubmit:f=>doc.transaction('Edit sketch constraints',()=>{C.state(doc,true).constraints=rows.filter((c,i)=>!f['delete'+i]).map(c=>{const i=rows.indexOf(c),r={...c,suppressed:!!f['suppress'+i]};if(f['value'+i]!=null)r.value=f['value'+i];return r;});})});return;
  }
  if(id==='constraint-solve'){
   let r;doc.transaction('Solve constrained sketch',()=>{r=C.solve(doc);if(!r.converged)throw Error('Sketch did not converge; no geometry was changed. Conflicting residuals: '+r.conflicts.map(c=>c.type).join(', '));});
   this.dialog({title:'Sketch solver report',html:reportHTML(r),closeOnly:true,submit:'Close'});return;
  }
  if(id==='constraint-hints'){this.constraintHints=this.constraintHints===false;this.invalidate();return;}
  if(id==='constraint-toggle'){doc.transaction('Toggle constraint solving',()=>{const st=C.state(doc,true);st.enabled=!st.enabled;});app.toast(C.state(doc).enabled?'Constraint solving enabled.':'Constraint solving disabled; geometry can be edited freely.');return;}
  if(id==='constraint-clear'){this.dialog({title:'Remove all sketch constraints?',html:'<p>Geometry is retained. All sketch constraints and parameters will be removed. Undo restores them.</p>',submit:'Remove constraints',onSubmit:()=>doc.transaction('Remove sketch constraints',()=>{delete P.ensure(doc).parametric;})});return;}
  });
  /* ---- constraint icon click handler ---- */
  const __origPointerDown=App.prototype.pointerDown;
  App.prototype.pointerDown=function(e){
   if(this.tool && this.tool.id==='gc-pick')return __origPointerDown.call(this,e);
   if(e.button!==0)return __origPointerDown.call(this,e);
   const bounds=this.constraintIconBounds||[];
   if(bounds.length){
    const p=this.eventPoint(e);
    const hit=bounds.find(b=>p[0]>=b.x&&p[0]<=b.x+b.w&&p[1]>=b.y-9&&p[1]<=b.y+9);
    if(hit){e.preventDefault();e.stopPropagation();const doc=this.doc;doc.transaction('Delete constraint',()=>{const s=C.state(doc,true);s.constraints=s.constraints.filter(c=>c.id!==hit.id);});this.invalidate();return;}
   }
   return __origPointerDown.call(this,e);
  };
 };
})(window);
