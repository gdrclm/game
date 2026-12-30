'use strict';
// Alone, relative inland support and remoteness do not establish freshwater supply.
const assert=require('node:assert/strict');
const {isDeepStrictEqual:same}=require('node:util');
const I=require('./isolation_checks.cjs');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const P=require('./axis_price.cjs');
const F=require('./isolation_access.cjs');
const W=require('./water_fields.cjs');
const {inferIsolationSignals:signals}=C.owner('phase2/pressure/index.js','inferIsolationSignals');
function examine(x){
    const {g,c,isolation:a,h,delivery:d}=x;
    const w=c.v.w;
    const water=W.interpret(w,w.coverage);
    const basins=C.index(w.support.rows,'id');
    const summaries=C.index(water.decisions,'id');
    const active=C.index(g.isolatedZones,'zoneId');
    const tiny=[];
    for(const z of a.mapping){
        const {cells,ks,id}=z;
        const row=active.get(id);
        assert(row&&cells.length);
        if(cells.length!==1||ks.length!==1||c.u.bodies[c.u.cores[ks[0]].body].area!==1)continue;
        const node=a.rows[ks[0]];
        const code='drain_'+c.mesh.drainage[cells[0]];
        const b=basins.get(code),u=summaries.get(code);
        assert(b&&b.cells===1&&node.nodeId===row.nodeIds[0]);
        const ratio=(n,d)=>d?n/d:null;
        const sole=node.weatherAdjustedIsolation<.58&&node.culturalDriftPotential<.56&&node.lossInCollapseLikelihood<.58;
        const covered=W.total(b.locallyBacked);
        const physical=W.total(b.exchanged);
        const needed=W.total(b.opportunity);
        const unserved=b.dry.filter((n,j)=>n>0&&!b.locallyBacked[j]).length;
        if(sole)assert(node.autonomousSurvivalScore>=.66&&node.distanceFromCore>=.46);
        tiny.push({zone:id,cell:cells[0],sole,potential:node.autonomousSurvivalScore,
            local:ratio(covered,W.total(b.dry)),unserved,renewed:W.total(b.renewed),
            pathways:W.total(b.newPaths),exchanged:physical,opportunity:needed,realized:ratio(physical,needed),
            pressure:u.values});
    }
    const group=rows=>({count:rows.length,weak:rows.filter(x=>x.unserved>0).length,
        none:rows.filter(x=>x.local===0).length,noExchange:rows.filter(x=>x.exchanged===0&&x.opportunity>0).length,
        noOpportunity:rows.filter(x=>x.opportunity===0).length,noRenewal:rows.filter(x=>x.renewed===0).length,
        noReach:rows.filter(x=>x.pathways===0).length,
        missing:rows.filter(x=>x.local===null).length});
    const selected=tiny.filter(x=>x.sole);
    assert.equal(selected.length,x.isolationReceipt.groups.soleTiny);
    const altered=structuredClone(g);
    for(const z of altered.isolatedZones)z.type='remote';
    const structural=x.m.validateMacroRecordCollections(altered);
    const unchanged=['continental_periphery','autonomous_pocket','coastal_periphery'].every(type=>
        g.isolatedZones.every(z=>{
            const {zoneType,...before}=signals(z);
            const {zoneType:label,...after}=signals({...z,type});
            return same(before,after);
        }));
    assert(unchanged);
    return {hydrology:water.ledger,tiny:group(tiny),only:group(selected),rows:tiny,unchanged,
            foreignAccepted:structural.length===0,foreignIssues:structural.slice(0,1)};
}
function dry(c){
    for(let i=0;i<M.N;i++){
        if(c.lanes.fine[i]||c.mesh.body[i]<0)continue;
        for(const j of P.faces(i)){
            if(c.lanes.fine[j]||c.mesh.body[i]!==c.mesh.body[j])continue;
            const shared=F.both(F.live(c,i),F.live(c,j));
            const steps=M.clock(shared,c.cells.ticks).steps;
            if(!steps)continue;
            const a={token:-1-i},b={token:-1-j};
            const km=M.arc(M.box(a.token,c.lanes.fine),M.box(b.token,c.lanes.fine),c.cells.unitsKm);
            const priceDistance=km*.5*(c.price.movement[i]+c.price.movement[j])/c.price.referenceKm;
            const r={tokens:[a.token,b.token],landfall:[],profile:[],km,wetKm:0,
              priceDistance,priceTransition:0,total:priceDistance,steps};
            assert.throws(()=>M.trace(c,r,a,b),assert.AssertionError);
            assert.equal(M.trace(c,r,a,b,null,true).legs.length,0);
            assert.throws(()=>M.trace(c,{...r,priceTransition:.1},a,b,null,true),assert.AssertionError);
            return {i,j,steps,km,priceDistance};
        }
    }
    throw new Error('no tested dry face');
}
function survey(out,i){
    const x=I.load(out,i);
    const test=examine(x);
    const pair=dry(x.c);
    console.error(i,test.tiny,test.only,test.foreignAccepted,pair.i);
    return {i,seed:x.c.u.seed,proof:x.isolationReceipt.sha,pair,...test};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify((args.length?args.map(Number):[5,6,10,11]).map(k=>survey(out,k)),null,1));
}
module.exports={examine,dry};
