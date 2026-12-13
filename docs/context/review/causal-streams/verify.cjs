'use strict';
// Semantic assertions in addition to the complete byte-for-byte replay.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const load=name=>fs.readFileSync(__dirname+'/'+name+'.jsonl','utf8').trim().split('\n').map(l=>JSON.parse(l));
const probes=load('interventions'), old=load('history'), baseline=load('baseline');
const {historical}=require('../tone-isolation/derivation.cjs');
const p=historical.worldgenPhase0;
const keys=p.getWorldSeedProfileAxisFieldIds();
assert.equal(probes.length,32);
assert.equal(baseline.length,8);
assert.equal(old.length,4);
for(const seed of [2027808484,1168653571,42,3224355349]){
    const [base,...other]=probes.filter(x=>x.seed===seed);
    const previous=old.find(x=>x.seed===seed);
    const [c3,legacy]=baseline.filter(x=>x.seed===seed);
    assert.equal(c3.generationVersion,'worldgen-v1-c3');
    assert.equal(legacy.generationVersion,'worldgen-v1-legacy');
    assert.deepEqual(base.historical,c3.worldSubSeedMap);
    assert.deepEqual(base.historical,legacy.worldSubSeedMap);
    assert.equal(previous.macroSeed,base.historical.macroGeographySeed);
    assert.notEqual(previous.signed,base.signed);
    assert.notEqual(previous.fracture,base.fracture);
    assert.equal(base.eligible,[2027808484,3224355349].includes(seed));
    assert.equal(!!base.strict,base.eligible);
    if (!base.strict) assert.equal(base.refusal.kind,'retryable_gameplay');
    if([42,3224355349].includes(seed)) {
        assert.equal(other.length,0);
        continue;
    }
    assert.deepEqual(other.pop(),base);
    assert.deepEqual(other.map(x=>x.axis),keys);
    for(const trial of other){
        const same=(...fields)=>fields.forEach(k=>assert.deepEqual(trial[k],base[k],trial.axis+' / '+k));
        const differs=(...fields)=>fields.forEach(k=>assert.notDeepEqual(trial[k],base[k],trial.axis+' / '+k));
        same('streams','draws','water','centres','fracture','signed');
        differs('profile','historical');
        if(trial.axis==='environmentalVolatility'){
            differs('storm','regional','weather','package','intake',base.strict?'phase2':'refusal');
            assert.equal(trial.intake.weather,trial.weather);
            assert.equal(trial.intake.water,base.intake.water);
        } else {
            same('storm','regional','weather','admission','phase2','refusal');
            if(trial.axis==='maritimeDependence'){
                differs('package','handoff','demand');
                assert.notEqual(trial.demand[0][1],base.demand[0][1]);
                assert.notEqual(trial.intake.records,base.intake.records);
                same('routes');
            }else if(trial.axis==='routeFragilityBias'){
                same('package','intake','demand');
                differs('handoff','routes');
                const {physicalFragility:fragility,redundancy,susceptibility}=trial.routes.example;
                assert.equal(susceptibility,fragility+(2*trial.value-1)*0.15*(fragility*(1-redundancy)));
            }else same('package','handoff','intake','routes','demand');
        }
    }
}
console.log('Verified four roots, 26 isolated changes and two full restorations.');
const stream=p.causalStreams.version;
const historicalDebug=[];
for(const seed of [2027808484,1168653571,42,3224355349]){
    for (const version of [undefined,stream]){
        const frozen=p.createPhase0OrchestrationAdapter(version).run(seed);
        const {phase0Bundle:b,phase1SafeSummaryBundle:s}=frozen.outputs;
        for (const [obj,contract] of [[b,p.getPhase0BundleContract(version)],
            [s,p.getPhase1SafeSummaryBundleContract(version)],[frozen,p.getFrozenPhase0OutputWrappersContract(version)]]){
            assert.equal(obj.streamVersion,version);
            assert(Object.isFrozen(obj));
            assert.deepEqual(Object.keys(obj).sort(),[...contract.requiredKeys].sort());
        }
        assert.equal(s.phase1Input.macroGeographySeed,b.worldSubSeedMap.macroGeographySeed);
        if (version) assert.equal(hashOf(b),probes.find(x=>x.seed===seed).profile);
        else assert.equal(hashOf(frozen),baseline.find(x=>x.seed===seed).phase0);
        const snapshot=p.buildPhase0DebugArtifactBundle(b);
        assert.equal(snapshot.streamVersion,version);
        assert.deepEqual(p.buildPhase0JsonSnapshotExport(b).bundle,b);
        if (version) {
            assert.deepEqual(snapshot.jsonSnapshot.bundle,b);
            assert.deepEqual(snapshot.jsonSummary.diagnostics.warnings,b.validationReport.warnings);
            assert.deepEqual(snapshot.jsonSummary.diagnostics.blockedDownstreamPhases,b.validationReport.blockedDownstreamPhases);
        } else historicalDebug.push(snapshot);
        assert.equal(snapshot.jsonSummary.streamVersion,version);
    }
}
// Untagged aggregate debug exports, computed independently from the b4dcda4 archive.
assert.equal(hashOf(historicalDebug),'aff203dcc034340deb7510f2fa33e381c3d91ea2493959eeb29a76bbd22ae439');
function hashOf(obj) { return require('node:crypto').createHash('sha256').update(JSON.stringify(obj)).digest('hex'); }
for(const {rows} of require('./consumption.json')){
    for(const key of ['pressureSeed','rhythmSeed']){
        const fields=Object.keys(rows[key].classes);
        assert(fields.includes('deterministicSeedUsed'));
        assert(fields.every(k=>['deterministicSeedUsed','validationId','exportBundleId'].includes(k)));
    }
}
console.log('Verified both freeze contracts, debug exports and Phase 2 provenance-only deltas.');
