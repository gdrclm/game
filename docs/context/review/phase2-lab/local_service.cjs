'use strict';
// Pair support in the geographical group, independently of selection of strategic terminals.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const I=require('./incidence.cjs');
const total=a=>a.reduce((s,n)=>s+n,0);
const sorted=v=>[...v].sort();
const key=(a,b)=>a+'/'+b;

function intervals(w,n){
    const mask=new Uint8Array(n);
    let last=-1,span=0;
    for(const [a,b] of w.intervals){
        assert(Number.isSafeInteger(a)&&Number.isSafeInteger(b)&&a>last&&a<b&&b<=n);
        mask.fill(1,a,b);
        last=b;
        span=Math.max(span,b-a);
    }
    assert.equal(w.count,total(mask));
    assert.equal(w.continuous,span);
    assert.equal(w.crossingStart,!!mask[0]);
    assert.equal(w.crossingEnd,!!mask[n-1]);
    return mask;
}
function subset(x,y){
    assert.equal(x.length,y.length);
    for(let i=0;i<x.length;i++)if(x[i]>y[i])assert.fail('unsupported overlap');
}
function add(x,y){
    for(let i=0;i<x.length;i++)x[i]|=y[i];
}
function quarters(mask,n){
    return Array.from({length:4},(_,j)=>total(mask.subarray(j*n,(j+1)*n)));
}
function pairTruth(row,n,series) {
    const {a,b}=row;
    const steps=4*n;
    const read=k=>intervals(k,steps);
    assert(a<b);
    const open=read(row.sameSea),core=read(row.core);
    subset(core,open);
    assert.deepEqual(quarters(open,n),row.bySeason);
    assert.deepEqual(quarters(core,n),row.coreBySeason);
    const observed=new Set();
    const direct=new Uint8Array(steps),lands=new Uint8Array(steps);
    for(const path of row.paths){
        assert((path.a===a&&path.b===b)||(path.a===b&&path.b===a));
        assert(path.km>0&&Number.isFinite(path.km)&&path.ports.length===2);
        assert(path.ports.every(t=>Number.isSafeInteger(t)&&t>=0)&&path.ports[0]!==path.ports[1]);
        assert(/^[a-f0-9]{64}$/.test(path.trace)&&!observed.has(path.trace));
        observed.add(path.trace);
        const line=read(path.line),ends=read(path.ends),samePort=read(path.samePort);
        const anchored=read(path.coreLine);
        subset(samePort,ends);
        subset(samePort,open);
        subset(line,samePort);
        subset(anchored,line);
        subset(anchored,core);
        add(lands,samePort);
        add(direct,line);
    }
    assert.deepEqual(direct,read(row.directUnion));
    assert.deepEqual(lands,read(row.samePortUnion));
    for(let u=0;u<steps;u++){
        series.pairs[u]+=open[u];
        series.core[u]+=core[u];
        if(row.paths.length){
            series.matched[u]+=direct[u];
            series.bypass[u]+=lands[u]-direct[u];
            series.otherLanding[u]+=open[u]-lands[u];
        } else series.untraced[u]+=open[u];
    }
}
function connect(w,incidence,book) {
    const {n,groups}=incidence;
    const {groupMap}=I.carriers(w,incidence,'expanded');
    assert.equal(book.seed,w.seed);
    assert.equal(book.version,'local-marine-links-1');
    assert.equal(book.clock,incidence.clock);
    assert.equal(book.coverage,incidence.address);
    assert.equal(book.physical,incidence.physical);
    assert.equal(book.dt,incidence.dt);
    assert.equal(book.steps,4*n);
    const local=C.index(book.groups,'archipelagoId');
    assert.equal(local.size,groups.length);
    const physical=C.index(groups,'id');
    return groupMap.map(({support,potential})=>{
        const {archipelagoId:id}=support;
        const g=local.get(id),geom=physical.get(id);
        assert(g&&geom&&geom.primarySeaRegionId==='sea_'+g.sea);
        assert.deepEqual(g.members,geom.members);
        assert.deepEqual(g.macro,sorted(support.macroRouteIds));
        const needed=new Set();
        for(const a of g.members)for(const b of g.members)if(a<b)needed.add(key(a,b));
        const series=Object.fromEntries(['pairs','core','matched','bypass','otherLanding','untraced']
            .map(k=>[k,new Uint32Array(4*n)]));
        for(const e of g.pairs){
            assert(needed.delete(key(e.a,e.b)));
            pairTruth(e,n,series);
        }
        assert.equal(needed.size,0);
        const possible=g.pairs.length;
        assert(possible>0&&possible===g.members.length*(g.members.length-1)/2);
        for(let i=0;i<4*n;i++)assert.equal(series.pairs[i],series.matched[i]+series.bypass[i]+
            series.otherLanding[i]+series.untraced[i]);
        const same=series.pairs.map(v=>Number(v===possible));
        const none=series.pairs.map(v=>Number(v===0));
        const byQuarter=Object.fromEntries(Object.entries(series).map(([k,a])=>[k,quarters(a,n)]));
        const meanAccess=total(series.pairs)/(4*n*possible);
        return {support,potential,withinGroup:{members:g.members,possible,meanAccess,byQuarter,
            allPairsAtOnce:quarters(same,n),none:quarters(none,n),
            independentOfTerminals:true,measurement:book.version}};
    });
}
function load(w,out){
    const proof=require('./evidence/incidence.json').find(t=>t.seed===w.seed);
    const evidence=require('./evidence/marine-pairs.json').find(t=>t.seed===w.seed);
    const data=I.read(w,out,proof);
    const raw=fs.readFileSync(join(out,w.seed+'-marine-pairs.json'));
    assert.equal(C.rawHash(raw),evidence.sha);
    return {data,book:JSON.parse(raw)};
}
function test(w,out){
    const {book,data}=load(w,out);
    const rows=connect(w,data,book);
    const line=d=>d.groups.flatMap(g=>g.pairs).flatMap(v=>v.paths)[0];
    const negatives=[d=>d.physical='stale',d=>d.clock='wrong',d=>d.coverage='moved',
        d=>d.groups[0].members.push(-1),d=>d.groups[0].pairs.pop(),
        d=>d.groups[0].pairs.push(d.groups[0].pairs[0]),d=>d.groups[0].macro.push('imagined'),
        d=>line(d).line.count++,d=>line(d).ports[1]=line(d).ports[0],
        d=>line(d).samePort.intervals.push([0,2]),d=>d.groups[0].pairs[0].coreBySeason[1]++,
        d=>line(d).a=line(d).b,d=>d.dt/=2];
    for(const change of negatives){
        const altered=structuredClone(book);
        change(altered);
        assert.throws(()=>connect(w,data,altered),assert.AssertionError);
    }
    const perm=structuredClone(book);
    perm.groups.reverse();
    for(const g of perm.groups){g.pairs.reverse();for(const e of g.pairs)e.paths.reverse();}
    assert.deepEqual(connect(w,data,perm),rows);
    const noRoute=structuredClone(data);
    for(const route of noRoute.samples.expanded.rows)route.steps=0;
    for(const g of perm.groups)g.macro=[];
    const quiet=connect(w,noRoute,perm);
    assert.deepEqual(quiet.map(u=>u.withinGroup),rows.map(u=>u.withinGroup));
    assert(quiet.every(u=>!u.support.macroRouteIds.length));
    assert.deepEqual(connect(w,data,book),rows);
    const output=JSON.stringify({seed:w.seed,physical:book.physical,steps:book.steps,
        clock:book.clock,coverage:book.coverage,version:'group-service-1',rows});
    fs.writeFileSync(join(out,w.seed+'-group-service.json'),output);
    const by=rows.map(t=>t.withinGroup);
    const sums=Object.fromEntries(Object.keys(by[0].byQuarter).map(k=>[k,total(by.map(g=>total(g.byQuarter[k])))]));
    return {seed:w.seed,physical:book.physical,sha:C.rawHash(output),negative:negatives.length,
        groups:rows.length,pairs:total(by.map(g=>g.possible)),sums,
        allYear:by.filter(g=>g.meanAccess===1).length,
        allTogether:by.filter(g=>total(g.allPairsAtOnce)>0).length,
        sometimesClosed:by.filter(g=>total(g.none)>0).length,
        min:Math.min(...by.map(g=>g.meanAccess)),max:Math.max(...by.map(g=>g.meanAccess)),
        noMacro:rows.filter(r=>!r.support.macroRouteIds.length).length};
}
if(require.main===module){
    const [q,out,...ids]=process.argv.slice(2);
    const input=require('./evidence/water-physical.json');
    console.log(JSON.stringify(ids.map(Number).map(s=>test(C.source(q,out,input.find(t=>t.seed===s)),out)),null,1));
}
module.exports={load,connect,intervals,pairTruth};
