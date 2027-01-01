'use strict';
// Reopen sealed assets on their own atmospheric and material history.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const A=require('./weather_records.cjs');
const W=require('./weather_owner.cjs');
const F=require('./water_chain.cjs');
let old;
function archive(){
    if(!old){
        const archived=require('./evidence/weather-checks.json');
        const other=require('./evidence/extended-records.json');
        const receipt=[...archived,...other.map(q=>q.result)];
        const seals=[...require('./evidence/weather-source.json'),...require('./evidence/extended-weather.json')];
        old={receipt,seals,extended:require('./evidence/extended-chain.json')};
    }
    return old;
}
const trials=[5,6,10,11];

function source(out,i){
    const {seals,receipt,extended}=archive();
    const q=seals.find(x=>x.i===i),e=receipt.find(x=>x.i===i);
    const chain=extended.find(x=>x.trial===i);
    return readSource(out,q,e,chain);
}
function readSource(out,q,e,chain,groundProof){
    const v=A.supply(out,q,chain,groundProof);
    const raw=v.w.blob('weather-records');
    assert.equal(C.rawHash(raw),e.proof.sha);
    const data=JSON.parse(raw);
    assert.deepEqual(A.input(data),A.input(q));
    assert.equal(data.operator,C.hash(W.digest));
    assert.equal(data.source,q.sha);
    assert.equal(C.hash(data.coast),e.proof.coast);
    assert.equal(C.hash(data.water),e.proof.water);
    const g={...v.w.groups,seaRegions:data.seaRegions,coastalOpportunityMap:data.coastalOpportunityMap};
    assert.equal(C.hash(g),e.proof.records);
    assert.deepEqual(C.m.validateMacroRecordCollections(g),[]);
    return {v,g,e,q,chain,data};
}

function probes(out,i){
    const {v,g,e,q,data}=source(out,i);
    const {coverage,streams}=v.w;
    const ids=C.index(g.seaRegions,'seaRegionId');
    const risk=C.p.createCatastropheSusceptibilityGenerator({deterministicSeed:streams.pressureSeed});
    const cadence=C.p.createStormCadenceInterpreter({deterministicSeed:streams.rhythmSeed});
    const linked=[new Set(),new Set()];
    for(const [j,rows,key,id] of [[0,g.reliefRegions,'adjacentSeaRegionIds','reliefRegionId'],
                                  [1,g.climateBands,'seaRegionIds','climateBandId']]){
        for(const row of rows){
            assert(row[key].every(k=>ids.has(k)));
            if(row[key].includes(e.sea.id))linked[j].add(row[id]);
        }
    }
    function run(physical){
        const args={inputBundle:{rootSupport:{environmentalCoverage:coverage},recordCollections:{physical}}};
        return {pressure:risk.run(args).domain,rhythm:cadence.run(args).domain};
    }
    const before=run(g);
    function compare(change,local){
        const after=run({...g,...change});
        const resp={};
        for(const [j,k,field] of [[0,'pressure','perReliefScores'],[1,'rhythm','perBandScores']]){
            const a=before[k],b=after[k];
            const delta=F.pairs(a,b,field);
            if(local){
                const other=F.pairs(a,b,field,x=>!linked[j].has(x));
                for(const value of Object.values(other))assert.equal(value.changed,0);
            }
            resp[k]=Object.fromEntries(Object.entries(delta).filter(([,v])=>v.changed>0));
        }
        return resp;
    }
    const test=patch=>compare({seaRegions:g.seaRegions.map(s=>s.seaRegionId===e.sea.id?{...s,...patch}:s)},true);
    const fixedHazard=.3*e.sea.hazard;
    const calm=test({stormPressure:fixedHazard});
    const mean=test({stormPressure:.7*e.sea.mean});
    const shut=test({navigability:0});
    assert(calm.pressure.stormBreakRisk?.changed>0&&calm.rhythm.stormCadence?.changed>0);
    assert(mean.pressure.stormBreakRisk?.changed>0&&mean.rhythm.stormCadence?.changed>0);
    assert.deepEqual(shut.pressure,{});
    assert(shut.rhythm.stormCadence.changed>0);
    const names=test({basinType:'connected_component'});
    const labels=compare({climateBands:g.climateBands.map(t=>({...t,bandType:'measured_band'}))},false);
    const same=compare({coastalOpportunityMap:[]},false);
    assert.deepEqual(same,{pressure:{},rhythm:{}});
    assert.deepEqual(before,run(g));
    assert.equal(C.hash(g),e.proof.records);
    const products={pressure:C.hash(before.pressure),rhythm:C.hash(before.rhythm)};
    console.error(i,q.seed,linked.map(s=>s.size),calm.pressure.stormBreakRisk.changed,calm.rhythm.stormCadence.changed,
        names.rhythm.stormCadence?.changed,labels.rhythm.stormCadence?.changed);
    return {i,seed:q.seed,input:e.proof.records,products,selected:e.sea.id,linked:linked.map(s=>s.size),
            calm,mean,shut,names,labels,same};
}
if(require.main===module){
    const [out,...ids]=process.argv.slice(2);
    console.log(JSON.stringify((ids.length?ids.map(Number):trials).map(i=>probes(out,i)),null,1));
}
module.exports={source,readSource,probes,trials,get seals(){return archive().seals;},get receipt(){return archive().receipt;}};
