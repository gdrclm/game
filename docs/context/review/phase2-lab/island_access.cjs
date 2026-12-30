'use strict';
// Re-measure every choice on the real spherical chart before summarizing a group.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const {expand,merge,count}=require('./site_clock.cjs');
const {live,both}=require('./isolation_access.cjs');
const {faces}=require('./axis_price.cjs');
const {sum,ratio}=require('./site_binding.cjs');
const {intervals,pairTruth}=require('./local_service.cjs');
const {roundValue}=C.owner('macro/connectivity-graph-builder.js','roundValue');
const version='lab-local-voyage-1';

function source(c){
    const ref=require('./evidence/island-lines.json').find(z=>z.i===c.u.i);
    const raw=c.v.w.blob('group-lines');
    assert.equal(C.rawHash(raw),ref.sha);
    const data=JSON.parse(raw);
    assert.equal(data.version,'lab-island-lines-1');
    assert.equal(data.measurement,c.coast.observation);
    assert.equal(data.prices,C.rawHash(c.v.w.blob('prices')));
    for(const k of ['seed','i','origin','mode','bank','clock','stone','weather','pressure','channels',
        'measure','active','coordinates'])assert.equal(data[k],c.u[k],k);
    assert.equal(4*data.steps,c.cells.ticks);
    for(const k of Object.keys(data))if(k!=='groups')assert.equal(data[k],ref[k]);
    return {data,ref};
}
function fromCenters(x){
    const {c}=x;
    const support=new Map();
    const sectors=new Map(c.u.cores.map(u=>[u.access,u]));
    return (profile,cell,group,body)=>{
        const q=c.price.coast[profile];
        assert(q&&q.area===body&&q.group===group.archipelagoId&&q.sea==='sea_'+group.sea);
        const u=sectors.get(q.access);
        assert(u&&u.body===body&&u.cells.includes(cell));
        if(!support.has(u.index)){
            const paths=expand(u.cell,k=>faces(k).filter(h=>c.mesh.body[h]===u.body),k=>live(c,k));
            assert.equal(sum(Array.from(paths.values(),v=>count(v))),u.cellTime);
            const row=x.site.reach.rows[u.index];
            assert(row.cell===u.cell&&row.index===u.index);
            support.set(u.index,{paths,wet:M.readClock(row.joined,c.cells.ticks),
                renew:M.readClock(row.backed,c.cells.ticks)});
        }
        const {paths,wet,renew}=support.get(u.index);
        assert(paths.has(cell));
        return {active:paths.get(cell),wet,renew,index:u.index};
    };
}
function validate(x,get,h,z,r){
    const {c}=x;
    const n=c.cells.ticks;
    const v=M.trace(c,r,{token:r.tokens[0]},{token:r.tokens.at(-1)});
    assert.equal(v.legs.length,1);
    assert.equal(v.legs[0].sea,h.sea);
    assert.deepEqual(v.window,r.window);
    assert.deepEqual(v.exits,[0,v.m.length-2]);
    assert.deepEqual(r.passageAt,v.exits);
    assert.deepEqual(r.bodies,[z.a,z.b]);
    assert.equal(r.legs.length,1);
    for(const k of ['sea','cells','begin','end'])assert.equal(r.legs[0][k],v.legs[0][k]);
    for(const k of ['storm','peak','km','lengthPrice'])M.close(r.legs[0][k],v.legs[0][k]);
    const a=get(r.profile[0],v.m[0],h,z.a),b=get(r.profile[1],v.m.at(-1),h,z.b);
    const use=M.readClock(r.use,n);
    assert(r.use.steps>0);
    const effective=both(M.readClock(r.window,n),both(a.active,b.active));
    assert(use.every((k,j)=>(k&~effective[j])===0),'closed path or origin');
    const joint=both(use,both(a.wet,b.wet));
    const refill=both(use,both(a.renew,b.renew));
    const costs=v.movement.map(a=>a/(1+a)).concat(v.tolls);
    assert(costs.length===5&&costs.every(M.unit));
    const meanEdgeRouteCost=roundValue(sum(costs)/costs.length);
    return {use,effective,joint,refill,price:r.total,wetKm:r.wetKm,storm:v.legs[0].storm,
        meanEdgeRouteCost,centers:[a.index,b.index],profile:r.profile,landfall:r.landfall};
}
function read(bits,n){
    const out=new Uint8Array(n);
    for(let i=0;i<n;++i)out[i]=(bits[i>>>3]>>>(i%8))&1;
    return out;
}
function pair(x,get,h,z,series){
    const n=x.c.cells.ticks;
    pairTruth(z,n/4,series);
    const ref=intervals(z.core,n);
    const record=()=>Buffer.alloc(Math.ceil(n/8));
    const covered=record(),joint=record(),refill=record();
    let value=0,distance=0,quality=0,storm=0;
    const ids=new Map(),profiles=new Set();
    const chosen=new Float64Array(n).fill(Infinity);
    const q=z.choices.map(r=>validate(x,get,h,z,r)).sort((a,b)=>a.price-b.price||Buffer.compare(a.use,b.use));
    for(const v of q){
        assert(v.use.every((k,j)=>!(k&covered[j])),'duplicate service');
        merge(covered,v.use,v.use);
        merge(joint,v.joint,v.joint);
        merge(refill,v.refill,v.refill);
        const amount=count(v.use);
        for(let l=0;l<n;l++)if(v.use[l>>>3]&(1<<(l%8)))chosen[l]=v.price;
        value+=v.price*amount;
        distance+=v.wetKm*amount;
        quality+=(1-v.meanEdgeRouteCost)*amount;
        storm+=v.storm*amount;
        const id=v.landfall.join('/');
        profiles.add(v.profile.join('/'));
        ids.set(id,(ids.get(id)||0)+amount);
    }
    assert.deepEqual(read(covered,n),ref);
    for(const v of q){
        const avail=read(v.effective,n);
        for(let j=0;j<n;j++)if(avail[j])assert(chosen[j]<=v.price+1.e-11,'cheaper simultaneous alternative');
    }
    const steps=count(covered);
    assert.equal(steps,z.core.count);
    assert.equal(count(both(refill,joint)),count(refill));
    const windows=M.clock(covered,n),contacts=M.clock(joint,n),renewal=M.clock(refill,n);
    assert.equal(steps,sum(Array.from(ids.values())));
    return {a:z.a,b:z.b,options:q.length,berths:Array.from(ids).sort(),profiles:Array.from(profiles).sort(),
        value,distance,quality,storm,windows,contacts,renewal};
}
function summarize(x,entry,geom,get){
    const h=entry,n=x.c.cells.ticks;
    assert.equal(geom.id,h.archipelagoId);
    assert.equal(geom.sea,h.sea);
    assert.deepEqual(geom.members,h.members);
    const required=new Set();
    for(const a of h.members)for(const b of h.members)if(a<b)required.add(a+'/'+b);
    const series=Object.fromEntries(['pairs','core','matched','bypass','otherLanding','untraced']
        .map(k=>[k,new Uint32Array(n)]));
    const pairs=h.pairs.map(z=>{
        assert(required.delete(z.a+'/'+z.b));
        return pair(x,get,h,z,series);
    }).sort((l,r)=>l.a-r.a||l.b-r.b);
    assert(pairs.length&&required.size===0);
    const requested=n*pairs.length;
    const active=sum(series.core);
    const total=fn=>sum(pairs.map(fn));
    assert.equal(active,total(k=>k.windows.steps));
    const by=Object.fromEntries(Object.entries(series).map(([k,v])=>[k,sum(v)]));
    assert.equal(by.pairs,by.matched+by.bypass+by.otherLanding+by.untraced);
    const open=total(k=>k.contacts.steps);
    const fresh=total(k=>k.renewal.steps);
    const quality=total(k=>k.quality);
    const combined=total(k=>k.windows.longest);
    const summarizeClock=f=>M.clock(Buffer.from(Array.from({length:Math.ceil(n/8)},(_,i)=>{
        let u=0;
        for(let j=0;j<8&&8*i+j<n;j++)if(f(series.core[8*i+j]))u|=1<<j;
        return u;
    })),n);
    const season=[0,1,2,3].map(q=>total(k=>k.windows.quarters[q])/(requested/4));
    assert(open<=active&&fresh<=open&&quality<=active);
    return {id:geom.id,sea:h.sea,members:h.members,pairs,by,possible:requested,active,
        any:summarizeClock(q=>q>0),all:summarizeClock(q=>q===pairs.length),season,
        simultaneous:active/requested,continuous:combined/requested,service:quality/requested,
        contact:open/requested,renewal:fresh/requested,
        meanCost:ratio(total(k=>k.value),active),meanKm:ratio(total(k=>k.distance),active),
        meanWind:ratio(total(k=>k.storm),active),openQuality:ratio(quality,active)};
}
function evaluate(x,data){
    const geometry=C.index(x.c.coast.groups,'id');
    const input=C.index(data.groups,'archipelagoId');
    const g=fromCenters(x);
    assert.equal(input.size,geometry.size);
    return Array.from(geometry.values(),entry=>summarize(x,input.get(entry.id),entry,g));
}
if(require.main===module){
    const I=require('./site_checks.cjs');
    const [out,...args]=process.argv.slice(2);
    for(const i of args.map(Number)){
        const x=I.load(out,i);
        const {data}=source(x.c);
        const a=evaluate(x,data);
        console.log(i,a.length,a.filter(z=>z.simultaneous===1).length,a.filter(z=>z.contact===0).length);
    }
}
module.exports={version,source,evaluate,fromCenters,summarize,validate,read};
