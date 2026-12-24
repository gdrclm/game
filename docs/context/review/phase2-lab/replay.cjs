'use strict';
// Consume retained exports or reconstruct only the two named integration controls.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {loadWorldGen}=require('../../../../js/worldgen/foundation/node.cjs');
const {hash}=require('../atlas4/core.cjs');
const ref=require('../atlas4/evidence/runtime.json');
const {worldgenFoundation:f}=loadWorldGen();
assert.equal(f.defaultGenerationVersion,ref.canonical);
assert.equal(f.retryPolicy,ref.policy);
const dir=process.argv[2];
fs.mkdirSync(dir,{recursive:true});
const rows=[];
for(const [name,seed] of [['causal',2027808484],['legacy',3224355349]]){
    const generationVersion=f.generationVersions[name];
    const expected=ref.fixtures.find(v=>v.generationVersion===generationVersion&&v.seed===seed);
    assert(expected?.exported);
    const file=join(dir,name+'-'+seed+'.wire');
    if(!fs.existsSync(file)){
        const control=f.runWorldGenFoundation(seed,{generationVersion,includeAdmission:true});
        assert.equal(hash(control),expected.hash);
        fs.writeFileSync(file,JSON.stringify(control),{flag:'wx'});
    }
    const wire=fs.readFileSync(file,'utf8');
    assert.equal(hash(JSON.parse(wire)),expected.hash);
    const b=f.importWorldGenFoundation(wire,{generationVersion});
    assert.equal(wire===JSON.stringify(b),true,'strict replay mismatch');
    const phases=[b.phase0,b.phase1,b.phase2].map(hash);
    assert.deepEqual(phases,expected.phases);
    rows.push({seed,generationVersion,bytes:Buffer.byteLength(wire),hash:hash(b),phases,strictReplay:true});
    console.error(name,seed,'strict replay',hash(b));
}
console.log(JSON.stringify(rows,null,1));
