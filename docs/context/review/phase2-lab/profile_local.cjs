'use strict';
// Preserve the pressure/rhythm split, official field ranking and snapshots.
// Only the physical source walk changes. No effect on global domain values.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const W=require('./profile_walk.cjs');
const S=require('./profile_space.cjs');
const T=require('./profile_engine.cjs');
const {roundValue}=W.api;
const own=(o,k)=>Object.hasOwn(o,k);
const terrestrial=new Set(['hydrology','recovery','terrain','food','scarcity','ecology','isolation']);
const localOnly=new Set(['floodBreakRisk','droughtBreakRisk','catastrophePressure']);
const domains={climate:'climateBands',food:'climateBands',seasonality:'climateBands',storms:'climateBands',
    predictability:'climateBands',scarcity:'climateBands',hydrology:'riverBasins',terrain:'reliefRegions',
    ecology:'reliefRegions',catastrophe:'reliefRegions',recovery:'reliefRegions',isolation:'isolatedZones',
    travel:'macroRoutes',navigation:'macroRoutes',chokepoints:'chokepoints'};
function mass(row,v){
    return terrestrial.has(v.domainId)||localOnly.has(v.fieldId)?row.land:row.weight;
}
function entries(references,index,explain=false){
    const fields=new Map();
    for(const row of references){
        if(!own(index,row.t))continue;
        const list=index[row.t][row.id];
        assert(Array.isArray(list)&&list.length,'unresolved domain source '+row.t+' '+row.id);
        for(const entry of list){
            const {domainId,fieldId,value}=entry;
            assert.equal(domains[domainId],row.t);
            assert(Number.isFinite(value)&&value>=0&&value<=1);
            const weight=mass(row,entry);
            if(!weight)continue;
            const key=domainId+':'+fieldId;
            if(!fields.has(key))fields.set(key,{domainId,fieldId,unit:row.unit,first:value,weight:0,
                amount:0,count:0,...(explain&&{sources:[]})});
            const q=fields.get(key);
            assert.equal(q.unit,row.unit);
            q.amount+=weight*value;
            q.weight+=weight;
            q.count++;
            if(explain)q.sources.push([row.t,row.id,weight,value]);
        }
    }
    const result=[];
    for(const q of fields.values()){
        assert(q.weight>0&&Number.isFinite(q.amount));
        const value=roundValue(q.count===1?q.first:q.amount/q.weight);
        result.push({domainId:q.domainId,fieldId:q.fieldId,value,...(explain&&{basis:q})});
    }
    return result;
}

function reader(space,binding){
    // Captured signature of a validated binding, independent of the later caller.
    const expected=C.hash(binding),checked=new WeakMap();
    return (t,id,index,b)=>{
        if(!checked.has(index)){
            assert.equal(C.hash(b),expected,'substituted binding layer');
            checked.set(index,b);
        }
        assert.equal(checked.get(index),b);
        const refs=space.rows[t]?.get(id);
        assert(refs,'unbound '+t+' '+id);
        const output=entries(refs,index);
        assert(output.length>0,'no measured output for '+t+' '+id);
        return output;
    };
}
function configure(bound,space=S.load(bound)){
    const {x,g}=bound;
    assert.equal(space.receipt.packet,C.hash(g));
    const input=x.p.createPhase2InputBundle({macroGeographyPackage:g});
    const binding=x.p.createPhase2RecordBindingLayer(input);
    return {space,input,binding,get:reader(space,binding)};
}
function summaries(x,b,pressureFieldPackage,environmentalRhythmPackage){
    const context={phase2RecordBindingLayer:b,pressureFieldPackage,environmentalRhythmPackage};
    return {
        Pressure:x.p.createPressureSummaryGenerator().run(context),
        Rhythm:x.p.createRhythmSummaryGenerator().run(context)
    };
}
function replay(bound,control,pressure,rhythm){
    const summariesByType=summaries(bound.x,control.binding,pressure,rhythm);
    for(const [name,y] of [['Pressure',pressure],['Rhythm',rhythm]]){
        const result=summariesByType[name];
        const rows=result.recordBoundProfiles;
        assert.equal(rows.length,control.space.receipt.total);
        assert.deepEqual(result[name.toLowerCase()].summaries,y.summaries);
        assert.equal(C.hash(rows),C.hash(y.regionalProfiles),'unsubstantiated '+name+' profiles');
    }
    return summariesByType;
}
module.exports={configure,reader,entries,mass,summaries,replay,install:T.install};
