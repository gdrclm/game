'use strict';
// Strict and selection evidence are distinct. Compare each with an explicit run.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const {worldgenFoundation:f,worldgenMacro:m} = require('../js/worldgen/foundation/node.cjs').loadWorldGen();
const prior = readFileSync(require.resolve('../docs/context/review/streams-adoption/transition.jsonl'),'utf8')
    .trim().split('\n').map(l=>JSON.parse(l));
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const generationVersion = 'worldgen-v1-causal-streams';
const streamVersion = 'phase0-streams-v1';
assert.equal(f.defaultGenerationVersion,generationVersion);
assert.equal(f.generationVersions.causal,generationVersion);
const pin = {generationVersion};
async function first(seed,options) {
    const controller = new AbortController();
    const result = await f.selectWorld(seed,{...options,signal:controller.signal,onAttempt:()=>controller.abort()});
    assert.equal(result.cursor,1);
    assert.equal(result.generationVersion,generationVersion);
    assert.equal(result.streamVersion,streamVersion);
    return result;
}
async function check(seed) {
    const ref = prior.find(r=>r.seed===seed && r.generationVersion===generationVersion);
    // Explicit call and strict import are replayed in streams-adoption/transition.cjs.
    try {
        const world = f.runWorldGenFoundation(seed,{includeAdmission:true});
        assert.equal(hash(world),ref.wire);
        assert.equal(world.phase0.streamVersion,streamVersion);
        const wire = JSON.stringify(world);
        assert.throws(()=>f.importWorldGenFoundation(wire),/incompatible/);
        assert.throws(()=>f.importWorldGenFoundation(wire,{generationVersion:f.generationVersions.independent}),/incompatible/);
        const broken = JSON.parse(wire);
        delete broken.phase0.outputs.phase1SafeSummaryBundle.streamVersion;
        assert.throws(()=>f.importWorldGenFoundation(JSON.stringify(broken),pin),/incompatible/);
    } catch (error) {
        if(ref.strict) throw error;
        assert.equal(error.generationVersion,generationVersion);
        assert.equal(error.streamVersion,streamVersion);
        assert.equal(error.kind,ref.kind);
        assert.equal(hash(error.evidence),ref.evidence);
    }
    const a = f.assessWorldSeed(seed);
    assert.deepEqual(a,f.assessWorldSeed(seed,pin));
    const selected = await first(seed);
    assert.deepEqual(selected,await first(seed,pin));
    assert.deepEqual(selected.history[0][0],a.attempt);
    assert.deepEqual(selected.world,a.world);
    assert.equal(selected.status,ref.strict?'accepted':'cancelled');
    if(ref.strict) assert.equal(hash(a.world),ref.wire);
    else assert.deepEqual(a.attempt.decision.predicates,ref.predicates);
    console.log(JSON.stringify({seed,status:a.attempt.status,attempt:hash(a.attempt),selection:hash(selected)}));
}
(async()=>{
    await check(2027808484);
    await check(42);
    for(const [cause,status] of [[new Error('I/O'),'execution'],['unknown','unknown']]) {
        m.generateMacroGeographyEndToEnd = ()=>{throw cause;};
        const stopped = await first(42);
        assert.equal(stopped.status,'stopped');
        assert.equal(stopped.history[0][0].status,status);
    }
})().catch(error=>{console.error(error);process.exitCode=1;});
