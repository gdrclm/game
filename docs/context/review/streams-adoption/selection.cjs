'use strict';
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const {worldgenFoundation:f} = require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const versions = Object.values(f.generationVersions);
const generationVersion = f.generationVersions.causal;
async function sample(seed, limit, resume) {
    const control = new AbortController();
    const seen = [];
    const result = await f.selectWorld(seed, {generationVersion, resume, signal:control.signal,
        onAttempt(row, cursor) {
            seen.push(row.seed);
            if (cursor === limit) control.abort();
        }});
    const rows = result.history.flat();
    assert.equal(result.status,'cancelled');
    assert.equal(result.cursor,limit);
    assert.deepEqual(seen,rows.slice(resume?.cursor || 0).map(x=>x.seed));
    assert.equal(new Set(rows.map(x=>x.seed)).size,limit);
    rows.forEach((row,i)=>assert.equal(row.seed,(seed+Math.imul(i,0x9e3779b9))>>>0));
    return {result,seen};
}
function summarize({result,seen}) {
    const {history,world,...meta} = result;
    return {...meta,seen,hash:hash(result),history:hash(history),attempts:history.flat().map(row=>({
        seed:row.seed,strict:row.strictExport,status:row.status,phase:row.phase,reasons:row.admission.reasons.map(x=>x.code),
        decision:row.decision?.predicates,hash:hash(row)
    }))};
}
(async()=>{
    const full = await sample(42,5);
    const first = await sample(42,1);
    assert.equal(hash(first.result),require("../causal-streams/compatibility.json").cancelled.hash);
    const resume = JSON.parse(JSON.stringify(first.result));
    for (const other of versions.filter(x=>x!==generationVersion)) {
        await assert.rejects(f.selectWorld(42,{generationVersion:other,resume,signal:AbortSignal.abort()}),/checkpoint/);
    }
    const continued = await sample(42,5,resume);
    assert.equal(JSON.stringify(continued.result),JSON.stringify(full.result));
    const holdouts = [];
    for (const seed of [302201402,1888564794]) holdouts.push(summarize(await sample(seed,1)));
    console.log(JSON.stringify({full:summarize(full),first:summarize(first),continued:summarize(continued),holdouts},null,2));
})().catch(e=>{console.error(e);process.exitCode=1;});
