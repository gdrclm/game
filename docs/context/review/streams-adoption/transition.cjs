'use strict';
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const read = name => require('node:fs').readFileSync(__dirname+'/../causal-streams/'+name+'.jsonl','utf8')
    .trim().split('\n').map(l=>JSON.parse(l));
const base = read('baseline'), probes = read('interventions'), old = read('history');
const {worldgenFoundation:f,worldgenPhase0:p,worldgenMacro:m,worldgenPhase2:t} =
    require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const v = f.generationVersions;
let trace, map;
const build = m.generateMacroGeographyEndToEnd;
m.generateMacroGeographyEndToEnd = options => {
    assert.equal(options.macroSeed,map.macroGeographySeed);
    const out = build(options);
    const g = out.macroGeographyPackage;
    trace.geography = hash(g);
    trace.handoff = hash(out.macroGeographyHandoffPackage);
    trace.regional = g.regionalArchipelago ? hash(g.regionalArchipelago.elevationRaster) : null;
    return out;
};
const intake = t.createPhase2InputBundle;
t.createPhase2InputBundle = input => {
    assert.equal(hash(input.macroGeographyPackage),trace.geography);
    assert.equal(hash(input.macroGeographyHandoffPackage),trace.handoff);
    for(const k of ['pressureSeed','rhythmSeed']) assert.equal(input[k],map[k]);
    const b = intake(input);
    trace.intake = hash(b);
    return b;
};
function run(seed,generationVersion,saved) {
    const causal = generationVersion===v.causal;
    const frozen = p.createPhase0OrchestrationAdapter(causal?p.causalStreams.version:undefined).run(seed);
    map = frozen.outputs.phase0Bundle.worldSubSeedMap;
    if (causal) assert.deepEqual(map,p.causalStreams.derive(seed));
    trace = {seed,generationVersion,phase0:hash(frozen),streams:hash(map),macroSeed:map.macroGeographySeed};
    const options = {generationVersion,includeAdmission:true};
    let world,measure;
    try {
        world = saved ? f.importWorldGenFoundation(saved,options) : f.runWorldGenFoundation(seed,options);
        const {admission,...strict} = world;
        measure = admission;
        assert.equal(hash(world.phase0),trace.phase0);
        assert(trace.intake);
        Object.assign(trace,{strict:hash(strict),phase1:hash(world.phase1),phase2:hash(world.phase2),wire:hash(world)});
    } catch (e) {
        if (saved || !['geographic','retryable_gameplay'].includes(e.kind)) throw e;
        measure = e.evidence.admission;
        assert.equal(e.evidence.decision.verified,true);
        Object.assign(trace,{strict:false,kind:e.kind,phase:e.phase,evidence:hash(e.evidence),
            predicates:e.evidence.decision.predicates});
    }
    assert.equal(measure.version,'geography-admission-v2');
    Object.assign(trace,{admission:hash(measure),eligible:measure.eligible,connected:measure.connected,
        reasons:measure.reasons.map(r=>r.code)});
    const reference = base.find(r=>r.seed===seed && r.generationVersion===generationVersion);
    if(reference) for(const key of ['phase0','strict','phase1','phase2','evidence','eligible','admission']) {
        if(key in reference) assert.equal(trace[key],reference[key],key);
    }
    const hist = old.find(r=>r.seed===seed);
    if (hist && generationVersion===v.independent) assert.equal(trace.geography,hist.geography);
    if (hist && causal) {
        const a = probes.find(r=>r.seed===seed);
        assert.equal(trace.geography,a.package);
        assert.equal(trace.intake,a.intake?.all);
        for (const key of ['strict','regional','handoff','admission','phase2']) assert.equal(trace[key],a[key],key);
    }
    return {trace,saved:world && JSON.stringify(world)};
}
for (const seed of [2027808484,1168653571,42,3224355349,302201402,1888564794]) {
    const versions = [v.legacy,v.independent,v.causal];
    if(seed===2027808484) versions.push(v.mainlandExperiment,v.transmissionExperiment);
    for(const version of versions) {
        const a = run(seed,version);
        const b = run(seed,version,a.saved);
        assert.deepEqual(b.trace,a.trace);
        assert.equal(b.saved,a.saved);
        console.log(JSON.stringify(a.trace));
        console.error(seed,version,a.trace.kind||'export',a.trace.reasons);
    }
}
