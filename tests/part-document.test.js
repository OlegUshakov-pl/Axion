/* Run: node tests/part-document.test.js — feature-list editing and rebuild client. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints'])require('../web/src/'+file+'.js');
const PartDocument=require('../web/src/part-document.js');
const K=globalThis.Kestrel;
const results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(error){results.push({name,status:'failed',error:error.message});console.error('FAIL',name,'\n ',error.stack);}}
const base=()=>({version:1,name:'Bracket',parameters:[{name:'w',expression:'60'},{name:'h',expression:'w/3'}],
  features:[{id:'f1',type:'extrude',name:'Plate',params:{profile:{type:'polyline',points:[[0,0,0],['w',0,0],['w','h',0],[0,'h',0]]},vector:[0,0,10]},suppressed:false},
            {id:'f2',type:'fillet',name:'Fillet',params:{radius:1,edges:[{id:'e-a1b2c3d4e5',fingerprint:{type:'LINE',center:[0,0,5]}}]}}]});

test('feature list serializes and round-trips without losing parameters',()=>{
  const part=new PartDocument(base());
  assert.deepEqual(part.serialize(),new PartDocument(part.serialize()).serialize());
  assert.equal(part.scope().w,60);
  assert.equal(part.scope().h,20);
});
test('editing keeps ids, suppression, rollback and order consistent',()=>{
  const part=new PartDocument(base());
  assert.equal(part.add('cut',{operation:'cut'},'Bore','f3'),'f3');
  assert.equal(part.features.length,3);
  part.update('f1',{name:'Base plate'}).setSuppressed('f3',true);
  assert.equal(part.feature('f1').name,'Base plate');
  assert.equal(part.feature('f3').suppressed,true);
  part.move('f3',0);
  assert.deepEqual(part.features.map(f=>f.id),['f3','f1','f2']);
  part.setRollback(2);
  assert.equal(part.features.length,part.rollbackIndex+1);
  part.remove('f3');
  assert.equal(part.rollbackIndex,1);
  part.setRollback(null);
  assert.equal(part.rollbackIndex,null);
});
test('rollback marker advances when a feature is appended at the marker',()=>{
  const part=new PartDocument(base());
  part.setRollback(2);
  const id=part.add('box',{width:5,depth:5,height:5},'Boss');
  assert.equal(part.rollbackIndex,3);
  assert.equal(part.feature(id).type,'box');
  part.add('box',{width:1,depth:1,height:1},'Late',id+'x');
  assert.equal(part.rollbackIndex,4);
});
test('moving a feature across the marker adjusts it in both directions',()=>{
  const part=new PartDocument(base());
  part.add('box',{width:5,depth:5,height:5},'Boss','f3');
  part.setRollback(2);
  part.move('f1',2);
  assert.equal(part.rollbackIndex,1);
  part.move('f3',0);
  assert.equal(part.rollbackIndex,2);
});
test('parameter expressions are resolved but metadata strings stay literal',()=>{
  const part=new PartDocument(base());
  assert.deepEqual(part.resolve(['w','w*2','polyline',{id:'e-a1b2c3d4e5',name:'w'}],null),[60,120,'polyline',{id:'e-a1b2c3d4e5',name:'w'}]);
  part.setParameter('w','80');
  assert.equal(part.scope().h,80/3);
  assert.throws(()=>part.setParameter('bad','1+'));
});
test('invalid feature definitions and duplicate ids are rejected',()=>{
  assert.throws(()=>new PartDocument({version:2,features:[]}),/version/);
  assert.throws(()=>new PartDocument({features:[{id:'x',type:'extrude'},{id:'x',type:'box'}]}),/duplicate/);
  assert.throws(()=>new PartDocument({features:[{id:'x',type:'python'}]}),/Unsupported/);
  const many={features:Array.from({length:257},(_,i)=>({id:'f'+i,type:'box'}))};
  assert.throws(()=>new PartDocument(many),/limit/);
});
test('rebuild request posts the feature list and stores the result',()=>{
  const part=new PartDocument(base());
  const seen=[];
  const fake=(url,options)=>{
    seen.push({url,options,body:JSON.parse(options.body)});
    return Promise.resolve({ok:true,status:200,json:()=>Promise.resolve({result:{
      hash:'abc',bodies:[{name:'Plate',volume:24000}],features:[{id:'f1',status:'built'},{id:'f2',status:'error',error:'lost'}]}})});
  };
  return part.request({fetch:fake}).then(result=>{
    assert.equal(seen[0].url,'/api/part/rebuild');
    assert.equal(seen[0].options.headers['X-Kestrel-Client'],'1');
    assert.equal(seen[0].body.part.features.length,2);
    assert.equal(result.hash,'abc');
    assert.equal(part.bodies().length,1);
    assert.equal(part.failedFeatures()[0].error,'lost');
  });
});
test('rebuild reports server errors without storing a stale result',()=>{
  const part=new PartDocument(base());
  const fake=()=>Promise.resolve({ok:false,status:422,json:()=>Promise.resolve({error:'kernel unavailable'})});
  return part.request({fetch:fake}).then(()=>{throw Error('error was not reported');},error=>{
    assert.match(error.message,/422/);
    assert.equal(part.result,null);
  });
});
const failed=results.filter(item=>item.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-document-results.json'),JSON.stringify(
  {suite:'parametric part document client',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Part document: ${results.length-failed} passed, ${failed} failed`);
process.exitCode=failed>0?1:0;
