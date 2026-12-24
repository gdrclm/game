'use strict';
const fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict');
const {hash,load}=require('../atlas4/core.cjs');
const {fromVerified,fieldIndex,checkView,VERSION,MAPPING}=require('./projection.cjs');
const {worldgenPhase2:p}=load();
const [dir,out]=process.argv.slice(2);
const md=fs.readFileSync(path.resolve(__dirname,'../../../../tasks/worldgen_docs_phase2/docs/Phase_2_Gameplay_Projection_Contract_updated.md'),'utf8');
const axes=md.split('# 6. Required gameplay-facing axes')[1].split('# 7.')[0].split('\n')
    .filter(x=>x.startsWith('- ')).map(x=>x.split(String.fromCharCode(96))[1]);
assert.equal(axes.length,24);
assert.deepEqual(Object.values(MAPPING).flatMap(v=>Object.keys(v)),axes);
function profile(pairs){
    const values=pairs.map(v=>v[1]);
    const n=values.length;
    return Number.isFinite(values[0])?{n,low:Math.min(...values),high:Math.max(...values),distinct:new Set(values).size}:{n};
}
const numeric=channels=>Object.fromEntries(Object.entries(channels).map(([k,v])=>[k,profile(v.values)]));
function law(w,trial){
    const {pressureSeed,rhythmSeed}=w.phase0.outputs.phase0Bundle.worldSubSeedMap;
    const input=structuredClone(p.createPhase2InputBundle(w.phase1));
    if(trial)trial(input);
    p.assertPhase2InputBundle(input);
    const layer=p.createPhase2RecordBindingLayer(input);
    const state={phase2InputBundle:input,inputBundle:input,recordBinding:layer,phase2RecordBindingLayer:layer,
        pressureSeed,rhythmSeed};
    state.pressureSynthesisOutput=p.createPressureSynthesis({deterministicSeed:pressureSeed}).run(state);
    state.recoveryReliefOutput=p.createRecoveryReliefSynthesis({deterministicSeed:rhythmSeed}).run(state);
    const rhythm=p.createEnvironmentalRhythmSynthesis({deterministicSeed:rhythmSeed}).run(state);
    return {pressure:hash(state.pressureSynthesisOutput.domainLayers),recovery:hash(state.recoveryReliefOutput.domain),
        rhythm:hash(rhythm.domainLayers),navigation:rhythm.domainLayers.navigation};
}
function reversible(w){
    // Isolate only the path anomaly in an instrumented in-memory input. No intervention is exported.
    const input=p.createPhase2InputBundle(w.phase1);
    const source=input.rootSupport.marinePathWeather.find(t=>t.stormMean!==t.referenceStormMean&&t.referenceStormMean>0);
    if(!source)return {absent:true};
    const baseline=law(w),measure=w.phase2.environmentalRhythmPackage;
    assert.equal(baseline.pressure,hash(w.phase2.pressureFieldPackage.domains));
    assert.equal(baseline.rhythm,hash(measure.domains));
    const neutral=x=>{
        const row=x.rootSupport.marinePathWeather.find(k=>k.routeId===source.routeId);
        row.stormMean=row.referenceStormMean;
    };
    const muted=law(w,neutral);
    assert.equal(baseline.pressure,muted.pressure);
    assert.equal(baseline.recovery,muted.recovery);
    const differences={};
    for(const [key,f] of Object.entries(baseline.navigation)){
        const peer=muted.navigation[key];
        const control=peer.perRouteScores.find(v=>v.recordId===source.routeId);
        for(const [j,row] of f.perRouteScores.entries()){
            const other=peer.perRouteScores[j];
            if(row.recordId!==source.routeId)assert.deepEqual(row,other);
            else{
                assert.equal(control.value,row.value);
                assert.equal(control.pathTiming.value,row.value);
                differences[key]={reference:row.value,measured:row.pathTiming.value,neutral:control.pathTiming.value};
            }
        }
    }
    assert(Object.values(differences).some(v=>v.reference!==v.measured));
    const restored=law(w,x=>{
        neutral(x);
        x.rootSupport.marinePathWeather.find(k=>k.routeId===source.routeId).stormMean=source.stormMean;
    });
    assert.equal(hash(baseline),hash(restored));
    return {source,differences,unchangedPressure:baseline.pressure,unchangedRecovery:baseline.recovery,
            original:baseline.rhythm,neutral:muted.rhythm,restored:restored.rhythm};
}

function projectTest(verified){
    const {hash:ref,seed,generationVersion:g}=verified;
    const name=g==='worldgen-v1-causal-streams'?'causal':'legacy';
    const w=JSON.parse(fs.readFileSync(path.join(dir,name+'-'+seed+'.wire')));
    const view=fromVerified(w,ref);
    assert(checkView(JSON.parse(JSON.stringify(view)),w,ref));
    const a=w.phase1.macroGeographyPackage,b=w.phase2;
    const controls={
        falseGap:v=>{v.relief.safeWindowFrequency={probability:1};},
        pressureAsTiming:v=>{v.traversal.routeWindowReliability.sources=v.traversal.traversalPressure.sources;},
        silentLoss:v=>{delete v.channels.ruptureFrequency;},
        unlinked:v=>{v.recordBindingProfileIds.pop();},
        missingRecovery:v=>{delete v.relief;},
        routeCopy:v=>{v.channels.safeRouteIntervalStrength.pathTiming=[];},
        inventedSummary:v=>{v.summaries.gameplaySummary='uniform';}
    };
    for(const f of Object.values(controls)){
        const c=structuredClone(view);
        f(c);
        assert.throws(()=>checkView(c,w,ref),/projection deviates/);
    }
    const signals=b.pressureFieldPackage.domains.travel.travelExposure.perRouteScores;
    for(const [patch,re] of [
        [v=>v[0].recordId='no_such_route',/record binding/],
        [v=>v[0].sourceTruth.baseCost=2,/source truth/],
        [v=>v[0].value=NaN,/field range/],
        [v=>v[0].signalKey='blockedIntervalFrequency',/record binding/],
        [v=>v[1]=v[0],/record binding/]
    ]){
        const broken=structuredClone(b);
        patch(broken.pressureFieldPackage.domains.travel.travelExposure.perRouteScores);
        assert.throws(()=>fieldIndex(a,broken),re);
    }
    const corrupted=structuredClone(w);
    corrupted.phase2.pressureFieldPackage.domains.travel.travelExposure.perRouteScores[0].value=1-signals[0].value;
    assert.throws(()=>fromVerified(corrupted,ref),/unverified/);
    const season=Object.fromEntries(['navigationWindowReliability','blockedIntervalFrequency','safeRouteIntervalStrength'].map(key=>{
        const channel=view.channels[key],plain=new Map(channel.values),weather=channel.pathTiming;
        return [key,{paths:weather.length,different:weather.filter(([id,t])=>plain.get(id)!==t.value).length}];
    }));
    const pairs={};
    for(const [k,v] of Object.entries(view.channels)){
        if(typeof v.values[0][1]!=='number')continue;
        pairs[k]=v.values;
    }
    // A witness is a pair of existing addresses with opposite order on two independent axes.
    function witness(u,v){
        const x=pairs[u],y=new Map(pairs[v]);
        for(const [k,a] of x)for(const [l,c] of x){
            if(a>c&&y.get(k)<y.get(l))return [{id:k,[u]:a,[v]:y.get(k)},{id:l,[u]:c,[v]:y.get(l)}];
        }
        return null;
    }
    const contrasts={route:witness('travelExposure','blockedIntervalFrequency'),
        shelter:witness('windShelter','recoveryTempo'),climate:witness('heatPressure','stormCadence'),
        conservation:witness('foodStress','scarcityCadence'),relief:witness('reliefPersistence','recoveryTempo')};
    const trial=reversible(w);
    assert.equal(hash(w),ref);
    if(out)fs.writeFileSync(path.join(out,name+'-'+seed+'-projection.json'),JSON.stringify(view));
    return {seed,version:g,world:ref,report:hash(view),size:Buffer.byteLength(JSON.stringify(view)),
        addresses:view.recordBindingProfileIds.length,controls:Object.keys(controls),sourceControls:6,
        ranges:numeric(view.channels),season,contrasts,trial};
}
const results=require('./evidence/strict-replay.json').map(projectTest);
console.log(JSON.stringify({version:VERSION,axes,mapping:MAPPING,results},null,1));
