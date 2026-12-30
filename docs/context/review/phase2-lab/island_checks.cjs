'use strict';
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const S=require('./site_checks.cjs');
const C=require('./carriers.cjs');
const A=require('./island_access.cjs');
const {sum}=require('./site_binding.cjs');

function negative(x,data){
    const pairs=data.groups.flatMap(h=>h.pairs.map(z=>({h,z})));
    const sample=pairs.find(({z})=>z.choices.length&&z.choices[0].tokens.length>3);
    const {h,z}=sample;
    const r=z.choices[0];
    const get=A.fromCenters(x);
    const audit=(v,item=h)=>A.validate(x,get,item,z,v);
    const checks=[];
    const reject=(name,fn)=>{
        assert.throws(fn,assert.AssertionError,name);
        checks.push(name);
    };
    audit(r);
    const wrongSea={...h,sea:-1};
    reject('other sea',()=>audit(r,wrongSea));
    reject('foreign group',()=>audit(r,{...h,archipelagoId:'absent'}));
    reject('loop',()=>audit({...r,tokens:[r.tokens[0],...r.tokens]}));
    reject('broken landing',()=>audit({...r,landfall:r.landfall.slice().reverse()}));
    reject('wrong profile',()=>audit({...r,profile:r.profile.slice().reverse()}));
    reject('port toll twice',()=>audit({...r,total:r.total+r.priceTransition}));
    reject('cost of dry crossing',()=>audit({...r,priceDistance:r.priceDistance+.1}));
    reject('dry leg',()=>audit({...r,passageAt:[1,r.tokens.length-2]}));
    reject('foreign pair',()=>audit({...r,bodies:r.bodies.slice().reverse()}));
    reject('unmeasured wind',()=>audit({...r,legs:[{...r.legs[0],storm:r.legs[0].storm+.1}]}));
    reject('line as sea',()=>audit({...r,legs:[{...r.legs[0],cells:0}]}));
    reject('partial price',()=>audit({...r,km:r.km+1}));
    reject('wrong window',()=>audit({...r,window:{...r.window,steps:r.steps+1}}));
    reject('no observed time',()=>audit({...r,use:{windows:[],steps:0,longest:0,quarters:[0,0,0,0]}}));
    const chosen=x.c.coast.groups.find(g=>g.id===h.archipelagoId);
    const pack=q=>A.summarize(x,{...h,pairs:[q,...h.pairs.filter(b=>b!==z)]},chosen,get);
    reject('overlap',()=>pack({...z,choices:[r,...z.choices]}));
    reject('lost connection',()=>pack({...z,choices:z.choices.slice(1)}));
    reject('contradictory quarter',()=>pack({...z,coreBySeason:[-1,-1,-1,-1]}));
    reject('wrong pair count',()=>A.summarize(x,{...h,pairs:h.pairs.slice(1)},chosen,get));
    reject('duplicate link',()=>A.summarize(x,{...h,pairs:[...h.pairs,z]},chosen,get));
    const limited=pairs.find(v=>v.z.choices.some(q=>q.steps<x.c.cells.ticks));
    if(limited){
        const q=limited.z.choices.find(q=>q.steps<x.c.cells.ticks);
        const t=x.c.cells.ticks;
        const use={steps:t,quarters:Array(4).fill(t/4),longest:t,windows:[[0,t]]};
        reject('closed instant',()=>A.validate(x,get,limited.h,limited.z,{...q,use}));
    }
    return checks;
}
function build(x){
    const {c}=x;
    const {data,ref}=A.source(c);
    const control=require('./evidence/island-line-controls.json').worlds.find(v=>v.i===ref.i);
    const groups=A.evaluate(x,data);
    assert.equal(control.proof,ref.sha);
    const head={version:A.version,seed:ref.seed,i:ref.i,lines:ref.sha,sites:x.siteReceipt.sha,
        environment:c.u.origin,calendar:c.u.active,sea:c.coast.coordinates};
    const payload={...head,groups};
    return {data,ref,control,groups,head,payload};
}
function test(out,i){
    const x=S.load(out,i);
    const {data,ref,groups,head,payload,control}=build(x);
    const checks=negative(x,data);
    const rearrange=structuredClone(data);
    for(const g of rearrange.groups.reverse())for(const z of g.pairs.reverse()){
        z.choices.reverse();
        z.paths.reverse();
    }
    const empty={...x,c:{...x.c,axes:{...x.c.axes,routes:[]},coast:{...x.c.coast,intersection:[]}}};
    assert.deepEqual(A.evaluate(empty,rearrange),groups);
    const pairs=groups.flatMap(v=>v.pairs);
    const by=Object.fromEntries(Object.keys(groups[0].by).map(k=>[k,sum(groups.map(z=>z.by[k]))]));
    assert.equal(by.core,ref.summary.measured);
    assert.equal(by.core,control.totals[0]);
    assert.equal(by.matched,ref.summary.direct);
    assert.equal(sum(pairs.map(p=>p.options)),ref.summary.choices);
    const measures=groups.map(v=>({id:v.id,sea:v.sea,count:v.members.length,pairs:v.pairs.length,
        simultaneous:v.simultaneous,continuous:v.continuous,contact:v.contact,renewal:v.renewal,
        any:v.any.steps,all:v.all.steps,season:v.season,possible:v.possible,active:v.active,service:v.service,
        meanKm:v.meanKm,meanWind:v.meanWind,meanCost:v.meanCost,openQuality:v.openQuality}));
    const outputs={groups:groups.length,pairs:pairs.length,choices:ref.summary.choices,
        full:groups.filter(g=>g.active===g.possible).length,
        closed:groups.filter(g=>g.any.steps<x.c.cells.ticks).length,
        fresh:groups.filter(g=>g.renewal<g.contact).length,
        localized:groups.filter(g=>g.contact<g.simultaneous).length,
        span:groups.filter(g=>g.continuous<g.simultaneous).length,
        variableBerth:pairs.filter(p=>p.berths.length>1).length,
        variableApproach:pairs.filter(p=>p.profiles.length>1).length,
        variableLine:pairs.filter(p=>p.options>1).length,
        zero:pairs.filter(v=>!v.windows.steps).length};
    const blob=Buffer.from(JSON.stringify(payload));
    fs.writeFileSync(join(x.c.v.prepared.directory,ref.seed+'-local-communication.json'),blob);
    console.error(i,outputs,checks.length);
    return {...head,sha:C.rawHash(blob),checks,outputs,by,measures};
}
function load(out,i){
    const x=S.load(out,i);
    const d=build(x);
    const ref=require('./evidence/island-checks.json').find(t=>t.i===i);
    for(const [k,v] of Object.entries(d.head))assert.equal(ref[k],v);
    assert.equal(ref.sha,C.rawHash(x.c.v.w.blob('local-communication')));
    assert.equal(ref.sha,C.rawHash(Buffer.from(JSON.stringify(d.payload))));
    return {...x,communication:d.payload,localReceipt:ref};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify((args.length?args.map(Number):[5,6,10,11]).map(k=>test(out,k)),null,1));
}
module.exports={load,build,test};
