assert.equal(a.admission.version,'geography-admission-v2');
assert(hook.systems.worldgenAdmission.consistent(a.admission));
assert.equal(a.retryPolicy,'measured-suitability-v1');
const keys=require('../provinces/keys.json')[i];
const cfg=keys[version.includes('-causal-')?'causal':'historical'];
assert.equal(a.streamVersion,cfg.streams??undefined);
assert.equal(p.macroSeed,cfg.macroSeed);
let replayHash=null;
if(strict){
    assert.equal(hash(strict.phase0.outputs.phase0Bundle),hash(hook.trial));
    const json=JSON.stringify(strict);
    const replay=foundation.importWorldGenFoundation(json,{generationVersion:version,admissionVersion:'geography-admission-v2'});
    replayHash=hash(replay);
    assert.equal(replayHash,hash(strict));
    assert.throws(()=>foundation.importWorldGenFoundation(json,{generationVersion:foundation.defaultGenerationVersion}), /incompatible generation/);
}
write('-evidence.json',{version,replayHash,streamVersion:a.streamVersion,
    climate:hash(context.climateEnvelope.outputs),water:hash(context.localWater),
    drainage:hash(context.finalDrainage),regional:hash(g.regionalArchipelago),
    weather:hash(g.marineRouteSurvey.weatherByRoute),error:a.message,phase:a.phase});
const fields = context.climateEnvelope.outputs.fields;
const zones = context.climateEnvelope.outputs.intermediateOutputs.climateZoneClassification;
const flat = obj => Object.fromEntries(Object.entries(obj).filter(([k,v])=>v?.length===count));
write('-natural.json',{
    axes:hook.trial.worldSeedProfile,streams:hook.trial.worldSubSeedMap,
    fields:Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,flat(v)])),
    zones:flat(zones),zoneKeys:Object.keys(zones),
    drainage:flat(context.finalDrainage),runoff:context.finalDrainage.summary,
    marine:g.marineRouteSurvey.weatherByRoute.length,
    hashWeather:hash(g.marineRouteSurvey.weatherByRoute),
    environment:hash(g.environmentalCoverage),
    islands:hash(g.regionalArchipelago.islandEnvironment)
});
if(strict) write('-phase.json',strict.phase2);
write('-diagnostics.json',{violations:a.violations,keys:Object.keys(a),details:a.details,causes:a.causes,errors:a.errors});
