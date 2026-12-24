'use strict';
// A direct domain-level call. No engine wrapper, generated validation or routed fallback.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const core=require('./carriers.cjs');
const {owner,p,index,hash}=core;
const water=require('./water_fields.cjs');
const P=owner('phase2/pressure/index.js','buildFoodPressureField,createScoreMap,inferFoodSignals,roundValue');
const R=owner('phase2/rhythm/index.js','buildScarcityCadenceRhythmField,buildRiverBasinIdsByReliefRegion,inferScarcityCadenceSignals,createScoreMap');
const timing=['scarcityCadence','deficitPersistence','shortageRecurrence'];
const food=['foodStress','foodReliabilityInverse','fertilitySupportInverse','scarcityBaseline'];

function sources(w,coverage) {
    const {groups:g,streams}=w;
    const input={inputBundle:{rootSupport:coverage?{environmentalCoverage:coverage}:{},
                              recordCollections:{physical:g}}};
    const pressure={deterministicSeed:streams.pressureSeed};
    const rhythm={deterministicSeed:streams.rhythmSeed};
    const run=o=>o.run(input).domain;
    const climate=run(p.createClimateBurdenInterpreter(pressure));
    const terrain=run(p.createTerrainHarshnessGenerator(pressure));
    const seasonal=run(p.createSeasonalityInterpreter(rhythm));
    const historical=run(p.createHydrologyStressGenerator(pressure));
    const direct=run(p.createFoodReliabilityGenerator(pressure));
    assert.deepEqual(Object.keys(direct),food);
    assert.deepEqual(Object.keys(historical),water.names);
    const byBand=new Map();
    for(const v of g.riverBasins)for(const id of v.climateBandIds){
        if(!byBand.has(id))byBand.set(id,[]);
        byBand.get(id).push(v.riverBasinId);
    }
    function map(o,kind,by=P){
        return Object.fromEntries(Object.entries(o).map(([k,v])=>[k,by.createScoreMap(v[kind])]));
    }
    const standing={coverage:p.getEnvironmentalCoverage(input),basinIdsByBand:byBand,
        riverBasinIdsByReliefRegion:R.buildRiverBasinIdsByReliefRegion(g.riverBasins),
        climateScores:map(climate,'perBandScores'),terrainScores:map(terrain,'perReliefScores'),
        seasonalityScores:map(seasonal,'perBandScores',R)};
    const apply=hydrology=>{
        const scores=map(hydrology,'perBasinScores');
        const context={...standing,hydrologyScores:scores};
        const make=(key,side)=>side==='food'?
            P.buildFoodPressureField(key,g.climateBands,context,key,direct[key].description,streams.pressureSeed):
            R.buildScarcityCadenceRhythmField(key,g.climateBands,context,key,
            'Scarcity cadence from explicit support only. Lab field.',streams.rhythmSeed);
        const load=Object.fromEntries(food.map(k=>[k,make(k,'food')]));
        const cadence=Object.fromEntries(timing.map(k=>[k,make(k,'cadence')]));
        return {load,cadence,context};
    };
    const previous=apply(historical);
    // Taking the closure as a separate domain owner must match the ordinary entry point.
    assert.deepEqual(previous.load,direct);
    return {standing,historical,previous,apply,seasonal,terrain,climate};
}

function pairs(a,b,key,include) {
    assert.deepEqual(Object.keys(a),Object.keys(b));
    const result={};
    for(const [k,v] of Object.entries(a)) {
        const lookup=index(b[k][key],'recordId');
        const differences=[];
        for(const row of v[key]) {
            const match=lookup.get(row.recordId);
            assert(match&&match.signalKey===k&&row.signalKey===k);
            if(!include||include(row.recordId))differences.push(Math.abs(row.value-match.value));
            lookup.delete(row.recordId);
        }
        assert(!lookup.size);
        result[k]={total:differences.length,changed:differences.filter(v=>v>0).length,
            mean:differences.length?water.total(differences)/differences.length:null,
            maximum:differences.length?Math.max(...differences):null};
    }
    return result;
}

function checkSpatial(g,w,coverage,out){
    const basins=index(w.decisions,'id');
    let exposed=0,marine=0,missing=0;
    for(const band of g.climateBands){
        const id=band.climateBandId;
        const row=coverage.climateBands[id];
        const intervals=Object.entries(row.riverBasinCells||{});
        const burden=P.inferFoodSignals(band,out.context);
        const timing=R.inferScarcityCadenceSignals(band,out.context);
        if(row.landCellCount===0){
            marine++;
            assert(!intervals.length);
            continue;
        }
        for(const [j,key] of water.names.entries()){
            const value=water.total(intervals.map(([k,n])=>n*basins.get(k).values[j]))/row.landCellCount;
            if(j<3)assert.equal(timing[key],P.roundValue(value),key);
            if(['waterStress','droughtPressure'].includes(key))assert.equal(burden[key],P.roundValue(value),key);
        }
        if(intervals.every(([k])=>basins.get(k).exposure[0]===0))missing++;
        exposed+=intervals.length;
    }
    return {exposed,marine,bandsWithoutDryApproach:missing};
}

function domains(a,b,select){
    return {...pairs(a.load,b.load,'perBandScores',select),...pairs(a.cadence,b.cadence,'perBandScores',select)};
}

function run(q,out,item) {
    const w=core.source(q,out,item);
    const g=w.groups;
    const coverage=core.ownership(g,w.support.mesh);
    const land=k=>coverage.climateBands[k].landCellCount>0;
    const without=sources(w,undefined);
    const actual=sources(w,coverage);
    assert.deepEqual(without.historical,actual.historical);
    const measured=water.interpret(w,coverage);
    const after=actual.apply(measured.domain);
    const scope=checkSpatial(g,measured,coverage,after);
    const changes=pairs(actual.historical,measured.domain,'perBasinScores');
    const exactArea=domains(without.previous,actual.previous,land);
    const sourceChange=domains(actual.previous,after,land);
    const ocean=domains(actual.previous,after,k=>!land(k));
    for(const k in ocean)assert.equal(ocean[k].changed,0);
    const emptyByField=Object.fromEntries(water.names.map((name,j)=>{
        const unresolved=measured.decisions.filter(a=>a.conditional[j]===null);
        assert(unresolved.every(v=>v.values[j]===0&&v.exposure[j]===0));
        return [name,unresolved.length];
    }));
    const script={seed:w.seed,origin:item.origin,version:water.VERSION,receipt:item.support,coverage,
        fields:measured.domain,raw:measured.decisions,food:after.load,scarcity:after.cadence};
    const proof=hash(script);
    const {gzipSync}=require('node:zlib');
    const encoded=gzipSync(JSON.stringify(script),{level:3});
    fs.writeFileSync(join(out,w.seed+'-chain.json.gz'),encoded);
    console.error(w.seed,scope.marine,sourceChange.scarcityCadence.changed,proof.slice(0,7));
    return {seed:w.seed,origin:item.origin,source:item.support,scope,coverage:hash(coverage),measured:measured.ledger,
        historical:hash(actual.historical),script:proof,emptyByField,
        landChanges:{exactArea,sourceChange},oceanChanges:ocean,changes,positive:Object.fromEntries(water.names.map(k=>
            [k,measured.domain[k].perBasinScores.filter(a=>a.value>0).length]))};
}

if(require.main===module) {
    const [q,out,...ids]=process.argv.slice(2);
    const cases=require('./evidence/water-physical.json');
    const chosen=ids.length?ids.map(id=>cases.find(t=>t.seed===+id)):cases;
    const results=chosen.map(row=>run(q,out,row));
    console.log(JSON.stringify(results,null,1));
}
module.exports={sources,domains,checkSpatial,run,pairs,food,timing};
