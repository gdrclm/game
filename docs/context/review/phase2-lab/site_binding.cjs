'use strict';
// A separate bound observation for each land address, including temporarily flooded interiors.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const {live}=require('./isolation_access.cjs');
const {faces}=require('./axis_price.cjs');
const version='lab-site-resource-1';
const keys=['dry','anyLocal','locallyBacked','bank','renewed','paths','newPaths','flowing','pathKmTicks',
    'newKmTicks','opportunity','exchanged','film','lake','rain','thaw','snowEnd','flooded','snowfall',
    'sublimated','channel','refill','exit','exitWarm','exitRenewed'];
const spans=['dryGap','localRun','onsets'];
const nonnegative=x=>Number.isFinite(x)&&x>=0;
const int=x=>Number.isSafeInteger(x)&&x>=0;
const sum=v=>v.reduce((a,b)=>a+b,0);
const ratio=(a,b)=>b>0?a/b:null;
function close(a,b){
    assert(nonnegative(a)&&nonnegative(b));
    assert(Math.abs(a-b)<=1.e-12*Math.max(a,b),'unreconciled quantity');
}
function verifyCell(d,i,n){
    for(const k of keys)assert(d[k][i].length===4&&d[k][i].every(nonnegative),k);
    for(const k of spans)assert(int(d[k][i])&&d[k][i]<=4*n,k);
    const total=sum(d.locallyBacked[i]);
    assert((total>0)===(d.localRun[i]>0)&&(total>0)===(d.onsets[i]>0));
    assert(d.dryGap[i]<=sum(d.dry[i])-total&&d.onsets[i]<=total&&d.localRun[i]<=total);
    assert(total<=d.onsets[i]*d.localRun[i]);
    for(let k=0;k<4;k++){
        const [dry,any,local,bank,renewed,paths,newPaths,flow,km,newKm,D,E,film,lake,
            rain,thaw,snowEnd,flood,snowfall,sub,channel,refill,exit,warm,backed]=keys.map(a=>d[a][i][k]);
        assert([dry,any,local,bank,renewed,paths,newPaths,flow].every(int));
        assert(paths<=dry&&dry<=n&&renewed<=newPaths&&newPaths<=paths&&newPaths<n);
        assert(any<=paths&&local<=any&&bank<=local&&renewed<=local&&local<=bank+renewed);
        assert(renewed<=flow&&flow<=any&&any<=flow+bank&&any-local<=flow-renewed);
        assert((km>0)===(paths>flow)&&(newKm>0)===(newPaths>renewed));
        assert((channel>0)===(flow>0)&&(refill>0)===(renewed>0)&&refill<=channel);
        assert(backed<=warm&&warm<=exit&&backed<=refill&&warm<=channel);
        assert((flood===0&&dry===n&&lake===0)||flood===1);
        assert(E<=D);
        close(film+lake,E);
    }
}
function geometry(c,p){
    const {cells,sector,clearId,body,drainage,data}=p;
    const ids=c.mesh.body.flatMap((id,k)=>id>=0?[k]:[]);
    assert.deepEqual(cells,ids);
    assert.deepEqual(Object.keys(data).sort(),[...keys,...spans].sort());
    for(const a of [sector,clearId,body,drainage,...Object.values(data)])assert.equal(a.length,ids.length);
    const clockByCode=new Map();
    const lookup=new Map();
    const regions=new Map();
    const sectors=Array.from({length:c.u.cores.length},()=>[]);
    const ticks=c.cells.ticks;
    assert.equal(ticks,4*p.steps);
    const open=new Set();
    for(const [j,k] of ids.entries()){
        assert.equal(body[j],c.mesh.body[k]);
        assert.equal(drainage[j],c.mesh.drainage[k]);
        const code=c.cells.codes[k];
        if(!clockByCode.has(code))clockByCode.set(code,M.clock(live(c,k),ticks));
        const active=clockByCode.get(code);
        assert.deepEqual(data.dry[j],active.quarters);
        if(active.windows.at(-1)?.[1]===ticks)open.add(k);
        lookup.set(k,j);
        const sec=sector[j];
        if(sec!==-1){
            assert(int(sec)&&sec<sectors.length);
            sectors[sec].push(k);
        }
        const id=body[j];
        if(!regions.has(id))regions.set(id,[]);
        regions.get(id).push(k);
        verifyCell(data,j,p.steps);
    }
    const hubs=new Map();
    for(const [j,u] of c.u.cores.entries()){
        assert.equal(u.index,j);
        assert(!hubs.has(u.access));
        hubs.set(u.access,j);
        assert.deepEqual(sectors[j],u.cells);
    }
    // Rebuild every dry component at the last tick, even when it has no coastline.
    const enclosed=[];
    for(const k of cells){
        if(!open.delete(k))continue;
        const group=[k];
        for(let l=0;l<group.length;l++){
            const h=group[l];
            const index=lookup.get(h);
            assert.equal(clearId[index],k);
            assert.equal(sector[index],hubs.get(k)??-1);
            for(const q of faces(h))if(open.delete(q))group.push(q);
        }
        if(!hubs.has(k))enclosed.push(group.sort((a,b)=>a-b));
    }
    for(const [i,k] of cells.entries()){
        const end=clockByCode.get(c.cells.codes[k]).windows.at(-1)?.[1]===ticks;
        if(!end)assert(clearId[i]===-1&&sector[i]===-1);
    }
    return {lookup,regions,sectors,enclosed};
}
function bind(c,raw,ref,sectors=require('./evidence/route-origins.json').find(a=>a.i===c.u.i)){
    const p=JSON.parse(raw);
    assert.equal(p.version,version);
    assert.equal(p.seed,c.u.seed);
    assert.equal(ref.i,c.u.i);
    for(const k of ['seed','i','origin','mode','bank','clock','stone','weather','pressure','channels',
        'measure','active','coordinates'])assert.equal(p[k],c.u[k],k);
    const w=c.v.w.support;
    assert.equal(p.access,w.activity);
    assert.equal(p.dt,w.dt);
    assert.equal(p.areaM2,w.areaM2);
    assert.equal(p.steps,w.steps);
    assert.equal(p.sectors,sectors.sha);
    assert.equal(p.support,C.rawHash(c.v.w.blob('water')));
    assert.equal(ref.sha,C.rawHash(raw));
    assert.equal(ref.land,p.cells.length);
    for(const k of Object.keys(p))if(!['cells','sector','clearId','body','drainage','data','masks'].includes(k))
        assert.equal(p[k],ref[k]);
    const g=geometry(c,p);
    assert.equal(g.enclosed.length,ref.inlandGroups);
    assert.equal(sum(g.enclosed.map(q=>q.length)),ref.enclosed);
    return {p,g,ref};
}
function load(c){
    const ref=require('./evidence/site-resource.json').find(a=>a.i===c.u.i);
    return bind(c,c.v.w.blob('site'),ref);
}
module.exports={load,bind,geometry,verifyCell,close,sum,ratio,keys,spans,version};
