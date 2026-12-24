'use strict';
// Deliberate interventions at the interpreter boundary, never presented as simulated worlds.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {owner}=require('../atlas4/private-owner.cjs').session();
const {createMeasuredOwner,names}=require('./water5.cjs');
const {references,index,check}=require('./strict5.cjs');
const P=owner('phase2/pressure/index.js','HYDROLOGY_BURDEN_CONTRAST_POLICY,applyThresholdContrast,roundValue');
const m=createMeasuredOwner(P);
const year=360*86400;
const row={riverBasinId:'drain_0',terminalSeaRegionIds:['sea_8'],basinType:'exorheic',basinContinuity:.7};
const base={id:'drain_0',outlet:8,cells:4,areaM2:4,stepSeconds:year/4,steps:4,
    dryCellSeconds:3*year,localSeconds:year,reachableSeconds:3*year,meanReachKm:10,flowSeconds:year,
    bankSeconds:0,footprintM2S:3*year,permanentLand:3,wetMean:.25,varyingLakeCells:0,lakeVariation:0,
    opportunityKg:10,exchangedKg:5,exposedOpportunityKg:8,shortfallKg:5,exposedRainKg:3,
    exposedThawKg:0,coldEndKg:5,outletKg:4,outletWarmKg:3,renewalWarmKg:1};

function controls(){
    const a=m(base,row);
    const changes=[
        {localSeconds:2*year,flowSeconds:2*year},
        {exchangedKg:8},
        {shortfallKg:2,exposedThawKg:3,coldEndKg:2},
        // Same 4 wet cell-steps. Replace a permanent pool by two half-period pools.
        {permanentLand:2,varyingLakeCells:2,lakeVariation:.5}];
    const moved=[];
    for(const [i,diff] of changes.entries()){
        const b=m({...base,...diff},row);
        for(const field of ['raw','observed']){
            assert.deepEqual(names.filter(k=>a[field][k]!==b[field][k]),[names[i]]);
            const delta=b[field][names[i]]-a[field][names[i]];
            assert(i===3?delta>0:delta<0);
        }
        moved.push([names[i],a.observed[names[i]],b.observed[names[i]]]);
        assert.deepEqual(m(base,row),a);
    }
    const separable=[{coldEndKg:500},{meanReachKm:250},{reachableSeconds:2*year},
        {renewalWarmKg:0},{outletKg:8},{bankSeconds:year/2}];
    for(const d of separable)assert.deepEqual(m({...base,...d},row),a);
    const absent=m({...base,wetMean:1,permanentLand:0,dryCellSeconds:0,
        localSeconds:0,reachableSeconds:0,meanReachKm:null,flowSeconds:0,
        footprintM2S:0,opportunityKg:0,exchangedKg:0,exposedOpportunityKg:0,
        exposedRainKg:0,shortfallKg:0,outletKg:0,outletWarmKg:0,renewalWarmKg:0},row);
    assert.deepEqual(Object.values(absent.observed),[null,null,null,0]);
    const bad=[{exchangedKg:NaN},{exchangedKg:11},{shortfallKg:4},{lakeVariation:1},{outlet:-1},
        {flowSeconds:2*year},{bankSeconds:-1},{meanReachKm:null},{stepSeconds:1},{outletKg:0},
        {renewalWarmKg:4},{footprintM2S:2*year},{permanentLand:4},{localSeconds:0},
        {exposedOpportunityKg:null},{coldEndKg:Infinity},{steps:3},{id:'drain_17'}];
    for(const change of bad)assert.throws(()=>m({...base,...change},row),/Invalid water source/);
    for(const key of Object.keys(base)){
        const v={...base};
        delete v[key];
        assert.throws(()=>m(v,row),/Invalid water source/);
    }
    const policy=P.HYDROLOGY_BURDEN_CONTRAST_POLICY;
    let edges=0;
    for(const [i,[threshold,fn]] of [
        [policy.reliabilityThreshold,x=>({cells:1,areaM2:1,wetMean:0,permanentLand:1,
            stepSeconds:year/100000,steps:100000,dryCellSeconds:year,footprintM2S:year,
            localSeconds:year*(1-x),flowSeconds:year*(1-x),reachableSeconds:year})],
        [policy.stressThreshold,x=>({exchangedKg:10*(1-x)})],
        [policy.droughtThreshold,x=>({exposedRainKg:8,shortfallKg:8*x})],
        [policy.floodThreshold,x=>({varyingLakeCells:3,permanentLand:1,lakeVariation:x})]
    ].entries()){
        const q=[threshold-1e-5,threshold,threshold+1e-5].map(x=>m({...base,...fn(x)},row).observed[names[i]]);
        assert(q[0]===0&&q[1]===0&&q[2]>0,JSON.stringify(q));
        edges++;
    }
    return {moved,restored:moved.length,independent:separable.length,corrupt:bad.length,
        missing:Object.keys(base).length,unsupported:3,thresholds:edges};
}
function verify(file){
    const raw=fs.readFileSync(file);
    const hash=createHash('sha256').update(raw).digest('hex');
    assert.throws(()=>check(raw,hash+'0'),/foreign/);
    const data=check(raw,hash);
    const g=data.groups;
    const refs=references(g);
    const r=g.riverBasins.find(x=>x.terminalSeaRegionIds.length>0);
    const wrong={...r,terminalSeaRegionIds:['sea_missing']};
    assert.throws(()=>references({...g,riverBasins:[wrong]}),/unknown terminalSeaRegionIds/);
    assert.throws(()=>references({...g,riverBasins:[r,r]}),/duplicate/);
    assert.throws(()=>references({...g,riverBasins:[{...r,primaryReliefRegionId:'missing'}]}),/detached/);
    assert.throws(()=>index([...data.water,data.water[0]],'id'),/duplicate/);
    const readings=index(data.water,'id');
    const order=g.riverBasins.map(b=>m(readings.get(b.riverBasinId),b));
    const reverse=g.riverBasins.toReversed().map(b=>m(readings.get(b.riverBasinId),b)).reverse();
    assert.deepEqual(order,reverse);
    return {seed:data.seed,hash,refs,reversed:reverse.length,negative:5};
}
console.log(JSON.stringify({interventions:controls(),real:process.argv.slice(2).map(verify)},null,1));
