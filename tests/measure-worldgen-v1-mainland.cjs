'use strict';

const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const { join } = require('node:path');
const previous = require('../docs/context/review/selection/verification.json');
const retry = require('../docs/context/review/retry/verification.json');
const history = require('../docs/context/review/retry/attempts.json').searches;
const { worldgenFoundation:f, worldgenRetry:policy } = require('../js/worldgen/foundation/node.cjs').loadWorldGen();
const prior = [...Object.values(previous.cohorts).flat(),...Object.keys(retry.fresh).map(Number)];
const requests = [...history.admissionHoldout,...history.transportControls,...history.retryHoldout];
const used = new Set([...retry.cases.map(row=>row.seed),
    ...Object.values(history).flat().flatMap(log=>log.attempts.map(row=>row.seed))]);
const fresh = Array.from({length:16},(_,i)=>{
    const digest = createHash('sha256').update('Paths/Mainland/06A/v1/'+i).digest();
    return i*2**28+(digest.readUInt32BE(0)&0xfffffff);
});
assert.equal(new Set(prior).size,413);
assert.equal(requests.length,37);
assert.equal(new Set(fresh).size,16);
assert(fresh.every(seed=>!used.has(seed)));
const generationVersion = f.generationVersions.mainlandExperiment;
const shard = Number(process.argv[2]);
assert(Number.isInteger(shard) && shard>=0 && shard<requests.length);
const batch = prior.filter((_,i)=>i%requests.length===shard);
const measure = (mode,seeds,repeat) => {
    const script = join(__dirname,'measure-worldgen-v1-causal-reconciliation.cjs');
    const result = spawnSync(process.execPath,[script,'--candidate',mode,'--admission',
        ...(repeat?['--repeat']:[]),...seeds.map(String)], {
        encoding:'utf8', env:{...process.env,MAINLAND_OBSERVE:'1'}, maxBuffer:16*1024**2
    });
    if (result.stderr) process.stderr.write(result.stderr);
    if (result.stdout) process.stdout.write(result.stdout);
    assert.equal(result.status,0);
    const rows = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
    assert.deepEqual(rows.map(row=>row.seed),seeds);
    for (const row of rows) {
        const experimental=mode==='mainland';
        assert.equal(row.generationVersion,experimental ? generationVersion : f.generationVersions.independent);
        if (!row.observation) {
            assert(!row.exported && ['integrity','execution','unknown'].includes(row.status));
            continue;
        }
        const {contactEvidence, morphology,water}=row.observation;
        assert.equal(contactEvidence.comparison.deformation,experimental?'finite_shared_face_load_v1':undefined);
        assert(morphology.axes.every(err=>experimental ? err<2e-6 : err>0.99999));
        assert(Math.abs(water.inventory.equivalentDepth-water.afterVolcanism.equivalentDepth)<1e-6);
        if(row.exported) assert.equal(row.phase2Data.causalSourceReplay,'pass');
        if(row.status==='retryable_gameplay') assert(row.decision.verified);
    }
};
async function main() {
    // Limit sample size only in this CI observer. Preserve all stopped attempts.
    const {requestedSeed}=requests[shard];
    const controller=new AbortController();
    const result=await f.selectWorld(requestedSeed,{generationVersion,signal:controller.signal,
        onAttempt:(_,count)=>{if(count===32)controller.abort();}});
    const {history:pages,world,...selection}=result;
    const attempts=pages.flat();
    console.log(JSON.stringify({selection,attempts}));
    assert.equal(selection.retryPolicy,policy.version);
    assert.equal(attempts.length,selection.cursor);
    assert(attempts.slice(0,-1).every(policy.canRetry));
    if(selection.status==='accepted') {
        assert(world.admission.eligible && attempts.at(-1).strictExport);
        assert.equal(selection.effectiveSeed,attempts.at(-1).seed);
    } else if(selection.status==='stopped') assert(!policy.canRetry(attempts.at(-1)));
    else assert(selection.status==='cancelled' && attempts.length===32);
    for(let i=0;i<batch.length;i+=4) measure('mainland',batch.slice(i,i+4),false);
    if(shard<fresh.length){
        measure('versioned',[fresh[shard]],true);
        measure('mainland',[fresh[shard]],true);
    }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
