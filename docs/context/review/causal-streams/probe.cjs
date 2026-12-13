'use strict';
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { loadWorldGen } = require('../../../../js/worldgen/foundation/node.cjs');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const seed = Number(process.argv[2]);
assert([2027808484,1168653571,42,3224355349].includes(seed));
const {worldgenPhase0:p,worldgenMacro:m,worldgenPhase2:t,worldgenFoundation:f} = loadWorldGen();
const version = p.causalStreams.version;
const generationVersion = f.generationVersions.causal;
const {worldSeed,worldTone,...axes} = p.createPhase0World(seed).worldSeedProfile;
const original = p.createPhase0World;
let row, draws, expected;
function observe(owner,key,record) {
    const run = owner[key];
    owner[key] = (...args) => {
        const out = run(...args);
        record(out,...args);
        return out;
    };
}
// Record real calls in this private loader, without advancing an RNG for measurement.
const rng = m.createMacroRng;
m.createMacroRng = (...args) => {
    const r = rng(...args);
    return {...r, nextFloat() {
        const value = r.nextFloat();
        draws.push([r.scopeId,r.getSeed(),r.getDrawCount(),value]);
        return value;
    }};
};
observe(m,'referenceBasinWaterInventory',w=>row.water=w);
observe(m,'buildMacroGeographyPackage',(_,c)=>{
    const q = c.tectonicSkeleton.outputs;
    row.centres = hash(q.intermediateOutputs.plateSeedDistribution.plateSeeds.map(p=>p.seedPoint));
    row.fracture = hash(q.fields.fractureMaskField.values);
    row.signed = hash(c.marineCarving.outputs.fields.finalRelativeElevationField.values);
    row.storm = hash(c.climateEnvelope.outputs.fields.stormCorridorField.values);
});
observe(m,'generateArchipelagoSignificance',out=>{
    row.demand = out.outputs.intermediateOutputs.archipelagoMacroZones.macroZones.map(z=>
        [z.archipelagoId,z.connectiveValue,z.maritimeInfluence]);
});
observe(m,'generateMacroGeographyEndToEnd',out=>{
    const {macroGeographyPackage:g,macroGeographyHandoffPackage:h,admission:a} = out;
    assert.equal(g.macroSeed,expected.macroGeographySeed);
    row.package = hash(g);
    row.regional = g.regionalArchipelago ? hash(g.regionalArchipelago.elevationRaster) : null;
    row.weather = g.marineRouteSurvey ? hash(g.marineRouteSurvey.weatherByRoute) : null;
    row.handoff = hash(h);
    const profiles = h.collapsePressureSeeds?.routeCascadeProfiles;
    row.routes = profiles && { hash:hash(profiles),example:profiles.find(x=>x.physicalFragility*(1-x.redundancy)>0) };
    row.eligible = a.eligible;
    row.reasons = a.reasons.map(x=>x.code);
    row.admission = hash(a);
});
observe(t,'createPhase2InputBundle',(b,input)=>{
    const g = input.macroGeographyPackage, root = b.rootSupport;
    assert.equal(b.sourceMacroSeed,expected.macroGeographySeed);
    assert.equal(root.macroSeed,g.macroSeed);
    const {localWater,...coverage} = g.environmentalCoverage;
    for(const [key,val] of Object.entries({environmentalCoverage:coverage, reliefWaterAccess:localWater.reliefRegions,
        marinePathWeather:g.marineRouteSurvey.weatherByRoute,regionalIslandEnvironment:g.regionalArchipelago.islandEnvironment})){
        assert(val && Object.keys(val).length);
        assert.deepEqual(root[key],val);
        assert.notEqual(root[key],val);
    }
    assert(!('localWater' in root.environmentalCoverage));
    row.intake = {id:b.sourceMacroGeographyPackageId,water:hash(root.reliefWaterAccess),coverage:hash(coverage),
        weather:hash(root.marinePathWeather),records:hash(b.recordCollections),filtered:hash(b.filteredHandoff),all:hash(b)};
});
function run(axis,profile) {
    draws = [];
    row = {};
    const options = profile ? {hardConstraintsProfile:profile} : {};
    const bundle = original(seed,options,version);
    const actual = bundle.worldSeedProfile;
    assert.deepEqual(actual,{worldSeed,worldTone:actual.worldTone,...(profile||axes)});
    expected = bundle.worldSubSeedMap;
    assert.deepEqual(expected,p.causalStreams.derive(seed));
    // Inject only validated hard constraints into the private Phase 0 call.
    p.createPhase0World = (root,_,v)=>{
        assert.equal(root,seed);
        assert.equal(v,version);
        return original(root,options,v);
    };
    try {
        const {admission,...world} = f.runWorldGenFoundation(seed,{generationVersion,includeAdmission:true});
        assert.deepEqual(world.phase0.outputs.phase0Bundle,bundle);
        row.phase2 = hash(world.phase2);
        row.strict = hash(world);
    } catch(e) {
        if (!['retryable_gameplay','geographic'].includes(e.kind)) throw e;
        row.strict = false;
        row.refusal = {phase:e.phase,kind:e.kind,predicates:e.evidence.decision.predicates};
    }
    assert(draws.length && row.signed && row.water && row.package && row.admission);
    row.draws = {count:draws.length,first:draws[0],hash:hash(draws)};
    const historical = original(seed,options).worldSubSeedMap;
    const record = {seed,axis,value:axis in actual?actual[axis]:null,profile:hash(bundle),tone:actual.worldTone,
        tendencies:hash(bundle.derivedWorldTendencies), historical,streams:expected,...row};
    console.log(JSON.stringify(record));
    console.error(seed,axis,row.eligible,row.strict && row.strict.slice(0,8),row.routes?.example?.routeId,row.demand?.length);
    return record;
}
const base = run('base');
if ([2027808484,1168653571].includes(seed)){
    for (const [k,v] of Object.entries(axes)) {
        const trial = run(k,{...axes,[k]:v+(v>.9?-.1:.1)});
        for (const key of ['streams','draws','centres','fracture','signed','water']) assert.deepEqual(trial[key],base[key],key);
        for (const key of Object.keys(expected)) assert.notEqual(trial.historical[key],base.historical[key]);
        assert.deepEqual(original(seed,{hardConstraintsProfile:axes},version),original(seed,{},version));
    }
    assert.deepEqual(run('base',axes),base);
}
