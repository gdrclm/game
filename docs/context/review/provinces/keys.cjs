'use strict';
const assert=require('node:assert/strict');
const {worldgenPhase0:p,worldgenMacro:m,worldgenFoundation:f}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const {hash}=require('../local-material/material.cjs');
const rows=require('../bounded/results.json').rows.slice(0,6);
const ledger=require('../inheritance/ledger.json').worlds;
assert.equal(f.defaultGenerationVersion,f.generationVersions.causal);
console.log(JSON.stringify(rows.map(({seed,key})=>{
    const row={seed};
    for(const [name,version] of [['historical',undefined],['causal',p.causalStreams.version]]){
        const bundle=p.createPhase0OrchestrationAdapter(version).run(seed).outputs.phase0Bundle;
        const macroSeed=bundle.worldSubSeedMap.macroGeographySeed;
        row[name]={generation:name==='historical'?f.generationVersions.independent:f.generationVersions.causal,
            streams:version??null,profile:hash(bundle),map:hash(bundle.worldSubSeedMap),macroSeed,
            key:m.deriveMacroSubSeed(macroSeed,'macro.inheritedBodies.labV1'),
            inventory:m.referenceBasinWaterInventory(macroSeed,require('../earth/ledger.json').H)};
    }
    assert.equal(row.historical.key,key);
    assert.equal(row.historical.profile,hash(ledger[seed].info.profile));
    assert.notEqual(row.historical.macroSeed,row.causal.macroSeed);
    return row;
}),null,1));
