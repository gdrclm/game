'use strict';
// Preserve the archived experiment and reprice only the decision at the bank.
// A cached route is usable here only under exact equality of transport inputs.
const assert=require('node:assert/strict');
const {isDeepStrictEqual:same}=require('node:util');
const E=require('./axis_endpoints.cjs');
const R=require('./route_output.cjs');
const S=require('./supply_keys.cjs');
const C=require('./carriers.cjs');
const G=require('./archipelago_owner.cjs');
const I=require('./isolation_owner.cjs');
const V=require('./archipelago_checks.cjs');
const {gate}=require('./route_survey.cjs');
const version='lab-exterior-body-faces-2';
const noScore=({routeEndpointScore,...r})=>r;
const compact=(list,after)=>{
    assert.equal(list.length,after.length);
    const keys=new Set(list.flatMap(Object.keys));
    const delta={};
    for(const k of keys){
        const changed=list.filter((v,j)=>!same(v[k],after[j][k]));
        if(changed.length)delta[k]=changed.length;
    }
    return delta;
};
function binding(x,cores=E.coreInputs(x.c)){
    const c=x.c;
    const t=E.targets(c,cores);
    const {ends}=t;
    const {price,axes}=c;
    assert.deepEqual(t.pool,price.pool);
    assert.deepEqual(t.coast,price.coast);
    assert.deepEqual(ends.map(noScore),axes.terminals.map(noScore),'rebuild priced axes');
    // No change to source address, role, access or physical edge price.
    for(const [k,v] of price.cores.entries()){
        for(const key of ['access','cell','id','token','index','continentId','relief','body','passability','cohesion'])
            assert.equal(cores[k][key],v[key],key);
    }
    const next={...c,price:{...price,cores,ends},axes:{...axes,terminals:ends}};
    const pick=S.selection({c:next});
    assert.deepEqual(pick.main,x.delivery.rows.goals,'rebuild supply search');
    assert.equal(Math.min(...pick.main),x.delivery.rows.withdrawal);
    const b=R.build(next);
    const before=x.b;
    assert.deepEqual(b.details,before.details);
    assert.deepEqual(b.macroRoutes,before.macroRoutes);
    assert.deepEqual(b.outputs.macroRoutes.candidateRoutes,before.outputs.macroRoutes.candidateRoutes);
    assert.deepEqual(b.reuse,before.reuse);
    return {c:next,b,pick};
}

function project(x){
    const {c,b,pick}=binding(x);
    let islandSource;
    const v=I.build({...x,c,b},output=>islandSource=output);
    assert.deepEqual(v.h.links.coverage,x.h.links.coverage);
    assert.deepEqual(v.h.links.evidence,x.h.links.evidence);
    for(const [j,row] of v.isolation.rows.entries()){
        const old=x.isolation.rows[j];
        for(const key of ['nodeId','distanceFromCore','availableSteps','exposureSteps','coreTravelCost',
            'routeCoverageCount','coastalDecayBurden','stormExposure','climateStress','supportingChokepointIds'])
            assert.deepEqual(row[key],old[key]);
    }
    // A site ledger consumed only the zone partition. Prove the exact keys
    // and addresses before retaining that observation with its archival seal.
    assert.deepEqual(v.isolation.mapping,x.isolation.mapping,'rebuild regional site allocation');
    const next=G.build(v);
    assert.deepEqual(next.incidence.routes,x.incidence.routes);
    assert.deepEqual(next.incidence.cuts,x.incidence.cuts);
    assert.deepEqual(next.incidence.groups,x.incidence.groups);
    assert.deepEqual(gate(next).missing,['strategicRegions']);
    const {archipelagoReceipt,isolationReceipt,...base}=next;
    const boundaries=c.u.cores.map((a,j)=>{
        const edge=E.boundary(a,c.mesh.body);
        const old=x.c.price.cores[j],after=c.price.cores[j];
        const diff=after.score-old.score;
        if(!edge.barrier)assert.equal(after.core,old.core);
        return {access:a.access,body:a.body,sector:a.outside,...edge,before:old.core,after:after.core,diff};
    });
    const trace={version,seed:c.u.seed,i:c.u.i,parent:archipelagoReceipt.sha,formerIsolation:isolationReceipt.sha,
        original:c.hashes.prices,routeSource:c.hashes.routes,controls:C.hash(x.delivery.rows.goals),
        corrected:C.hash(c.price.cores),selected:C.hash(c.axes.terminals),routeOutput:C.hash(b.details),
        isolation:C.hash(next.isolation),regions:C.hash(islandSource),archipelago:C.hash(next.archipelago),
        package:C.hash(next.g),membership:same(x.isolation.mapping,next.isolation.mapping),
        cores:compact(x.c.price.cores,c.price.cores),ends:compact(x.c.axes.terminals,c.axes.terminals),
        goals:pick.main,islandBacked:pick.islands.length,
        centers:compact(x.isolation.rows,next.isolation.rows),zones:compact(x.g.isolatedZones,next.g.isolatedZones),
        groups:compact(x.g.archipelagoRegions,next.g.archipelagoRegions),boundaries};
    return {...base,islandSource,edgeReceipt:trace};
}
function load(out,i){
    const x=project(V.load(out,i));
    const ref=require('./evidence/exterior-edges.json').find(t=>t.i===i);
    assert.deepEqual(x.edgeReceipt,ref);
    return x;
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    const traces=(args.length?args.map(Number):[5,6,10,11]).map(k=>{
        const {edgeReceipt:t}=project(V.load(out,k));
        console.error(k,t.cores,t.ends,t.membership,t.centers,t.zones,t.groups);
        return t;
    });
    console.log(JSON.stringify(traces,null,1));
}
module.exports={load,project,binding,compact,version};
