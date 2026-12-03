/* Run: node tests/part-persistence.test.js — .kcad version 4 part round trip. */
'use strict';
const assert=require('node:assert/strict');
for(const file of ['math','geometry','model','csg','exchange','production','constraints','part-document','part-sketches'])require('../web/src/'+file+'.js');
const K=globalThis.Kestrel,results=[];
function test(name,fn){try{fn();results.push({name,status:'passed'});console.log('PASS',name);}catch(error){results.push({name,status:'failed',error:error.message});console.error('FAIL',name,error.stack);}}

test('a part document survives a native project save and open',()=>{
  const doc=new K.Drawing('Plate'),part=doc.part=new K.PartDocument({version:1,parameters:[{name:'w',expression:'60'}],
    sketches:[{id:'sk1',name:'Profile',plane:{type:'xy'},entities:[],constraints:[],projected:[]}],
    features:[{id:'f1',type:'extrude',params:{sketch:'sk1',profile:0,vector:[0,0,10]}}]}).serialize();
  const data=doc.serialize();
  assert.equal(data.version,4);
  assert.deepEqual(data.part,part);
  const reopened=K.Drawing.from(JSON.parse(JSON.stringify(data)));
  assert.deepEqual(reopened.part,part);
  assert.equal(reopened.part.features.length,1);
});

test('version 2 projects still open with no part',()=>{
  const legacy=new K.Drawing('Legacy').serialize();
  legacy.version=2;delete legacy.part;
  const reopened=K.Drawing.from(legacy);
  assert.equal(reopened.part,null);
  assert.equal(reopened.serialize().version,4);
});

test('malformed part records are rejected on load',()=>{
  const data=new K.Drawing('Bad').serialize();
  data.part={version:2,features:[]};
  assert.throws(()=>K.Drawing.from(data),/part document/);
  data.part={version:1,features:[{id:'',type:'extrude'}]};
  assert.throws(()=>K.Drawing.from(data),/part document/);
});

const failed=results.filter(item=>item.status==='failed').length;
require('node:fs').mkdirSync(require('node:path').join(__dirname,'results'),{recursive:true});
require('node:fs').writeFileSync(require('node:path').join(__dirname,'results','part-persistence-results.json'),JSON.stringify(
  {suite:'parametric part persistence',passed:results.length-failed,failed,tests:results},null,2)+'\n');
console.log(`Part persistence: ${results.length-failed} passed, ${failed} failed`);
process.exitCode=failed>0?1:0;
