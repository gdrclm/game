'use strict';
// This private loader never writes a replacement stage into a saved world.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const {worldgenPhase0:p,worldgenMacro:m,worldgenPhase2:t} =
    require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const prior = require('node:fs').readFileSync(__dirname+'/../causal-streams/interventions.jsonl','utf8')
    .trim().split('\n').map(l=>JSON.parse(l));
const base = prior[0], trial = prior.find(r=>r.axis==='environmentalVolatility');
const freeze = p.createPhase0OrchestrationAdapter(p.causalStreams.version);
const initial = freeze.run(base.seed).outputs;
const {worldSeed,worldTone,...axes} = initial.phase0Bundle.worldSeedProfile;
const changed = freeze.run(worldSeed,{hardConstraintsProfile:{...axes,environmentalVolatility:trial.value}}).outputs;
const keys = ['tectonicSkeleton','reliefElevation','hydrosphere','marineCarving','riverSystem'];
const climate = m.generateClimateEnvelope;
let prefix,oldClimate;
m.generateClimateEnvelope = input=>{
    const out = climate(input);
    if(!prefix) {
        prefix = Object.fromEntries(keys.map(k=>[k,input[k]]));
        oldClimate = out;
    }
    return out;
};
function observe(frozen,provided,expected) {
    const macroSeedProfile = m.intakeMasterConstraints(frozen.phase1SafeSummaryBundle);
    const phase1Constraints = m.normalizePhase1SeedConstraints(macroSeedProfile);
    const {macroGeographySeed:macroSeed,pressureSeed,rhythmSeed} = frozen.phase0Bundle.worldSubSeedMap;
    assert.deepEqual(frozen.phase0Bundle.worldSubSeedMap,base.streams);
    const {macroGeographyPackage:g,macroGeographyHandoffPackage:h} = m.generateMacroGeographyEndToEnd({
        macroSeed,macroSeedProfile,phase1Constraints,useObservedPlateContacts:true,independentSeaLevel:true,
        includeDebugArtifacts:false,attachDebugToPackage:false,...provided
    });
    const b = t.createPhase2InputBundle({macroGeographyPackage:g,macroGeographyHandoffPackage:h,pressureSeed,rhythmSeed});
    assert.equal(g.validationReport.isValid,true);
    assert.equal(hash(g),expected.package);
    assert.equal(hash(h),expected.handoff);
    assert.equal(hash(b),expected.intake.all);
    const r = g.regionalArchipelago, grid = r.grid;
    const values = prefix.marineCarving.outputs.fields.finalRelativeElevationField.values;
    assert.equal(hash(values),expected.signed);
    const raster = m.decodeRegionalElevation(r);
    assert.deepEqual(m.encodeRegionalElevation(raster),r.elevationRaster);
    return {volatility:phase1Constraints.environmentalVolatility,source:b.sourceMacroGeographyPackageId,
        package:hash(g),handoff:hash(h),intake:hash(b),valid:g.validationReport.isValid,
        bounds:g.worldBounds,negative:values.filter(x=>x<0).length,grid,regional:hash(r.elevationRaster),
        islands:r.islandRecords.length,witnesses:r.continuityEvidence.length};
}
const original = observe(initial,{},base);
const digest = () => Object.fromEntries(keys.map(k=>[k,hash(prefix[k])]));
const before = digest();
const rebuilt = observe(changed,prefix,trial);
const restored = observe(initial,prefix,base);
// Negative characterization of the *current* low-level contract. Revisit when invalidation is added.
const stale = observe(changed,{...prefix,climateEnvelope:oldClimate},base);
assert.deepEqual(before,digest());
assert.deepEqual(restored,original);
assert.equal(stale.volatility,rebuilt.volatility);
assert.equal(rebuilt.source,original.source);
assert.notEqual(rebuilt.package,stale.package);
console.log(JSON.stringify({before,original,rebuilt,restored,stale},null,2));
