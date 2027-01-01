'use strict';
// Reconstruct the physics of each cost witness from independent chart edges and clocks.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const A=require('./supply_keys.cjs');
const R=require('./route_guard.cjs');

function open(x){
    const {i}=x.c.u;
    return measured(x,require('./evidence/supply-keys.json').find(row=>row.i===i),
        require('./evidence/route-guard.json').worlds.find(j=>j.i===i),
        require('./evidence/supply-search.json').find(row=>row.i===i));
}
function measured(x,before,source,proof){
    const c=x.c,{i,seed,origin,active,reach}=c.u;
    const chosen=A.selection(x);
    const key=c.v.w.blob('supply-keys');
    assert.equal(before.keys,C.hash(A.nodes(c)));
    assert.equal(before.source,source.sha);
    assert.equal(before.sha,C.rawHash(key));
    assert.deepEqual(JSON.parse(key).main,chosen.main);
    const raw=c.v.w.blob('supply');
    assert.equal(C.rawHash(raw),proof.sha);
    const rows=JSON.parse(raw);
    assert.equal(rows.version,'lab-supply-time-1');
    assert.deepEqual(rows.goals,chosen.main);
    assert.equal(rows.withdrawal,Math.min(...chosen.main));
    assert.equal(rows.primary.length,c.price.cores.length);
    for(const [k,v] of Object.entries({i,seed,origin,calendar:active,reach,anchors:before.sha,costs:c.hashes.prices})){
        assert.equal(rows[k],v);
        assert.equal(proof[k],v);
    }
    return {rows,proof};
}
function self(c,r,src){
    assert.deepEqual(r.tokens,[src.token]);
    assert.deepEqual(r.landfall,[]);
    assert.deepEqual(r.profile,[]);
    for(const k of ['total','priceTransition','priceDistance','km','wetKm'])assert.equal(r[k],0);
    const box=M.box(r.tokens[0],c.lanes.fine);
    assert.equal(box.m,src.cell);
    const window=M.clock(c.map[c.cells.codes[box.m]],c.cells.ticks);
    assert.equal(r.steps,window.steps);
    return {window,m:[src.cell]};
}
function row(c,info,k,targets){
    const src=c.price.cores[k];
    const n=c.cells.ticks;
    assert(src&&info.k===k&&info.token===src.token);
    const bits=Buffer.alloc(Math.ceil(n/8));
    const option=new Int32Array(n).fill(-1);
    const price=new Float64Array(n).fill(Infinity);
    const goal=new Int32Array(n).fill(-1);
    const clocks=[];
    for(const [j,z] of info.options.entries()){
        assert(targets.includes(z.goal),'foreign goal');
        const dst=c.price.cores[z.goal];
        const part=k===z.goal?self(c,z,src):M.trace(c,z,src,dst,null,true);
        M.contained(z.use,part.window,n);
        assert(z.use.steps>0);
        const hit=M.readClock(z.use,n);
        const full=M.readClock(part.window,n);
        for(let l=0;l<hit.length;++l){
            assert.equal(hit[l]&bits[l],0,'two deliveries counted at one time');
            bits[l]|=hit[l];
        }
        for(const [a,b] of z.use.windows)for(let l=a;l<b;l++){
            price[l]=z.total;
            goal[l]=z.goal;
            option[l]=j;
        }
        clocks.push(full);
    }
    // A selected witness may serve a subset of its feasible instants. Across those
    // witnesses no more expensive plan can be selected in a common open instant.
    for(const [j,z] of info.options.entries()){
        const full=clocks[j];
        for(let l=0;l<n;l++)if((full[l>>>3]&(1<<(l&7)))&&price[l]<Infinity){
            assert(price[l]<=z.total+1e-12,'nonminimal observed cost');
        }
    }
    const clock=M.clock(bits,n);
    const distinct=new Set(goal);
    distinct.delete(-1);
    return {price,goal,clock,option,changes:distinct.size>1,count:info.options.length};
}

function summarize(a,den){
    const {price,clock,goal}=a;
    assert(Number.isFinite(den)&&den>=1);
    const sum=price.reduce((s,v)=>Number.isFinite(v)?s+v:s,0);
    const support=clock.steps;
    const raw=support>0?sum/support:null;
    const equivalent=(sum/den+price.length-support)/price.length;
    const normalize=v=>Number.isFinite(v)?v/den:1;
    const best=price.reduce((v,r)=>Math.min(v,normalize(r)),1);
    const instant=normalize(price.at(-1));
    assert(M.unit(equivalent)&&equivalent>=best-1.e-12);
    const targets={};
    for(const g of goal)if(g>=0)targets[g]=(targets[g]||0)+1;
    assert.equal(Object.values(targets).reduce((a,b)=>a+b,0),support);
    return {clock,amount:raw,equivalent,best,instant,targets};
}

function validate(c,rows,proof){
    const n=c.cells.ticks;
    const q=proof.summary;
    const {primary,goals,withdrawal,denominator:d}=rows;
    assert.equal(n,q.times);
    assert.equal(q.centers,c.u.cores.length);
    assert.equal(q.anchors,goals.length);
    const main=primary.map((v,k)=>row(c,v,k,goals));
    let peak=-Infinity;
    for(const {price} of main)for(const v of price)if(Number.isFinite(v))peak=Math.max(v,peak);
    assert.equal(peak,q.maximum);
    assert.equal(d,Math.max(1,peak));
    const results=main.map(a=>summarize(a,d));
    const count=f=>main.filter(f).length;
    assert.equal(count(a=>a.clock.steps===n),q.always);
    assert.equal(count(a=>a.clock.steps===0),q.never);
    assert.equal(count(a=>a.changes),q.switches);
    assert.equal(main.reduce((s,a)=>s+n-a.clock.steps,0),q.unserved);
    for(const k of ['best','instant','equivalent']){
        M.close(results.reduce((s,b)=>s+b[k],0)/results.length,k==='equivalent'?q.mean:q[k]);
    }
    const active=goals.filter(g=>g!==withdrawal);
    const changed=new Map();
    const later=main.map(a=>({...a,price:a.price.slice(),goal:a.goal.slice()}));
    let lost=0,swaps=0,raised=0,sum=0;
    for(const z of rows.changes){
        const {k}=z;
        const prior=main[k];
        assert(prior.goal.includes(withdrawal)&&!changed.has(k));
        const other=row(c,z,k,active);
        changed.set(k,other);
        const closed=Buffer.alloc(Math.ceil(n/8));
        for(let i=0;i<n;++i){
            if(prior.goal[i]===withdrawal){
                const delta=other.price[i]-prior.price[i];
                assert(delta>=-1.e-12);
                if(!Number.isFinite(delta)){
                    ++lost;
                    closed[i>>>3]|=1<<(i&7);
                }else{
                    ++swaps;
                    if(delta>1e-12)++raised;
                    sum+=delta;
                }
                later[k].price[i]=other.price[i];
                later[k].goal[i]=other.goal[i];
            }else assert.equal(other.goal[i],-1);
        }
        const available=M.readClock(prior.clock,n).map((v,j)=>v&~closed[j]);
        later[k].clock=M.clock(available,n);
    }
    assert.equal(lost+swaps,q.selected);
    assert.equal(lost,q.lost);
    assert.equal(swaps,q.replaced);
    assert(later.every(a=>!a.goal.includes(withdrawal)));
    let next=1;
    for(const {price} of later)for(const v of price)if(Number.isFinite(v))next=Math.max(next,v);
    // Compare on a common scale as well as a raw-price basis, keeping both yearly ceilings.
    const ref=Math.max(next,d);
    const baseline=main.map(a=>summarize(a,ref));
    const withdrawalRows=later.map(a=>summarize(a,ref));
    assert(baseline.every((a,k)=>a.equivalent<=withdrawalRows[k].equivalent+1.e-12));
    return {results,baseline,withdrawalRows,summary:{changed:changed.size,lost,swaps,raised,
        difference:swaps?sum/swaps:null,denominator:d,withdrawalDenominator:next,
        extraPaths:rows.changes.reduce((s,k)=>s+k.options.length,0),
        transits:primary.reduce((s,k)=>s+k.options.filter(z=>z.landfall.length>2).length,0),
        traversals:primary.reduce((s,k)=>s+k.options.reduce((u,z)=>u+z.tokens.length,0),0)}};
}
function load(out,i){
    const x=R.load(out,i);
    const {rows,proof}=open(x);
    return {...x,delivery:{rows,proof,...validate(x.c,rows,proof)}};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify((args.length?args.map(Number):[5,6,10,11]).map(i=>{
        const {delivery:d}=load(out,i);
        console.error(i,d.summary);
        return {i,...d.summary,receipt:C.hash(d.results)};
    }),null,1));
}
module.exports={open,measured,row,summarize,validate,load};
