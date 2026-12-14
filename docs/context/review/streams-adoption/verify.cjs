'use strict';
// Fast cross-check of the saved ledgers. Reproduce the actual runs separately.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const rows = require('node:fs').readFileSync(__dirname+'/transition.jsonl','utf8')
    .trim().split('\n').map(l=>JSON.parse(l));
const {first,full,continued,holdouts} = require('./selection.json');
const {original,rebuilt,restored,stale} = require('./reuse.json');
const versions = require('./versions.json');
const compatibility = require('../causal-streams/compatibility.json');
const causal = compatibility.generationVersion;
const extra = [1,2].map(i=>createHash('sha256').update('paths/geographic-evolution/d0f0b09/'+i).digest().readUInt32BE());
assert.deepEqual(holdouts.map(item=>item.requestedSeed),extra);
assert.equal(versions.length,5);
const names = versions.map(row=>row.resume.generationVersion);
assert.equal(new Set(names).size,5);
for(const {resume,rejected} of versions) {
    assert.equal(resume.cursor,0);
    assert.deepEqual(rejected,names.filter(v=>v!==resume.generationVersion));
}
assert.equal(rows.length,20);
for(const seed of [2027808484,1168653571,42,3224355349,...extra]) {
    const group = rows.filter(row=>row.seed===seed);
    assert.deepEqual(group.map(r=>r.generationVersion),seed===2027808484?names:names.slice(0,3));
    const [legacy,c3,next] = group;
    assert.equal(legacy.phase0,c3.phase0);
    assert.notEqual(c3.streams,next.streams);
    assert.notEqual(c3.geography,next.geography);
    for(const r of group) {
        assert.equal(r.eligible,!r.reasons.length);
        assert.equal(Boolean(r.intake),r.phase!=='phase1');
        if(r.strict) assert(r.phase2 && r.wire && !r.kind);
        else assert(r.evidence && ['geographic','retryable_gameplay'].includes(r.kind));
    }
}
const initial = rows.find(row=>row.generationVersion===causal);
assert.equal(initial.strict,compatibility.accepted.hash);
assert.equal(initial.geography,original.package);
assert.equal(initial.intake,original.intake);
assert.deepEqual(original,restored);
assert.equal(rebuilt.source,stale.source);
assert.equal(stale.volatility,rebuilt.volatility);
assert.equal(stale.package,original.package);
assert.notEqual(rebuilt.package,stale.package);
assert.equal(first.hash,compatibility.cancelled.hash);
assert.equal(full.hash,continued.hash);
assert.deepEqual(full.attempts,continued.attempts);
assert.deepEqual(continued.seen,full.seen.slice(1));
assert.deepEqual(full.attempts.map(r=>r.strict),[false,false,true,true,true]);
for(const run of [first,full,continued,...holdouts]) {
    assert.equal(run.status,'cancelled');
    assert.equal(run.streamVersion,compatibility.streamVersion);
    assert.equal(run.admissionVersion,'geography-admission-v2');
    assert.equal(run.retryPolicy,'measured-suitability-v1');
    assert.equal(run.algorithm,'uint32-weyl-9e3779b9-v1');
    assert.equal(run.effectiveSeed,null);
    const start = run.attempts[0];
    const r = rows.find(x=>x.generationVersion===causal && x.seed===run.requestedSeed);
    assert.equal(start.status,r.kind);
    assert.deepEqual(start.reasons,r.reasons);
    assert.deepEqual(start.decision,r.predicates);
}
for(const name of names) {
    const group = rows.filter(r=>r.generationVersion===name);
    console.log(name,{runs:group.length,strict:group.filter(r=>r.strict).length,
        eligible:group.filter(r=>r.eligible).length,both:group.filter(r=>r.strict&&r.eligible).length});
}
