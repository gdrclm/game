'use strict';
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const S=require('./profile_space.cjs');
const L=require('./profile_local.cjs');
const D=require('./profile_census.cjs');
const V=require('./profile_runs.cjs');
const {api}=require('./profile_walk.cjs');
const {load}=require('./strategy_binding.cjs');
function toy(){
    const a={t:'climateBands',id:'a',weight:3,land:2,unit:'cells'};
    const b={...a,id:'b',weight:1,land:0};
    function values(x){
        return [{domainId:'climate',fieldId:'coldPressure',value:x},{domainId:'food',fieldId:'foodStress',value:x}];
    }
    const index={climateBands:{a:values(.75),b:values(.25)}};
    const output=L.entries([a,b],index);
    assert.deepEqual(output.map(q=>q.value),[.625,.75]);
    assert.deepEqual(L.entries([b,a],index),output);
    assert.deepEqual(L.entries([b],index).map(q=>q.fieldId),['coldPressure']);
    assert.throws(()=>L.entries([a,{...b,unit:'km'}],index));
    assert.throws(()=>L.entries([a,{...b,id:'absent'}],index));
    assert.throws(()=>L.entries([a],{climateBands:{a:values(NaN)}}));
    return {unequalWeights:output,negative:3};
}

function witness(space,index,example){
    const {type,target,fieldId,first,second,control}=example;
    const refs=space.rows[type].get(target);
    function test(change){
        const id=change.source;
        const before=index[type][id];
        const update={...index,[type]:{...index[type],[id]:before.map(v=>v.fieldId===fieldId?
            {...v,value:change.substitute}:v)}};
        const read=x=>L.entries(refs,x,true).find(q=>q.fieldId===fieldId);
        const a=read(index),b=read(update);
        assert.equal(a.value,first.input);
        assert.equal(a.basis.count,1);
        assert.equal(b.value,id===target?change.substitute:first.input);
        assert.deepEqual(read(index),a);
        return {source:id,before:a.value,after:b.value,prior:change.conditional};
    }
    return {target,fieldId,own:test(first),indirect:test(second),other:control&&test(control)};
}
function inspect(space,name,previous,current,experiment){
    const index=D.domains(name,previous);
    const field=name==='Pressure'?'pressureSignals':'rhythmSignals';
    const other=name==='Pressure'?'rhythmSignals':'pressureSignals';
    const old=C.index(previous.regionalProfiles,'profileId');
    const changed={},ids=new Set();
    assert.equal(old.size,current.length);
    let primary=0,unexposed=0,fields=0,weighted=0;
    for(const row of current){
        const {recordId:id,recordType:t,profileId:key}=row;
        assert(old.has(key)&&!ids.has(key));
        ids.add(key);
        assert.equal(key,t+':'+id);
        assert.equal(row.sourcePackageId,previous.packageId);
        assert.equal(Object.keys(row[other]).length,0);
        const refs=space.rows[t].get(id);
        const source=L.entries(refs,index,true);
        const own=index[t]?.[id]||[];
        const truth=new Map(source.map(v=>[v.fieldId,v]));
        assert.equal(source.length,truth.size);
        assert(source.length);
        for(const v of own){
            const q=truth.get(v.fieldId);
            if(!q){
                assert(!L.mass(refs.find(q=>q.t===t&&q.id===id),v));
                unexposed++;
                continue;
            }
            assert.equal(q.basis.count,1);
            assert.equal(q.basis.sources[0][1],id);
            assert.equal(q.value,api.roundValue(v.value));
            primary++;
        }
        assert(Object.keys(row[field]).length);
        for(const [k,v] of Object.entries(row[field])){
            assert.equal(v,truth.get(k).value);
            fields++;
        }
        weighted+=source.filter(v=>v.basis.count>1).length;
        if(name==='Rhythm'){
            for(const [k,v] of Object.entries(row.recoverySnapshot))assert.equal(v,truth.get(k).value);
            if(t==='seaRegions')assert.deepEqual(row.recoverySnapshot,{});
        }
        const data=changed[t]??={records:0,changed:0};
        data.records++;
        if(C.hash(row)!==C.hash(old.get(key)))data.changed++;
    }
    return {type:name,records:ids.size,primary,unexposed,fields,weighted,changed,hash:C.hash(current),
        witness:witness(space,index,experiment[name].witness)};
}
function compare(out,i){
    const baseline=require(join(out,'profile-recovery-'+i+'.json'));
    const read=k=>V.read(out,baseline,k,'recovery');
    const bound=load(out,i);
    const {x,g}=bound;
    const control=L.configure(bound);
    const {space,binding,get}=control;
    assert.equal(C.hash(binding),baseline.hashes.phase2RecordBindingLayer);
    assert.equal(C.hash(g),baseline.packet);
    const p=read('pressureFieldPackage'),r=read('environmentalRhythmPackage');
    const orig=require(join(out,'census-'+i+'.json'))[0];
    const idx=D.domains('Pressure',p);
    const example=orig.Pressure.witness;
    assert.throws(()=>get(example.type,example.target,idx,{...binding,phaseId:'other'}));
    assert.throws(()=>get(example.type,'unknown',idx,binding));
    L.install(x,get);
    const y=L.summaries(x,binding,p,r);
    const counters=[];
    for(const [name,w]of [['Pressure',p],['Rhythm',r]]){
        const z=y[name];
        assert.deepEqual(z[name.toLowerCase()].summaries,w.summaries);
        counters.push(inspect(space,name,w,z.recordBoundProfiles,orig));
    }
    const a={...p,regionalProfiles:y.Pressure.recordBoundProfiles};
    const b={...r,regionalProfiles:y.Rhythm.recordBoundProfiles};
    L.replay(bound,control,a,b);
    const forged=[...a.regionalProfiles];
    forged[0]={...forged[0],summary:'unrelated'};
    assert.throws(()=>L.replay(bound,control,{...a,regionalProfiles:forged},b),/unsubstantiated/);
    assert.equal(C.hash(binding),baseline.hashes.phase2RecordBindingLayer);
    return {tests:toy(),source:space.receipt,recordBinding:C.hash(binding),pressure:baseline.hashes.pressureFieldPackage,
        rhythm:baseline.hashes.environmentalRhythmPackage,counters,negative:['changed binding','unknown address','forged profile']};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(i?compare(out,+i):toy(),null,1));
}
module.exports={toy,compare,inspect,witness};
