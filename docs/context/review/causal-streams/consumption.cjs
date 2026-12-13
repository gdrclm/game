'use strict';
const assert=require('node:assert/strict');
const { historical, hash }=require('../tone-isolation/derivation.cjs');
const {worldgenPhase0:p,worldgenFoundation:f,worldgenPhase2:t}=historical;
const stream=p.causalStreams.version;
// Only compare persisted JSON fields. Include every changed path, not just
// a sample of metadata or the final validation flag.
function differences(x,y,path='',out=[]){
    if(x===y) return out;
    if(x && y && typeof x==='object' && typeof y==='object'){
        for(const k of new Set([...Object.keys(x),...Object.keys(y)])) differences(x[k],y[k],path+'/'+k,out);
    } else out.push([path,x,y]);
    return out;
}
const results=[];
for(const seed of [2027808484,1168653571]){
    const calls=[];
    const rng=p.createPhase0Rng;
    p.createPhase0Rng=(k,o)=>{
        const r=rng(k,o), values=[];
        calls.push({scope:o.scopeId,values});
        return {...r,nextFloat(){
            const n=r.nextFloat();
            values.push(n);
            return n;
        }};
    };
    p.createPhase0World(seed,{},stream);
    p.createPhase0Rng=rng;
    const cfg=p.getCorrelationShapingConfig();
    assert.equal(calls[1].scope,cfg.scopeId);
    assert.deepEqual(calls.map(x=>x.values.length),[13,4]);
    const prefix=cfg.clusterIds.map((id,i)=>[id,p.getWorldSeedProfileAxisFieldIds()[i],calls[1].values[i]]);
    assert.deepEqual(calls[0].values.slice(0,4),calls[1].values);
    const world=f.runWorldGenFoundation;
    let input;
    const engine=t.createPhase2Engine;
    t.createPhase2Engine=()=>({run(data){input=data;return engine().run(data);}});
    try{
        world(seed,{generationVersion:f.generationVersions.causal,includeAdmission:true});
    }catch(error){
        if(error.phase!=='phase2'||error.kind!=='retryable_gameplay') throw error;
    }finally{ t.createPhase2Engine=engine; }
    const project=data=>{
        const out=engine().run(data).output;
        return JSON.parse(JSON.stringify(out.exportResult.exported?out.exportResult.bundle:{
            pressure:out.pressureFieldPackage,rhythm:out.environmentalRhythmPackage,
            pressureSummary:out.pressureSummaryOutput,rhythmSummary:out.rhythmSummaryOutput,report:out.validationReport
        }));
    };
    const control=project(input);
    const rows={};
    for(const key of ['pressureSeed','rhythmSeed']){
        const changed=project({...input,[key]:(input[key]^1)>>>0});
        const delta=differences(control,changed);
        console.error(seed,key,delta.length,delta.slice(0,2));
        const classes={};
        for(const [path,a,b] of delta){
            const field=path.split('/').pop();
            classes[field]=(classes[field]||0)+1;
            if(typeof a==='string'){
                assert.equal(a.replaceAll(String(input[key]),String((input[key]^1)>>>0)),b);
                continue;
            }
            assert.equal(a,input[key]);
            assert.equal(b,(input[key]^1)>>>0);
        }
        rows[key]={classes,paths:hash(delta),example:delta[0]};
    }
    assert.equal(hash(project(input)),hash(control));
    results.push({seed,prefix,control:hash(control),rows});
}
console.log(JSON.stringify(results,null,2));
