'use strict';
// A cut at the basin -> score edge. Mixed counterfactuals are never serialised as worlds.
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const W=require('./water_fields.cjs');
const H=require('./water_chain.cjs');
const {recordSource,supportAt,items,scopes,portsOfSea,links}=require('./environment_records.cjs');
const {summarize}=require('./environment_domains.cjs');
const seals=require('./evidence/environment-domains.json');

function source(out,i,records=items,receipts=seals){
    const w=recordSource(out,records[i]);
    const p=H.sources(w,w.coverage);
    const h=W.interpret(w,w.coverage);
    assert.equal(h.ledger,receipts[i].ledger);
    const saved=w.blob('domains');
    assert.equal(C.rawHash(saved),receipts[i].hash);
    const doc=JSON.parse(saved);
    assert.deepEqual(doc.raw,h.decisions);
    assert.equal(doc.origin,records[i].origin);
    return {w,p,h,doc};
}

function cut(a,b){
    assert.equal(a.w.seed,b.w.seed);
    assert.deepEqual(a.w.streams,b.w.streams);
    for(const key of ['body','rock','drainage','sea']){
        assert.deepEqual(a.w.support.mesh[key],b.w.support.mesh[key]);
    }
    const projection=g=>g.riverBasins.map(({riverBasinId,basinType,basinContinuity,catchmentScale,
             sourceMountainSystemIds,terminalSeaRegionIds,reliefRegionIds})=>({riverBasinId,basinType,
             basinContinuity,catchmentScale,sourceMountainSystemIds,terminalSeaRegionIds,reliefRegionIds}));
    assert.deepEqual(projection(a.w.groups),projection(b.w.groups));
    assert.deepEqual(a.p.terrain,b.p.terrain);
    const prior=H.pairs(a.p.historical,b.p.historical,'perBasinScores');
    for(const k of Object.values(prior))assert.equal(k.changed,0);
    const totals=H.pairs(a.h.domain,b.h.domain,'perBasinScores');
    const before=C.hash([a.h.domain,b.h.domain]);
    function project(climate,basins){
        const y=climate.p.apply(basins.h.domain);
        H.checkSpatial(climate.w.groups,basins.h,climate.w.coverage,y);
        const compact=summarize({food:y.load,scarcity:y.cadence},climate.w);
        const result={};
        for(const [name,v] of Object.entries(compact)){
            if(climate===basins)assert.deepEqual(v,climate.doc.compact[name]);
            const index=new Map(v.indices.map((q,j)=>[q,j]));
            for(const [k,col] of Object.entries(v.cols)){
                result[k]=climate.w.support.mesh.climate.map(q=>Math.round(1e6*col[index.get(q)]));
                assert(result[k].every(v=>Number.isSafeInteger(v)&&v>=0&&v<=1e6));
            }
        }
        return result;
    }
    const aa=project(a,a),ab=project(a,b),ba=project(b,a),bb=project(b,b);
    assert.deepEqual(project(a,a),aa);
    assert.deepEqual(project(b,b),bb);
    assert.equal(before,C.hash([a.h.domain,b.h.domain]));
    const cells=a.w.support.mesh.body;
    const land=cells.filter(k=>k>=0).length;
    const result={};
    for(const key of Object.keys(aa)){
        const counts=Array(8).fill(0);
        const values=[0,0,0,0,0,0];
        let nonAdditive=0,peak=0,site=null,linear=0;
        for(let i=0;i<cells.length;i++){
            const [x,y,z,t]=[aa,ab,ba,bb].map(set=>set[key][i]);
            const water=y-x,newWater=t-z,climate=z-x,newClimate=t-y,joint=t-x;
            const mixed=newWater-water;
            assert.equal(mixed,newClimate-climate);
            assert.equal(joint,water+climate+mixed);
            if(cells[i]<0){
                assert(!water&&!newWater);
                continue;
            }
            counts[Number(!!water)+Number(!!climate)*2+Number(!!joint)*4]++;
            // Compare integer micro-units, separating the one-unit final rounding of each corner.
            if(mixed)nonAdditive++;
            if(Math.abs(mixed)>2)linear++;
            if(Math.abs(mixed)>peak){
                peak=Math.abs(mixed);
                site={i,x,y,z,t};
            }
            [water,newWater,climate,newClimate,joint,mixed].forEach((v,k)=>values[k]+=Math.abs(v));
        }
        assert.equal(W.total(counts),land);
        result[key]={counts,nonAdditive,beyondFinalRounding:linear,peak,site,absolute:values.map(v=>v/(1e6*land))};
    }
    return {seed:a.w.seed,start:a.doc.origin,finish:b.doc.origin,land,prior,measured:totals,
            corners:[aa,ab,ba,bb].map(m=>C.hash(m)),unchanged:true,results:result};
}

function negatives(out,w,i,j){
    const failures=[];
    const wrong=items[j];
    const fail=(k,f)=>{
        assert.throws(f,error=>error instanceof assert.AssertionError);
        failures.push(k);
    };
    const t=items[i];
    for(const k of ['input','support','origin','coordinates','local']){
        assert.notEqual(t[k],wrong[k],k);
        fail(k,()=>recordSource(out,{...t,[k]:wrong[k]}));
    }
    fail('wrong mode',()=>recordSource(out,{...t,certificate:wrong.certificate}));
    fail('missed reset',()=>supportAt(w,scopes[j]));
    for(const k of ['pairs','dry'])fail('mixed '+k,()=>supportAt(w,{...scopes[i],[k]:scopes[j][k]}));
    const r=w.groups.seaRegions[0],entry=w.src.seas.find(q=>q.seaRegionId===r.seaRegionId);
    fail('numerical placeholder',()=>portsOfSea({...r,stormPressure:0},entry,w.support.steps));
    fail('partial year',()=>portsOfSea(r,entry,w.support.steps+1));
    fail('unsupported access',()=>portsOfSea(r,{...entry,cross:[entry.cells*w.support.steps+1,0,0,0]},w.support.steps));
    fail('mixed stream',()=>links(w.seed,{...w.streams,pressureSeed:w.streams.pressureSeed^1},t.certificate));
    fail('W changed',()=>links(w.seed,w.streams,{...t.certificate,W:'detached'}));
    const original=w.support.rows[0];
    const broken={...original,exchanged:original.opportunity.map(x=>1+x*2)};
    fail('excess evaporation',()=>W.interpret({...w,support:{...w.support,rows:[broken,...w.support.rows.slice(1)]}},w.coverage));
    assert.equal(W.interpret(w,w.coverage).ledger,seals[i].ledger);
    return failures;
}

function main(out){
    const trial=[];
    for(const [a,b] of [[3,0],[4,1],[0,2]]){
        const x=source(out,a),y=source(out,b);
        const guards=negatives(out,y.w,b,a);
        const contrast=cut(x,y);
        trial.push({a,b,guards,contrast});
        console.error(y.w.seed,a,b,guards.length,contrast.results.foodStress.absolute);
    }
    return trial;
}
if(require.main===module)console.log(JSON.stringify(main(process.argv[2]),null,1));
module.exports={source,cut,negatives};
