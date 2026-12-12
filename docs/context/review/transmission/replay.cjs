'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const {worldgenFoundation:f}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const hash=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex');
const v=f.generationVersions;
const previous=require('../mainland/stages.json');
const read=file=>readFileSync(join(process.argv[2],file),'utf8').trim().split('\n').map(line=>JSON.parse(line));
for(const [seed,model,generationVersion] of [
    [1541067307,'transmission',v.transmissionExperiment],
    [2027109451,'transmission',v.transmissionExperiment],
    [42,'legacy',v.legacy],
    [2027109451,'default',v.independent],
    [1168653571,'mainland',v.mainlandExperiment]
]){
    const target=model==='transmission'?read('transmission.jsonl').find(r=>r.seed===seed):null;
    let packages;
    try{
        const result=f.runWorldGenFoundation(seed,{generationVersion,includeAdmission:model!=='legacy'});
        assert.equal(result.generationVersion,generationVersion);
        packages=['phase0','phase1','phase2'].map(k=>hash(result[k]));
        const expected=model==='legacy'
            ?Object.values(require('../f8t/closure/independent-datum/c3-adoption-verification.json').legacyMandatoryPackageHashes[seed])
            :target?target.packages:previous[seed][model].casePackages;
        assert.deepEqual(packages,expected);
        if(target) assert.deepEqual(result.admission,target.admission);
    }catch(error){
        if(!error.phase || !target || target.exported) throw error;
        assert.equal(error.generationVersion,generationVersion);
        assert.equal(error.message,target.reason);
        assert.equal(error.kind,target.status);
        assert.deepEqual(error.evidence.admission,target.admission);
    }
    console.log(JSON.stringify({seed,generationVersion,packages,reason:target?.reason,matched:true}));
}
