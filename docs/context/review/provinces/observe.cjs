assert.equal(a.admission.version,'geography-admission-v2');
assert(hook.systems.worldgenAdmission.consistent(a.admission));
assert.equal(a.retryPolicy,'measured-suitability-v1');
const keys=require('../provinces/keys.json')[i];
const cfg=keys[version.includes('-causal-')?'causal':'historical'];
assert.equal(a.streamVersion,cfg.streams??undefined);
assert.equal(p.macroSeed,cfg.macroSeed);
let replayHash=null;
if(strict){
    assert.equal(hash(strict.phase0.outputs.phase0Bundle),cfg.profile);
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
