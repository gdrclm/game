'use strict';
// T1 only. Replay the exact stored binding and pressure, then one source at a time.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const S=require('./recovery_source.cjs');
const O=require('./recovery_owner.cjs');
const V=require('./profile_runs.cjs');
const B=require('./strategy_binding.cjs');
const {join}=require('node:path');
const val=C.owner('phase2/validation/index.js','measureReliefRelevance');
const stats=f=>f.perReliefScores.reduce((a,v)=>a+v.value*v.supportContextSnapshot.landCellCount,0)/f.summary.landCellCount;
function compare(domain){
    const row=domain.recoveryTempo;
    const land=row.summary.landCellCount;
    const scores=row.perReliefScores.map(q=>q.supportContextSnapshot);
    const weighted=f=>scores.reduce((a,v)=>a+v.landCellCount*f(v),0)/land;
    for(const entry of Object.values(domain))assert(Math.abs(stats(entry)-entry.summary.mean)<5.01e-7);
    function summary(map){
        return Object.fromEntries(map.map(k=>[k,weighted(v=>v[k])]));
    }
    const water=scores.filter(q=>q.localWater);
    const refuge=domain.reliefPersistence.perReliefScores.filter(q=>q.supportContextSnapshot.refuge);
    return {land,records:scores.length,terrestrial:scores.filter(q=>q.landCellCount>0).length,
        access:water.length,refuge:refuge.length,...summary(['supportWindow','accessibleTerrain','mobilityReentrySupport',
            'runoffSupport','reliableRunoffSupport','recoveryCapacity','stabilizationDrag','scarcityDrag']),
        ...(water.length&&{ordinary:weighted(v=>v.localWater?.replenishment.ordinarySupport??0),
            seasonal:weighted(v=>v.localWater?.replenishment.lowSeasonSupport??0),
            repeated:weighted(v=>v.localWater?.repeatedRunoffSupport??0),
            reentry:weighted(v=>v.tempoReentryContribution??0)}),
        ...(refuge.length&&{persistence:refuge.reduce((a,q)=>a+q.supportContextSnapshot.landCellCount*
            q.supportContextSnapshot.refuge.replenishedShelterSupport,0)/land})};
}
function control(out,i){
    const bound=B.load(out,i),{g,x}=bound;
    const seal=require('./evidence/recovery-surface.json').worlds.find(v=>v.i===i);
    const project=S.build(bound,seal);
    const receipt=require(join(out,'profile-indexed-'+i+'.json'));
    assert.equal(receipt.packet,project.proof.geometry);
    const read=k=>V.read(out,receipt,k);
    const u=read('phase2InputBundle'),b=read('phase2RecordBindingLayer'),r=read('environmentalRhythmPackage'),
        p=read('pressureFieldPackage');
    const input={inputBundle:u,phase2InputBundle:u,phase2RecordBindingLayer:b};
    const sources={domainLayers:p.domains,synthesized:p.synthesized};
    const {rhythmSeed,pressureSeed}=x.c.v.w.streams;
    const run=(api,pressure=sources)=>api.createRecoveryReliefSynthesis({deterministicSeed:rhythmSeed})
        .run({...input,pressureSynthesisOutput:pressure}).domain;
    const current=run(x.p);
    assert.deepEqual(current,r.domains.recovery);
    const observe=(side,api,y,pressure=sources)=>{
        const local=api.createEnvironmentalRhythmSynthesis({deterministicSeed:rhythmSeed})
            .run({...input,pressureSynthesisOutput:pressure,rhythmDomainLayers:{...r.domains,recovery:y}});
        const state={...r,domains:local.domainLayers,synthesized:local.synthesized};
        const relevance=val.measureReliefRelevance(state);
        if(side==='control')assert.deepEqual(relevance,receipt.relevance);
        return {side,statistics:compare(y),pressure:C.hash(pressure.domainLayers),recovery:C.hash(y),
            frozenOtherRhythms:true,signals:relevance.reliefSignals};
    };
    const probes=[observe('control',x.p,current)];
    for(const [name,opts] of [['input',{rain:true}],['shelter',{refuge:true}],
        ['both',{rain:true,refuge:true}],['replay',{}]]){
        const lab=O.install(bound,project,opts);
        const domain=run(lab.x.p);
        if(name==='replay')assert.deepEqual(domain,current);
        for(const key of ['stabilizationInterval',...(!opts.rain?['recoveryTempo','environmentalForgiveness']:[]),
            ...(!opts.refuge?['reliefPersistence']:[])]){
            // Presence of additional observations can change diagnostics but cannot move unrelated signals.
            const values=a=>a[key].perReliefScores.map(q=>q.value);
            assert.deepEqual(values(domain),values(current),key);
        }
        probes.push(observe(name,lab.x.p,domain));
    }
    const lab=O.install(bound,project);
    const pressure=lab.x.p.createPressureSynthesis({deterministicSeed:pressureSeed}).run(input);
    assert.deepEqual(pressure.domainLayers.hydrology,project.hydrology);
    assert(lab.owner.used.hydrology>0);
    const final=run(lab.x.p,pressure);
    assert.deepEqual(run(lab.x.p,pressure),final);
    probes.push(observe('measured basins and recovery',lab.x.p,final,pressure));
    assert.equal(C.hash(g),receipt.packet);
    assert.equal(C.hash(u),lab.owner.signature);
    return {proof:project.proof,packets:receipt.hashes,probes};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(control(out,+i),null,1));
}
module.exports={compare,control};
