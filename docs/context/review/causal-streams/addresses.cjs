'use strict';
const assert = require('node:assert/strict');
const { historical, cases, get } = require('../tone-isolation/derivation.cjs');
const p = historical.worldgenPhase0;
const { derive, resolve, version } = p.causalStreams;
assert.equal(version,'phase0-streams-v1');
const entries = p.getPhaseSubSeedNamespaceRegistry();
function oracle(root, e, i) {
    const key = ['root:'+root,'version:phase0-streams-v1','namespace:'+e.namespaceId,'contractKey:'+e.contractKey];
    if (i) key.push('collisionIndex:'+i);
    return Number(Buffer.from(key.join('|')).reduce((h,b)=>BigInt.asUintN(32,(h ^ BigInt(b))*16777619n),2166136261n));
}
for (const seed of [2027808484,1168653571,42,3224355349]) {
    const seeds = derive(seed);
    assert.equal(new Set(Object.values(seeds)).size,14);
    for (const e of entries) {
        const used = new Set();
        for (let i=0;i<=entries.length;i++) {
            const actual = resolve(seed,e,used);
            assert.equal(actual,oracle(seed,e,i));
            if (!i) assert.equal(actual,seeds[e.contractKey]);
            used.add(actual);
        }
        assert.throws(()=>resolve(seed,e,used), /distinct/);
        assert.notEqual(seeds[e.contractKey],derive(seed===42?1168653571:42)[e.contractKey]);
    }
}
const rows = ['A','B','C','numeric'].map(id=>{
    const {worldSeedProfile: profile,worldSubSeedMap} = get(historical,...cases[id]).outputs.phase0Bundle;
    return {id,tone:profile.worldTone,value:profile.dynastyPressure,old:worldSubSeedMap,new:derive(profile.worldSeed)};
});
assert.notEqual(rows[0].tone,rows[1].tone);
for (const row of rows) assert.deepEqual(row.new, rows[0].new);
assert.deepEqual(rows[1].old,rows[2].old);
for(const k of Object.keys(rows[0].old)){
    assert.notEqual(rows[0].old[k],rows[1].old[k]);
    assert.notEqual(rows[1].old[k],rows[3].old[k]);
}
console.log(JSON.stringify(rows,null,2));
