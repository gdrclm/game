'use strict';
const assert=require('node:assert/strict');
const { historical, cases, hash }=require('../tone-isolation/derivation.cjs');
const { worldgenPhase0:p, worldgenMacro:m }=historical;
const version=p.causalStreams.version;
// "alias" is a private intervention at the consumer, never a valid export.
const rows=['A','B','C','numeric','alias'].map(id=>{
    const args=cases[id==='alias'?'B':id];
    const {phase0Bundle:b,phase1SafeSummaryBundle:s}=p.createPhase0OrchestrationAdapter(version).run(...args).outputs;
    const input=structuredClone(s.phase1Input);
    if(id==='alias') input.worldSeedProfile.worldTone+='_alias';
    const profile=m.intakeMasterConstraints(input);
    assert.equal(profile.worldTone,input.worldSeedProfile.worldTone);
    const constraints=m.normalizePhase1SeedConstraints(profile);
    const out=m.generateMacroGeographyEndToEnd({macroSeed:profile.macroSeed,macroSeedProfile:profile,
        phase1Constraints:constraints,useObservedPlateContacts:true, independentSeaLevel:true,
        includeDebugArtifacts:false,attachDebugToPackage:false});
    return {id,tone:profile.worldTone,input:hash(input),profile:hash(b),streams:hash(b.worldSubSeedMap),
        constraints:hash(constraints),geography:hash(out.macroGeographyPackage),handoff:hash(out.macroGeographyHandoffPackage)};
});
assert.equal(new Set(rows.map(r=>r.input)).size,5);
for(const key of ['constraints','streams','geography','handoff']) assert.equal(new Set(rows.map(r=>r[key])).size,1,key);
console.log(JSON.stringify(rows,null,2));
