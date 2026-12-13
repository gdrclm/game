'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const {worldgenPhase0:p,worldgenMacro:m}=require(process.cwd()+'/js/worldgen/foundation/node.cjs').loadWorldGen();
const seed=2027808484;
const read=options=>p.createPhase0OrchestrationAdapter().run(seed,options).outputs;
const {worldSeed,worldTone,...controls}=read().phase0Bundle.worldSeedProfile;
const diff=(a,b)=>Object.keys(a).filter(k=>hash(a[k])!==hash(b[k]));
const base=read({hardConstraintsProfile:controls});
const take=v=>m.intakeMasterConstraints(v.phase1SafeSummaryBundle);
const normalized=v=>m.normalizePhase1SeedConstraints(take(v));
const trials={};
for(const key of [...Object.keys(controls),'worldPresetMode']){
    const b=key==='worldPresetMode'?read({hardConstraintsProfile:controls,worldPresetMode:'probe'}):
        read({hardConstraintsProfile:{...controls,[key]:controls[key]+.03}});
    const changedSeeds=diff(b.phase0Bundle.worldSubSeedMap,base.phase0Bundle.worldSubSeedMap);
    trials[key]={changedSeeds,profile:diff(base.phase0Bundle.worldSeedProfile,b.phase0Bundle.worldSeedProfile),
        intake:diff(take(base),take(b)),normalized:diff(normalized(base),normalized(b)),valid:b.phase0Bundle.validationReport.isValid};
}
const macroSeed=base.phase0Bundle.worldSubSeedMap.macroGeographySeed;
const build=m.buildRegionalArchipelago;
function run(key){
    const args=normalized(base);
    if(key)args[key]+=.1;
    const out={args};
    m.buildRegionalArchipelago=v=>{
        for(const k of ['bed','storm','hotspotUplift','fracture','chain'])if(v[k])out[k]=hash(v[k]);
        return build(v);
    };
    const {macroGeographyPackage:g,macroGeographyHandoffPackage:h}=m.generateMacroGeographyEndToEnd({
        macroSeed,macroSeedProfile:{...take(base),...args},phase1Constraints:args,
        useObservedPlateContacts:true,independentSeaLevel:true,attachDebugToPackage:false});
    for(const k of ['continents','plates','archipelagoRegions','macroRoutes','mountainSystems','riverBasins','chokepoints'])out[k]=hash(g[k]);
    out.grid=hash(g.regionalArchipelago.elevationRaster);
    out.handoff=hash(h);
    out.records=g.regionalArchipelago.islandRecords.length;
    return out;
}
const baseline=run();
const runs={};
for(const key of Object.keys(baseline.args)){
    const state=run(key);
    runs[key]={state,changed:diff(baseline,state)};
    console.log(key,runs[key].changed);
}
assert.deepEqual(run(),baseline);
fs.writeFileSync(__dirname+'/phase.json',JSON.stringify({seed,macroSeed,trials,baseline,runs},null,1)+'\n');
