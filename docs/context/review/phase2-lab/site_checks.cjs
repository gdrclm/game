'use strict';
// Separate physical signatures and calendar contrasts from interpretations of survival.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const I=require('./isolation_checks.cjs');
const M=require('./route_metric.cjs');
const B=require('./site_binding.cjs');
const T=require('./site_clock.cjs');
const P=require('./site_profile.cjs');
const {sum,ratio,close}=B;

function graph(){
    // All nonempty undirected graphs on four vertices. Enumerate all vertex states in two bytes.
    let verified=0;
    for(let graph=1;graph<64;graph++){
        const adjacent=[[],[],[],[]];
        let k=0;
        for(let i=0;i<4;i++)for(let j=i+1;j<4;j++)if(graph&(1<<k++)){
            adjacent[i].push(j);adjacent[j].push(i);
        }
        const cal=adjacent.map((v,j)=>{
            const a=Buffer.alloc(2);
            for(let t=0;t<16;t++)if(t&(1<<j))a[t>>>3]|=1<<(t%8);
            return a;
        });
        for(let root=0;root<4;root++){
            const by=T.expand(root,j=>adjacent[j],j=>cal[j]);
            for(let t=0;t<16;t++){
                const cells=new Set(t&(1<<root)?[root]:[]);
                for(const a of cells)for(const b of adjacent[a])if(t&(1<<b))cells.add(b);
                for(let l=0;l<4;l++){
                    assert.equal(Boolean(by.get(l)?.[t>>>3]&(1<<(t%8))),cells.has(l));
                    ++verified;
                }
            }
        }
    }
    const cut=T.expand(0,k=>[[1],[0,2],[1]][k],k=>Buffer.from([[1],[3],[2]][k]));
    assert(!cut.has(2));
    return verified;
}
function cases(){
    function test(h,local,n=4,D=1,flood=0){
        const q=P.base();
        for(const [j,z] of h.entries()){
            const v=Object.fromEntries(B.keys.map(k=>[k,[[0]]]));
            const row={dry:n,opportunity:D,film:z,exchanged:z,flooded:flood,locallyBacked:local[j],
                anyLocal:local[j],bank:local[j],paths:local[j]};
            for(const [k,val] of Object.entries(row))v[k][0][0]=val;
            P.measure(v,0,0,q,n);
        }
        return P.report(q,n*h.length,n);
    }
    const a=test([1,0],[4,0]),b=test([0,1],[4,0]);
    assert(a.contact===b.contact&&a.opportunity===b.opportunity);
    assert(a.observed===.5&&b.observed===0);
    const c=test([.5],[1]);
    assert.equal(c.observed,.125);
    assert.equal(test([0],[3],4,0).conditional,null);
    assert.equal(test([.5],[3],4,1,1).opportunity,null);
    assert.equal(test([0],[3]).conditional,0);
    assert.equal(test([.5],[0]).conditional,0);
    return {checked:7,coincidence:[a.observed,b.observed],partial:c.observed};
}
function negatives(c,r){
    const {p,ref}=r;
    const cases=[];
    const reject=(name,fn)=>{
        assert.throws(fn,assert.AssertionError,name);
        cases.push(name);
    };
    const blob=c.v.w.blob('site');
    for(const k of ['origin','active','coordinates','fields','sectors','support','clock','access','version','sha']){
        // Fields is a digest of packed source values, verified by Python. The JS consumer seals all bytes.
        if(k==='fields')continue;
        reject('wrong '+k,()=>B.bind(c,blob,{...ref,[k]:'broken'}));
    }
    reject('trailing data',()=>B.bind(c,Buffer.concat([blob,Buffer.from(' ')]),ref));
    const fake=(key,value)=>({...p,[key]:[value,...p[key].slice(1)]});
    reject('duplicate cell',()=>B.geometry(c,fake('cells',p.cells[1])));
    reject('foreign sector',()=>B.geometry(c,fake('sector',p.sector.length)));
    reject('foreign basin',()=>B.geometry(c,fake('drainage',-1)));
    reject('bad component',()=>B.geometry(c,fake('clearId',M.N)));
    function damaged(key,change,index=0){
        const d=p.data;
        const row=d[key][index].slice();
        change(row);
        const copy=d[key].slice();
        copy[index]=row;
        B.verifyCell({...d,[key]:copy},index,p.steps);
    }
    reject('nonfinite recharge',()=>damaged('refill',a=>a[0]=NaN));
    reject('excess outflow',()=>damaged('exitRenewed',a=>a[0]=1+p.data.exitWarm[0][0]));
    reject('off clock',()=>damaged('dry',a=>a[0]=p.steps+1));
    reject('lake counted as film',()=>damaged('film',a=>a[0]+=1));
    reject('invented backing',()=>damaged('locallyBacked',a=>a[0]=p.steps+1));
    reject('same site twice',()=>P.at(r,[p.cells[0],p.cells[0]]));
    reject('sea as a land site',()=>P.at(r,[c.mesh.body.findIndex(k=>k===-1)]));
    reject('duplicate mask',()=>T.decode(c,{...r,p:{...p,masks:{...p.masks,pages:p.masks.pages.map((k,j)=>j?k:p.masks.pages[1])}}}));
    const ids=p.masks.renewed.slice();
    const u=p.data.renewed.findIndex(a=>a[0]>0),v=p.data.renewed.findIndex(a=>sum(a)===0);
    assert(u>=0&&v>=0);
    [ids[u],ids[v]]=[ids[v],ids[u]];
    reject('renewal at other location',()=>T.decode(c,{...r,p:{...p,masks:{...p.masks,renewed:ids}}}));
    const nonempty=p.data.dryGap.findIndex(n=>n>0);
    assert(nonempty>=0);
    const gaps=p.data.dryGap.slice();
    gaps[nonempty]--;
    reject('gap duration',()=>T.decode(c,{...r,p:{...p,data:{...p.data,dryGap:gaps}}}));
    return cases;
}
function study(y,sites){
    const {p,g}=y;
    const d=p.data,n=p.steps;
    let actual=0,shift=0,mixed=0,contact=0,energy=0;
    const cells=sites.map(k=>g.lookup.get(k));
    for(const j of cells)for(let k=0;k<4;k++){
        if(d.flooded[j][k]||!d.opportunity[j][k])continue;
        const h=d.film[j][k]/d.opportunity[j][k];
        energy+=h;
        contact+=d.locallyBacked[j][k]/n;
        actual+=h*(d.locallyBacked[j][k]/n);
        shift+=h*(d.locallyBacked[j][(k+1)%4]/n);
    }
    const total=4*cells.length;
    return {match:actual/total,shift:shift/total,product:(energy/total)*(contact/total)};
}
function analysis(x,r){
    const {c}=x;
    const {y,payload:p}=r;
    const {g,ref}=y;
    const previous=require('./evidence/isolation-probes.json').find(t=>t.i===p.i);
    assert.equal(previous.proof,p.isolation);
    const lone=previous.rows.map(k=>{
        const site=P.at(y,[k.cell]);
        const actual=site.all;
        close(actual.contact,k.local);
        if(k.realized===null)assert.equal(actual.measure.opportunity,0);
        else close(actual.measure.exchanged/actual.measure.opportunity,k.realized);
        return {id:k.cell,sole:k.sole,observed:actual.observed,rate:actual.conditional,contact:actual.contact,
            available:k.potential,exposure:actual.coverage};
    });
    const basins=C.index(c.v.w.support.rows,'id');
    const contrast=[];
    const result=[];
    for(const [j,sites] of g.sectors.entries()){
        const a=p.sectors[j];
        const node=x.isolation.rows[j];
        const zone=p.reach.rows[j];
        assert.equal(a.id,node.nodeId);
        assert.equal(c.u.cores[j].cell,zone.cell);
        const sample=study(y,sites);
        close(sample.match,a.all.observed);
        const ids=[...new Set(sites.map(k=>'drain_'+c.mesh.drainage[k]))];
        const parents=ids.map(k=>basins.get(k));
        const count=sum(parents.map(r=>r.cells));
        const average=ratio(sum(parents.map(z=>sum(z.locallyBacked))),sum(parents.map(z=>sum(z.dry))));
        const address=a.all.contact;
        assert(count>=sites.length&&average!==null&&address!==null);
        if(count>sites.length)contrast.push({j,cells:sites.length,entire:count,average,address});
        result.push({j,id:a.id,body:c.u.cores[j].body,cell:zone.cell,size:sites.length,
            valid:a.validSeasons,full:zone.joined.steps===zone.dry.steps,renewal:zone.backed.steps,bank:zone.lake.steps,
            potential:node.autonomousSurvivalScore,area:a.areaM2,local:address,exchange:a.all.opportunity,
            gap:zone.unserved.longest,lower:a.minObserved,upper:a.maxObserved,observed:a.all.observed,
            active:a.all.coverage,change:sample.shift-sample.match,aggregate:sample.product-sample.match});
    }
    const specific=g.sectors.reduce((a,b)=>a.length>b.length?a:b);
    assert.deepEqual(P.at(y,specific.slice().reverse()),P.at(y,specific));
    const inland=p.reach.details.filter(z=>z.access>=0);
    const partial=p.reach.details.filter(z=>z.access===-1);
    assert.equal(partial.length,ref.intermittentlyDry);
    assert.equal(inland.length,ref.enclosed);
    const rank=q=>q.slice().sort((a,b)=>Math.abs(b.average-b.address)-Math.abs(a.average-a.address));
    const summary={inland:inland.length,inlandLinked:inland.filter(z=>z.reachable>0).length,
        temporary:partial.length,linked:partial.filter(z=>z.reachable>0).length,sites:result.length,
        always:result.filter(z=>z.full).length,bankWithoutRenewal:result.filter(z=>z.bank>0&&!z.renewal).length,
        dryUnobserved:result.filter(z=>!z.valid).length,provenZero:result.filter(z=>z.valid>0&&!z.observed).length,
        allSeasons:result.filter(z=>z.valid===4).length,archipelagos:p.islands.length,
        islandsWithAll:p.islands.filter(z=>z.validSeasons===4).length,changedByShift:result.filter(z=>Math.abs(z.change)>1e-12).length,
        changedByMix:result.filter(z=>Math.abs(z.aggregate)>1e-12).length,otherArea:contrast.length,
        differingContact:contrast.filter(z=>Math.abs(z.address-z.average)>1e-12).length};
    return {summary,highestAreaError:rank(contrast).slice(0,3),partial,inland,lone,result};
}
function test(out,i){
    const x=I.load(out,i);
    const r=P.build(x);
    const errors=negatives(x.c,r.y);
    const item=analysis(x,r);
    const raw=Buffer.from(JSON.stringify(r.payload));
    fs.writeFileSync(join(x.c.v.prepared.directory,r.proof.seed+'-site-profiles.json'),raw);
    console.error(i,errors.length,item.summary);
    return {...r.proof,sha:C.rawHash(raw),errors,...item};
}
function load(out,i){
    const x=I.load(out,i);
    const ref=require('./evidence/site-checks.json').worlds.find(a=>a.i===i);
    const r=P.build(x);
    assert.equal(C.rawHash(x.c.v.w.blob('site-profiles')),ref.sha);
    assert.equal(C.rawHash(Buffer.from(JSON.stringify(r.payload))),ref.sha);
    return {...x,site:r.payload,waterSites:r.y,siteReceipt:ref};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify({exhaustive:graph(),pair:cases(),
        worlds:(args.length?args.map(Number):[5,6,10,11]).map(k=>test(out,k))},null,1));
}
module.exports={load,test,graph,cases,analysis};
