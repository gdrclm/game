'use strict';
// A whole-year shoreline terminal and an inland stream can be open at different times.
const assert=require('node:assert/strict');
const {live,both}=require('./isolation_access.cjs');
const {faces}=require('./axis_price.cjs');
const M=require('./route_metric.cjs');
const {sum}=require('./site_binding.cjs');
const lut=Uint8Array.from({length:256},(_,j)=>j.toString(2).split('1').length-1);
const count=a=>{let s=0;for(let i=0;i<a.length;i++)s+=lut[a[i]];return s;};
function merge(to,from,when){
    assert(to.length===from.length&&when.length===to.length);
    let more=0;
    for(let i=0;i<to.length;i++){
        const extra=from[i]&when[i]&~to[i];
        to[i]|=extra;
        more|=extra;
    }
    return more!==0;
}
function decode(c,y){
    const {p,ref}=y;
    const {masks:t,data:d,cells}=p;
    const n=c.cells.ticks;
    assert.equal(ref.patterns,t.pages.length);
    assert.deepEqual(Object.keys(t).sort(),['bank','pages','renewed']);
    assert.equal(new Set(t.pages).size,t.pages.length);
    assert.equal(t.bank.length,cells.length);
    assert.equal(t.renewed.length,cells.length);
    const used=new Set([...t.bank,...t.renewed]);
    const pages=t.pages.map((k,j)=>{
        const bits=Buffer.from(k,'base64');
        assert.equal(bits.length,Math.ceil(n/8));
        if(n%8)assert.equal(bits.at(-1)>>(n%8),0);
        assert.equal(bits.toString('base64'),k);
        assert(used.delete(j));
        return {bits,quarter:M.clock(bits,n).quarters};
    });
    assert.equal(used.size,0);
    const local=new Map();
    const flow=new Map();
    const banks=new Map();
    for(const [j,k] of cells.entries()){
        const a=pages[t.bank[j]],b=pages[t.renewed[j]];
        assert.deepEqual(d.bank[j],a.quarter);
        assert.deepEqual(d.renewed[j],b.quarter);
        const dry=live(c,k);
        const v=Buffer.alloc(dry.length);
        for(let l=0;l<v.length;l++){
            v[l]=a.bits[l]|b.bits[l];
            assert(!(v[l]&~dry[l]));
        }
        // Initial flow at each boundary may be inherited. It can never have this lower bound.
        for(let h=0;h<n;h+=p.steps)assert(!(b.bits[h>>>3]&(1<<(h%8))));
        const q=M.clock(v,n);
        assert.deepEqual(q.quarters,d.locallyBacked[j]);
        assert.equal(d.localRun[j],q.longest);
        assert.equal(d.onsets[j],q.windows.length);
        assert.equal(d.dryGap[j],M.clock(dry.map((e,l)=>e&~v[l]),n).longest);
        local.set(k,v);
        flow.set(k,b.bits);
        banks.set(k,a.bits);
    }
    return {local,flow,banks};
}
function expand(start,neighbors,calendar){
    // Bit k of an address is reachable iff there is one wholly open path at time k.
    const paths=new Map([[start,Buffer.from(calendar(start))]]);
    const queue=[start],next=new Set(queue);
    for(let h=0;h<queue.length;h++){
        const a=queue[h];
        const src=paths.get(a);
        next.delete(a);
        for(const b of neighbors(a)){
            const dst=paths.get(b)||Buffer.alloc(src.length);
            if(!merge(dst,src,calendar(b)))continue;
            paths.set(b,dst);
            if(!next.has(b)){
                next.add(b);
                queue.push(b);
            }
        }
    }
    return paths;
}
function measure(c,y,clock){
    const {p,g}=y;
    const n=c.cells.ticks;
    const outside=new Map();
    const rows=c.u.cores.map(u=>{
        const neighbors=k=>faces(k).filter(h=>c.mesh.body[h]===u.body);
        const a=expand(u.cell,neighbors,k=>live(c,k));
        const active=Buffer.alloc(Math.ceil(n/8));
        const local=Buffer.alloc(active.length);
        const refill=Buffer.alloc(active.length);
        const bank=Buffer.alloc(active.length);
        let area=0,localArea=0,refillArea=0,other=0,missed=0;
        for(const [k,v] of a){
            const j=g.lookup.get(k);
            assert.equal(p.body[j],u.body);
            const reach=count(v);
            assert(reach>0);
            area+=reach;
            if(p.sector[j]!==u.index)other+=reach;
            if(p.sector[j]===-1){
                if(!outside.has(k))outside.set(k,Buffer.alloc(active.length));
                merge(outside.get(k),v,v);
            }
            merge(active,v,v);
            merge(local,v,clock.local.get(k));
            merge(refill,v,clock.flow.get(k));
            merge(bank,v,clock.banks.get(k));
            localArea+=count(both(v,clock.local.get(k)));
            refillArea+=count(both(v,clock.flow.get(k)));
        }
        assert.equal(area,u.cellTime);
        assert.deepEqual(active,live(c,u.cell));
        for(const k of u.cells){
            const coverage=a.get(k);
            assert(coverage);
            missed+=count(live(c,k))-count(coverage);
        }
        const dry=M.clock(active,n);
        const joined=M.clock(local,n);
        const backed=M.clock(refill,n);
        const lake=M.clock(bank,n);
        const unserved=M.clock(active.map((e,j)=>e&~local[j]),n);
        assert.equal(unserved.steps+joined.steps,dry.steps);
        assert.equal(count(both(refill,local)),backed.steps);
        assert(joined.steps<=localArea&&backed.steps<=refillArea&&refillArea<=localArea&&localArea<=area);
        return {index:u.index,cell:u.cell,area,other,missed,localArea,refillArea,dry,joined,backed,lake,unserved};
    });
    const details=[];
    for(const [j,k] of p.cells.entries()){
        if(p.sector[j]!==-1)continue;
        const dry=sum(p.data.dry[j]);
        if(!dry)continue;
        const reachable=outside.has(k)?count(outside.get(k)):0;
        assert(dry>=reachable);
        details.push({k,access:p.clearId[j],body:p.body[j],dry,reachable});
    }
    return {rows,details};
}
module.exports={count,merge,decode,expand,measure};
