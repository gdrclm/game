'use strict';
// A selected shore terminal and its inland centre may have different addresses.
// Test overland access at the exact times of each complete line.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const {faces}=require('./axis_price.cjs');

const live=(c,k)=>c.map[c.cells.codes[k]];
function both(a,b){
    assert.equal(a.length,b.length);
    return a.map((v,j)=>v&b[j]);
}
function walk(c,core,bank){
    const n=c.cells.ticks;
    assert(core.access===bank.access&&core.body===bank.body&&core.index===bank.index);
    assert.equal(c.mesh.body[bank.cell],core.body);
    for(const node of [core,bank])assert.equal(M.box(node.token,c.lanes.fine).m,node.cell);
    const on=k=>live(c,k);
    let work=both(on(core.cell),on(bank.cell));
    const feasible=Buffer.alloc(work.length);
    const proofs=[];
    while(work.some(Boolean)){
        const k=work.findIndex(a=>a);
        const bit=work[k]&-work[k];
        const from=new Map([[core.cell,null]]);
        const queue=[core.cell];
        for(let l=0;l<queue.length&&!from.has(bank.cell);++l){
            const a=queue[l];
            for(const b of faces(a))if(c.mesh.body[b]===core.body&&(on(b)[k]&bit)&&!from.has(b)){
                from.set(b,a);
                queue.push(b);
            }
        }
        if(!from.has(bank.cell)){
            work[k]&=~bit;
            continue;
        }
        const cells=[];
        let ok=work;
        for(let a=bank.cell;a!==null;a=from.get(a)){
            cells.push(a);
            ok=both(ok,on(a));
        }
        assert(ok[k]&bit);
        proofs.push({cells:cells.reverse(),clock:M.clock(ok,n)});
        for(let j=0;j<work.length;++j){
            feasible[j]|=ok[j];
            work[j]&=~ok[j];
        }
    }
    return {feasible,proofs};
}

function lines(x){
    const {c,b}=x;
    const n=c.cells.ticks;
    const byId=C.index(c.axes.terminals,'nodeId');
    const terminal=new Map();
    const support=c.axes.terminals.map(t=>{
        const core=c.price.cores[t.index];
        assert(c.u.cores[t.index].cells.includes(t.cell));
        if(t.role==='bank'){
            const q=c.price.coast[t.profile];
            assert.equal(t.nodeId,'bank_'+q.id);
            assert.equal(t.token,c.u.contacts[q.pick].bank);
        }else assert(t.role==='interior'&&core.id===t.nodeId&&core.token===t.token);
        const {feasible,proofs}=walk(c,core,t);
        assert(proofs.length);
        const entry={terminal:t.nodeId,source:core.id,clock:M.clock(feasible,n),proofs};
        terminal.set(t.nodeId,{...entry,feasible});
        return entry;
    });
    const trace=C.index(c.axes.routes,'id');
    const projections=[];
    const summaries=[];
    for(const r of b.outputs.macroRoutes.candidateRoutes){
        const full=trace.get(r.routeId);
        const p=terminal.get(r.fromNodeId),q=terminal.get(r.toNodeId);
        assert(p&&q&&p.source!==q.source);
        assert.equal(byId.get(p.terminal).token,full.tokens[0]);
        assert.equal(byId.get(q.terminal).token,full.tokens.at(-1));
        const active=M.readClock(full.window,n);
        const usable=M.clock(both(active,both(p.feasible,q.feasible)),n);
        if(usable.steps)projections.push({routeId:r.routeId,nodePathIds:[p.source,q.source]});
        summaries.push({id:r.routeId,from:p.source,to:q.source,all:full.window.steps,usable});
    }
    assert.equal(trace.size,summaries.length);
    return {support,projections,summaries};
}
module.exports={lines,walk,both,live};
