'use strict';
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const {worldgenFoundation:f} = require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const prior = require('../streams-adoption/selection.json').full;
const saved = JSON.parse(require('node:fs').readFileSync(process.argv[2],'utf8'));
assert.equal(hash(saved),prior.hash);
const pinned = {generationVersion:f.generationVersions.causal,admissionVersion:'geography-admission-v2',
    retryPolicy:'measured-suitability-v1'};
async function search(resume) {
    const seen = [];
    const controller = new AbortController();
    const result = await f.selectWorld(42,{...(resume && {...pinned,resume}),signal:controller.signal,
        onAttempt(row,cursor) {
            assert.equal(cursor,seen.length+1+(resume?.cursor||0));
            assert.equal(row.seed,(42+Math.imul(cursor-1,0x9e3779b9))>>>0);
            seen.push(row.seed);
            console.error(cursor,row.seed,row.status);
            if(cursor===8) controller.abort();
        }});
    assert.equal(result.generationVersion,pinned.generationVersion);
    assert.equal(result.streamVersion,'phase0-streams-v1');
    assert.equal(result.algorithm,'uint32-weyl-9e3779b9-v1');
    assert.deepEqual(result.history.flat().slice(0,5),saved.history.flat());
    assert.equal(result.cursor,new Set(result.history.flat().map(r=>r.seed)).size);
    if(result.status==='cancelled') assert.equal(result.cursor,8);
    else {
        assert.equal(result.status,'accepted');
        assert.equal(result.effectiveSeed,seen.at(-1));
        assert.equal(result.world.phase0.outputs.phase0Bundle.worldSeedProfile.worldSeed,result.effectiveSeed);
    }
    return {result,seen};
}
(async()=>{
    const signal = AbortSignal.abort();
    assert.deepEqual(await f.selectWorld(42,{...pinned,signal,resume:saved}),saved);
    await assert.rejects(f.selectWorld(42,{signal,resume:saved}),/checkpoint/);
    await assert.rejects(f.selectWorld(43,{...pinned,signal,resume:saved}),/checkpoint/);
    for(const k of ['algorithm','admissionVersion','retryPolicy','streamVersion','generationVersion','requestedSeed']) {
        for(const value of [undefined,'invalid']) {
            const resume = {...saved,[k]:value};
            await assert.rejects(f.selectWorld(42,{...pinned,signal,resume}),/checkpoint/);
        }
    }
    for(const generationVersion of Object.values(f.generationVersions).filter(v=>v!==pinned.generationVersion))
        await assert.rejects(f.selectWorld(42,{...pinned,generationVersion,signal,resume:saved}),/checkpoint/);
    const continued = await search(saved);
    const direct = await search();
    assert.equal(JSON.stringify(direct.result),JSON.stringify(continued.result));
    assert.deepEqual(continued.seen,direct.seen.slice(5));
    const {history,world,...header} = direct.result;
    console.log(JSON.stringify({checkpoint:hash(saved),...header,continued:continued.seen,continuous:direct.seen,
        directHash:hash(direct.result),continuedHash:hash(continued.result),world:world&&hash(world),
        attempts:history.flat().map(row=>({seed:row.seed,status:row.status,phase:row.phase,strict:row.strictExport,
            reasons:row.admission.reasons,decision:row.decision?.predicates,hash:hash(row)}))},null,2));
})().catch(error=>{console.error(error);process.exitCode=1;});
