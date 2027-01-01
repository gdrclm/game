'use strict';
const assert=require('node:assert/strict');
const {isDeepStrictEqual:same}=require('node:util');
const I=require('./isolation_owner.cjs');
const S=require('./strategy_cohesion.cjs');
const A=require('./strategy_observation.cjs');
const B=require('./edge_binding.cjs');
const E=require('./axis_endpoints.cjs');
const C=require('./carriers.cjs');
const {compare}=require('./archipelago_checks.cjs');

function bridges(){
    const {controls:control}=require('./evidence/strategy-land.json');
    const profile=states=>{
        const cells=[3,4,5,6,7];
        const codes=[],map=[];
        cells.forEach((v,j)=>{
            codes[v]=j;
            const bits=Buffer.alloc(Math.ceil(states.length/8));
            states.forEach((s,t)=>bits[t>>>3]|=s[j]<<(t%8));
            map.push(bits);
        });
        return A.links({cells:{ticks:states.length,codes},map},cells,new Map([[3,3],[5,5],[7,7]])).joint
            .map(([l,r,t])=>[l-3,r-3,t]);
    };
    const steps=['10111','11101','01111','11111','11111'].map(v=>[...v].map(Number));
    assert.deepEqual(profile(steps),control.split);
    assert.deepEqual(profile(steps.slice().reverse()),control.split);
    const all=profile(Array.from({length:32},(_,j)=>Array.from({length:5},(_,k)=>(j>>>k)&1)));
    assert.deepEqual(all,[[0,2,4],[0,4,1],[2,4,4]]);
    const a=256+12;
    const body=Array(32768).fill(a);
    const rim={body:a,cells:[a],outside:4,coast:0,barriers:1};
    const trials=[];
    for(const [j,v] of [null,...E.faces(a)].entries()){
        if(j)body[v]=-1;
        const edge=E.boundary({...rim,coast:+(j>0),barriers:+(j<4)},body);
        assert.equal(edge.exterior,j);
        assert.equal(edge.barrier,4-j);
        trials.push(edge);
    }
    return {all,split:control.split,trials};
}
const stamps=t=>({version:t.version,inputs:C.hash(t.inputs),field:C.hash(t.field),trace:C.hash(t.segments)});
function negative(x,ob){
    const labels=[];
    const fail=(k,f)=>{
        assert.throws(f,assert.AssertionError,k);
        labels.push(k);
    };
    const alter=(k,f)=>fail(k,()=>{
        const a=structuredClone(ob.s);
        f(a);
        A.verify(x,a,ob.ref);
    });
    const first=a=>a.sectors[0];
    const inside=a=>a.sectors.find(q=>!q.bank);
    alter('wrong physical clock',q=>q.active='absent');
    alter('missing sector',q=>q.sectors.pop());
    alter('stolen port',q=>inside(q).bank=true);
    alter('lost coast',q=>q.fields.coast[0]^=1);
    alter('flood counted twice',q=>q.fields.cells.push(q.fields.flooded[0]));
    alter('dry barrier',q=>q.fields.barrier[0]^=1);
    alter('unmeasured slope',q=>q.fields.scores[0]=null);
    alter('neighbor stress',q=>first(q).stress+=.001);
    alter('foreign edge',q=>first(q).outside++);
    alter('false simultaneous path',q=>q.joint.push([first(q).access,inside(q).access,1]));
    alter('stale neighbor',q=>first(q).adjacent.push(inside(q).access));
    const old=x.c.price.cores;
    const end=x.c.price.ends.find(t=>t.continentId);
    const index=end.index;
    const tamper=f=>{
        const list=structuredClone(old);
        f(list[index]);
        return B.binding(x,list);
    };
    fail('moved goal',()=>tamper(q=>q.token++));
    fail('false terminal',()=>tamper(q=>q.access=-1));
    fail('former score',()=>S.evaluate({...x,c:{...x.c,price:{...x.c.price,cores:E.archivedCores(x.c)}}},ob));
    return labels;
}
function test(out,i){
    const x=B.load(out,i);
    const obs=A.load(x);
    const a=S.evaluate(x,obs);
    const r={...obs,s:{...obs.s,sectors:obs.s.sectors.slice().reverse(),main:obs.s.main.slice().reverse()}};
    assert.deepEqual(S.evaluate(x,r),a);
    const b=S.evaluate(x,obs,'flat');
    const h=S.evaluate(x,obs,'exteriorError');
    const flat=B.compact(a.diagnosis,b.diagnosis);
    const boundary=B.compact(a.diagnosis,h.diagnosis);
    const surface=a.segments.filter(z=>!z.bank);
    const former=h.segments.filter(z=>!z.bank);
    assert(surface.every(v=>v.coast===0&&!v.edges));
    assert(former.every(v=>v.coast>0));
    // Fresh isolation and archipelago responses on corrected support.
    let raw;
    assert.deepEqual(I.project(x,x.h,'annual',v=>raw=v),x.isolation);
    assert.deepEqual(raw,x.islandSource);
    const {maritime,...arch}=x.archipelago;
    const observations=compare(x.incidence,maritime,arch);
    assert.equal(observations.length,arch.pack.length);
    assert.deepEqual(I.project(x,x.h,'noIncidence').rows.map(q=>q.corePotentialScore),
                     x.isolation.rows.map(q=>q.corePotentialScore));
    const diagnostics=a.diagnosis.map((v,j)=>({...v,previous:h.diagnosis[j],
        noGrade:b.diagnosis[j].cohesion}));
    const changed=a.field.values.filter((z,k)=>z!==b.field.values[k]).length;
    const grades=[...obs.slopes.values()];
    const data={i,seed:x.c.u.seed,evidence:obs.ref.sha,edge:C.hash(x.edgeReceipt),...stamps(a),boundary,flat,
        anchorCount:x.edgeReceipt.goals.length,minimum:Math.min(...grades),maximum:Math.max(...grades),
        rejected:negative(x,obs),falseCoasts:former.length,changed,diagnostics,segments:a.segments};
    assert.deepEqual(S.evaluate(x,A.load(x)),a);
    console.error(i,data.falseCoasts,changed,flat,boundary,data.rejected.length);
    return data;
}
function load(out,i){
    const x=B.load(out,i);
    const v=S.load(x);
    const ref=require('./evidence/strategy-support.json').worlds.find(x=>x.i===i);
    assert.equal(C.hash(x.edgeReceipt),ref.edge);
    for(const [k,value] of Object.entries(stamps(v)))assert.equal(value,ref[k]);
    return {...x,continental:v};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify({bridges:bridges(),worlds:(args.length?args.map(Number):[5,6,10,11]).map(k=>test(out,k))},null,1));
}
module.exports={load,test,bridges};
