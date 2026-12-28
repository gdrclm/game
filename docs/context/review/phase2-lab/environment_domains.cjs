'use strict';
// Preserve all comparisons at actual addresses. A domain call does not constitute a Phase 2 export.
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const W=require('./water_fields.cjs');
const A=require('./cadence.cjs');
const D=require('./dry.cjs');
const H=require('./water_chain.cjs');
const {recordSource,supportAt,checkGate,items,scopes}=require('./environment_records.cjs');

const domains={climate:['climate','perBandScores'],season:['climate','perBandScores'],
    terrain:['rock','perReliefScores'],historical:['drainage','perBasinScores'],
    measured:['drainage','perBasinScores'],food:['climate','perBandScores'],
    scarcity:['climate','perBandScores']};

const climateSignals={
    coldPressure:'coldSignal',heatPressure:'heatSignal',humidityPressure:'humiditySignal',
    climateExposurePressure:'climateExposureSignal'
};
function summarize(bundle,w){
    const labels={rock:'relief_',drainage:'drain_',climate:'band_'};
    const measures={};
    for(const [name,domain] of Object.entries(bundle)){
        const [geometry,key]=domains[name];
        const prefix=labels[geometry];
        const indices=[...new Set(w.support.mesh[geometry].filter(k=>k>=0))].sort((a,b)=>a-b);
        const cols={};
        for(const [field,source] of Object.entries(domain)){
            const byId=C.index(source[key],'recordId');
            assert.equal(byId.size,indices.length);
            const signal=name==='climate'?climateSignals[field]:field;
            assert(signal);
            cols[field]=indices.map(q=>{
                const record=byId.get(prefix+q);
                assert(record&&record.signalKey===signal&&Number.isFinite(record.value)&&record.value>=0&&record.value<=1);
                return record.value;
            });
        }
        measures[name]={geometry,indices,cols};
    }
    return measures;
}

function timingAt(w,areas,shared,scope){
    const all=A.quarterly(w,w.coverage,shared);
    const dry=D.scope(w,w.coverage,areas);
    const before=C.index(all,'id');
    let lake=0,mixed=0,continuous=0,sea=0,missing=0;
    for(const v of dry){
        const x=before.get(v.id);
        assert.equal(v.cells,x.cells);
        if(!v.cells){
            assert.equal(v.permanent,null);
            assert.equal(x.waterTiming,null);
            sea++;
            continue;
        }
        if(!W.total(x.dry)){
            assert.equal(v.permanent.timing,null);
            lake++;
        }
        if(v.permanent.counts[0]===v.cells){
            assert.deepEqual(v.permanent.x,x.x);
            continuous++;
        }else mixed++;
        if(!v.permanent.timing)missing++;
    }
    assert.equal(W.total(dry.filter(v=>v.cells).map(v=>v.permanent.counts[0])),scope.dry.permanent);
    assert.equal(sea+continuous+mixed,w.groups.climateBands.length);
    return {dry,summary:{lake,continuous,mixed,sea,missing,all:C.hash(all),dry:C.hash(dry)}};
}

function run(out,item,scope){
    const w=recordSource(out,item);
    const g=w.groups;
    const {shared,areas}=supportAt(w,scope);
    const interval=timingAt(w,areas,shared,scope);
    const gate=checkGate(w);
    const p=H.sources(w,w.coverage);
    const h=W.interpret(w,w.coverage);
    const use=p.apply(h.domain);
    const physical=H.checkSpatial(g,h,w.coverage,use);
    const land=k=>w.coverage.climateBands[k].landCellCount>0;
    const sourceChange=H.domains(p.previous,use,land);
    const ocean=H.domains(p.previous,use,k=>!land(k));
    for(const z of Object.values(ocean))assert.equal(z.changed,0);
    const change=H.pairs(p.historical,h.domain,'perBasinScores');
    // These exposed domain calls have no storm argument. Reject implicit reads, including clamping to zero.
    const guard={...w,groups:{...g,seaRegions:g.seaRegions.map(row=>({...row,get stormPressure(){
        throw new Error('an unsupported storm was read');
    }}))}};
    const check=H.sources(guard,w.coverage);
    assert.deepEqual(check.historical,p.historical);
    assert.deepEqual(check.previous.load,p.previous.load);
    assert.deepEqual(check.previous.cadence,p.previous.cadence);
    const compact=summarize({climate:p.climate,season:p.seasonal,terrain:p.terrain,historical:p.historical,
        measured:h.domain,food:use.load,scarcity:use.cadence},w);
    const record={seed:w.seed,origin:item.origin,input:item.input,activity:item.support,
        coverage:C.hash(w.coverage),raw:h.decisions,compact,timing:interval.dry};
    const dest=join(out,w.certificate.mode,'bound',w.seed+'-domains.json');
    fs.writeFileSync(dest,JSON.stringify(record));
    const hash=C.rawHash(fs.readFileSync(dest));
    assert.equal(hash,C.hash(record));
    console.error(w.seed,w.certificate.mode,physical.exposed,interval.summary.missing,hash);
    return {seed:w.seed,mode:w.certificate.mode,origin:item.origin,input:item.input,areas:record.coverage,hash,
        ledger:h.ledger,fields:Object.fromEntries(Object.entries(compact).map(([k,v])=>[k,Object.keys(v.cols)])),
        sourceChange,change,physical,timing:interval.summary,gate,unreadStorm:true};
}

if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    const ids=args.length?args.map(Number):items.map((_,j)=>j);
    console.log(JSON.stringify(ids.map(j=>run(out,items[j],scopes[j])),null,1));
}
module.exports={run,summarize,timingAt};
