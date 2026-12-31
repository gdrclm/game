'use strict';
const assert=require('node:assert/strict');
const S=require('./recovery_source.cjs');
const C=require('./carriers.cjs');
const O=require('./recovery_owner.cjs');
const {join}=require('node:path');
const ledger=()=>({landCellCount:2});
const mesh={rock:[0,0],body:[0,0]},coverage={reliefRegions:{relief_0:ledger()}};
const zero=()=>[0,0,0,0];
function test(){
    // Same rainfall, different spatial overlap and season. Unique data only in the current probe.
    const make=(a,b)=>({steps:2,cells:[0,1],data:{
        rain:[a,b],thaw:[zero(),zero()],dry:[[2,2,2,2],[2,2,2,2]],paths:[zero(),zero()],
        pathKmTicks:[zero(),zero()],newPaths:[zero(),zero()],locallyBacked:[zero(),zero()]
    }});
    const h={cells:[0,1],rise:[1,-1],classified:[true,true]};
    const steady=[1,1,1,1];
    const project=p=>S.measure(p,mesh,h,coverage);
    const observe=p=>{
        const table=project(p);
        const row=table.relief_0;
        const water=S.describe(row);
        const replenishment=C.p.describeAbsoluteReplenishment(water,C.p.measureReplenishmentReference(table));
        const refuge=C.p.describeReliefRefuge({...coverage,reliefRefuges:{regions:table}},'relief_0');
        return {row,water,replenishment,refuge};
    };
    const x=observe(make(steady,zero())),y=observe(make(zero(),steady));
    assert.deepEqual(x.water,y.water);
    assert.deepEqual(x.replenishment,y.replenishment);
    assert.equal(x.refuge.replenishedShelterSupport,.5);
    assert.equal(y.refuge.replenishedShelterSupport,0);
    const off=observe(make([2,0,2,0],[0,2,0,2]));
    const all=observe(make(steady,steady));
    assert.deepEqual(off.row.gross,all.row.gross);
    assert.equal(off.replenishment.lowSeasonSupport,0);
    assert.equal(all.replenishment.lowSeasonSupport,.5);
    assert.equal(off.row.lowInputPotential,0);
    const frozen=make(zero(),zero());
    const empty=observe(frozen);
    assert.equal(empty.water.seasonalInflowFraction,null);
    assert.equal(empty.refuge.lowSeasonFraction,null);
    assert.equal(empty.water.sourceAccess.meanDistance,null);
    assert.equal(empty.replenishment.ordinarySupport,0);
    frozen.data.thaw[0]=steady;
    assert.deepEqual(observe(frozen),x);
    const remote=make(steady,zero());
    remote.data.paths[1][0]=1;
    remote.data.pathKmTicks[1][0]=4;
    const z=observe(remote);
    assert.equal(z.water.sourceAccess.meanDistance,4);
    assert.deepEqual(z.replenishment,x.replenishment);
    assert.deepEqual(z.refuge,x.refuge);
    const flood=make(steady,zero());
    flood.data.dry[0][2]=0;
    const lake=observe(flood);
    assert.equal(lake.row.inputPotential,.75);
    assert.equal(lake.row.lowInputPotential,0);
    assert.equal(lake.row.ordinaryInput,0);
    assert.equal(lake.row.gross[2],1);
    flood.data.dry[0][2]=1;
    assert.equal(observe(flood).row.unmeasuredExposure,1);
    const repeat=observe(make(steady,zero()));
    assert.deepEqual(repeat,x);
    assert.throws(()=>observe(make([NaN,0,0,0],zero())));
    assert.throws(()=>S.measure(flood,mesh,{...h,cells:[1,0]},coverage));
    assert.throws(()=>S.measure(flood,mesh,h,{reliefRegions:{relief_0:{landCellCount:1}}}));
    return {shared:x.refuge,apart:y.refuge,offset:off.replenishment,inPhase:all.replenishment,
        restored:C.hash(repeat),noInflow:empty.water.seasonalInflowFraction,remote:z.water.sourceAccess,
        missing:3,floodExposure:lake.row.exposed};
}
function load(out,i){
    const bound=require('./strategy_binding.cjs').load(out,i);
    const seal=require('./evidence/recovery-surface.json').worlds.find(v=>v.i===i);
    const projection=S.build(bound,seal);
    return {bound,seal,projection};
}
function reject({bound,seal,projection}){
    const {x}=bound;
    const raw=x.c.v.w.blob('horizon');
    const changed=JSON.parse(raw);
    changed.rise[0]=-changed.rise[0];
    const invalid=Buffer.from(JSON.stringify(changed));
    assert.throws(()=>S.horizon(x,invalid,seal));
    assert.throws(()=>S.horizon(x,raw,{...seal,coordinates:'0'.repeat(64)}));
    const q=structuredClone(projection);
    Object.values(q.table)[0].inputPotential++;
    assert.throws(()=>O.patch(bound,q));
    const patch=O.patch(bound,projection);
    const original=x.p.createPhase2InputBundle({macroGeographyPackage:bound.g});
    const bad=structuredClone(original);
    const row=bad.recordCollections.physical.riverBasins[0];
    row.catchmentScale=1-row.catchmentScale;
    const {pressureSeed,rhythmSeed}=x.c.v.w.streams;
    assert.throws(()=>patch.api.get({inputBundle:bad},rhythmSeed));
    assert.throws(()=>patch.api.get({inputBundle:original,phase2InputBundle:bad},rhythmSeed));
    assert.throws(()=>patch.api.hydrology({inputBundle:bad},pressureSeed));
    assert.throws(()=>patch.api.hydrology({inputBundle:original},pressureSeed^1));
    assert.throws(()=>patch.api.get({inputBundle:original},rhythmSeed^1));
    assert.deepEqual(patch.used,{water:0,hydrology:0});
    const rows=Object.values(projection.table);
    const count=k=>rows.reduce((s,v)=>s+v[k],0);
    return {fields:['relief','coordinates','inflow','basin','root','water','pressure seed','rhythm seed'],
        signature:patch.signature,land:count('landCellCount'),sheltered:count('shelteredLandCells'),
        replenished:count('wateredLandCells'),uncertain:count('unmeasuredExposure'),
        addresses:rows.filter(v=>v.landCellCount>0).length};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify({tests:test(),...(i&&{negative:reject(load(out,+i))})},null,1));
}
module.exports={load,test,reject};
