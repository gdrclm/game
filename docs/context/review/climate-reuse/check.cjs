'use strict';
// Observe the actual foundation pipeline in a private loader. No lab world is saved.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {loadWorldGen} = require('../../../../js/worldgen/foundation/node.cjs');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const rows = require('node:fs').readFileSync(__dirname+'/../causal-streams/interventions.jsonl','utf8')
    .trim().split('\n').map(l=>JSON.parse(l));
const seed = Number(process.argv[2]);
assert([2027808484,1168653571].includes(seed));
const ref = axis => rows.find(r=>r.seed===seed && r.axis===axis);
const a = ref('base'), b = ref('environmentalVolatility');
const {worldgenPhase0:p,worldgenMacro:m,worldgenPhase2:t,worldgenFoundation:f} = loadWorldGen();
const {worldSeed,worldTone,...axes} = p.createPhase0World(seed,{},p.causalStreams.version).worldSeedProfile;
const create = p.createPhase0World, generate = m.generateMacroGeographyEndToEnd;
const climate = m.generateClimateEnvelope, intake = t.createPhase2InputBundle;
const stages = ['tectonicSkeleton','reliefElevation','hydrosphere','marineCarving','riverSystem'];
const prefixOf = input => Object.fromEntries(stages.map(k=>[k,input[k]]));
const hashes = prefix => Object.fromEntries(stages.map(k=>[k,hash(prefix[k].outputs)]));
const log = {seed,macroSeed:a.streams.macroGeographySeed,streams:hash(a.streams),cases:[]};
let prefix, saved, expectation, supplied, record;
p.createPhase0World = (root,options,version)=>{
    assert.equal(root,seed);
    assert.equal(version,p.causalStreams.version);
    const profile = {...axes,environmentalVolatility:expectation.value??axes.environmentalVolatility};
    const bundle = create(root,{hardConstraintsProfile:profile},version);
    assert.equal(hash(bundle),expectation.profile);
    assert.deepEqual(bundle.worldSubSeedMap,a.streams);
    return bundle;
};
for(const name of ['generateObservedContactTectonicSkeleton','generateReliefElevation','generateHydrosphere',
    'generateMarineCarving','generateRiverSystem','referenceBasinWaterInventory']) {
    const run = m[name];
    assert.equal(typeof run,'function');
    m[name] = (...args)=>{
        const result = run(...args);
        record.early.push(name);
        if(name==='referenceBasinWaterInventory') assert.deepEqual(result,a.water);
        return result;
    };
}
m.generateClimateEnvelope = input=>{
    if(!record.climateCalls++) {
        const current = prefixOf(input);
        if(!prefix) {
            prefix = current;
            log.prefix = hashes(current);
            log.water = a.water;
        }
        assert.deepEqual(hashes(current),log.prefix);
        if(supplied) for(const key of stages) assert.equal(current[key],prefix[key]);
        assert.equal(input.climateEnvelope,undefined);
    }
    const result = climate(input);
    if(!saved) saved = result;
    record.climate = hash(result);
    record.storm = hash(result.outputs.fields.stormCorridorField.values);
    return result;
};
m.generateMacroGeographyEndToEnd = options=>{
    const result = generate({...options,...(supplied && {...prefix,...supplied})});
    const {macroGeographyPackage:g,macroGeographyHandoffPackage:h,admission} = result;
    record.phase1 = hash(result);
    record.package = hash(g);
    record.handoff = hash(h);
    record.admission = hash(admission);
    record.weather = hash(g.marineRouteSurvey.weatherByRoute);
    record.regional = hash(g.regionalArchipelago.elevationRaster);
    for(const k of ['package','handoff','admission','regional','weather','storm'])
        assert.equal(record[k],expectation[k],k);
    return result;
};
t.createPhase2InputBundle = (input,options)=>{
    assert.equal(input.pressureSeed,a.streams.pressureSeed);
    assert.equal(input.rhythmSeed,a.streams.rhythmSeed);
    const result = intake(input,options);
    record.source = result.sourceMacroGeographyPackageId;
    record.intake = hash(result);
    assert.equal(record.intake,expectation.intake.all);
    assert.equal(hash(result.rootSupport.marinePathWeather),record.weather);
    return result;
};
function run(label,expected,extra,match) {
    saved = null;
    supplied = extra;
    expectation = expected;
    record = {early:[],climateCalls:0};
    try {
        const {admission,...world} = f.runWorldGenFoundation(seed,{includeAdmission:true});
        assert.equal(hash(world),expected.strict);
        assert.equal(hash(world.phase2),expected.phase2);
        record.strict = hash(world);
        record.phase2 = hash(world.phase2);
    } catch (e) {
        if(e.phase!=='phase2' || e.kind!=='retryable_gameplay' || expected.strict) throw (e.cause||e);
        assert(e.evidence.decision.verified);
        assert.deepEqual(e.evidence.decision.predicates,expected.refusal.predicates);
        record.strict = false;
        record.evidence = hash(e.evidence);
        record.failure = e.evidence.decision.predicates.map(p=>[p.id,p.tensionReliefDelta]);
    }
    assert(record.intake && record.climateCalls);
    const {early,...results} = record;
    if(extra) {
        // A topological projection may legitimately invoke riverSystem again.
        assert.deepEqual(early,Array(record.climateCalls-1).fill('generateRiverSystem'));
    } else assert(early.includes('referenceBasinWaterInventory'));
    if(match) assert.deepEqual(results,match);
    log.cases.push({label,early,climateCalls:record.climateCalls,result:hash(results)});
    console.error(seed,label,record.package.slice(0,12),record.strict?'export':'phase2 rejection');
    return {results,stage:saved};
}
const original = run('A',a);
const changed = run('B',b);
log.A = original.results;
log.B = changed.results;
assert.equal(log.A.source,log.B.source);
assert.notEqual(log.A.package,log.B.package);
assert.deepEqual(original.stage.seedHooks,changed.stage.seedHooks);
const {phaseVersion,macroSeed,worldBounds,seedHooks,outputs} = original.stage;
log.operator = {phaseVersion,macroSeed,worldBounds,seedHooks:seedHooks.stageNamespaces};
const fieldNames = Object.keys(outputs.fields);
log.changedFields = fieldNames.filter(key=>hash(outputs.fields[key])!==hash(changed.stage.outputs.fields[key]));
const storms = outputs.fields.stormCorridorField.values;
const target = changed.stage.outputs.fields.stormCorridorField.values;
const index = storms.findIndex((v,i)=>v!==target[i]);
assert(index>=0);
log.storm = {index,from:storms[index],to:target[index],changed:storms.filter((v,i)=>v!==target[i]).length};
run('prefix',b,{},log.B);
const trial = (label,climateEnvelope,other={})=>run(label,b,{climateEnvelope,...other},log.B);
trial('stale A',original.stage);
trial('current B',changed.stage);
const corrupt = structuredClone(changed.stage);
corrupt.outputs.fields.stormCorridorField.values[index] = 999;
corrupt.hash = hash(changed.stage);
trial('forged content and claimed digest',corrupt);
trial('wrong version',{...changed.stage,phaseVersion:'unknown'});
trial('missing provenance',{outputs:original.stage.outputs});
trial('stale suffix',original.stage,{continentalCohesion:{},coastalOpportunity:{},connectivityGraph:{},
    chokepoints:{},isolationPeriphery:{},archipelagoSignificance:{},strategicRegionSynthesizer:{},
    validationRebalance:{outputs:{intermediateOutputs:{validationReport:{isValid:false}}}}});
run('restore A with B climate',a,{climateEnvelope:changed.stage},log.A);
assert.deepEqual(hashes(prefix),log.prefix);
assert.equal(hash(original.stage.outputs.fields.stormCorridorField.values),a.storm);
console.log(JSON.stringify(log,null,2));
