'use strict';
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const A=require('./weather_records.cjs');
const P=require('./opportunity.cjs');
const records=require('./evidence/weather-source.json');
const sum=a=>a.reduce((x,y)=>x+y,0);
function stats(x){
    assert(x.length&&x.every(Number.isFinite));
    return {n:x.length,low:Math.min(...x),high:Math.max(...x),mean:sum(x)/x.length};
}
function effects(a,b){
    assert.equal(a.length,b.length);
    const v=a.map((t,i)=>t-b[i]);
    return {...stats(v),absolute:sum(v.map(Math.abs))/v.length,changed:v.filter(t=>t!==0).length};
}
function shoreChange(a,b){
    const fixed=['landingEaseScore','fishingPotentialScore','inlandLinkBonusScore'];
    const r={};
    for(const k of P.keys){
        const q=effects(a.map(v=>v[k]),b.map(v=>v[k]));
        if(fixed.includes(k))assert.equal(q.changed,0,k);
        else r[k]=q;
    }
    return r;
}
function extremes(v,z,plan){
    const low=v.t.storm.slice(),high=low.slice();
    for(const [j,l,h] of v.t.bounds){low[j]=l;high[j]=h;}
    const left=A.linked(v,plan,low),right=A.linked(v,plan,high);
    const sea=effects(right.water.map(r=>r.pressure),left.water.map(r=>r.pressure));
    const shore=shoreChange(left.g.coastalOpportunityMap,right.g.coastalOpportunityMap);
    for(const [j,c] of z.coast.entries()){
        assert(left.coast[j].pressure<=c.pressure+1e-12&&right.coast[j].pressure>=c.pressure-1e-12);
        assert(left.coast[j].burden<=c.burden+1e-12&&right.coast[j].burden>=c.burden-1e-12);
    }
    return {sea,shore,wind:effects(right.coast.map(r=>r.pressure),left.coast.map(r=>r.pressure)),
        wear:effects(right.coast.map(r=>r.burden),left.coast.map(r=>r.burden))};
}
function isolate(v,z,plan){
    const {sea}=v.w.support.mesh;
    const dry=v.t.storm.map((t,i)=>sea[i]<0?0:t);
    const water=v.t.storm.map((t,i)=>sea[i]<0?t:0);
    const fromLand=A.linked(v,plan,dry),fromWater=A.linked(v,plan,water);
    assert.deepEqual(fromWater.fields.stress,z.fields.stress);
    assert.deepEqual(fromWater.fields.decay,z.fields.decay);
    assert.deepEqual(fromLand.water,z.water);
    assert.deepEqual(fromLand.g.seaRegions,z.g.seaRegions);
    for(const [k,t] of z.g.seaRegions.entries()){
        const test=fromWater.g.seaRegions[k];
        assert.equal(test.stormPressure,.3*z.water[k].hazard);
        assert.deepEqual({...test,stormPressure:t.stormPressure},t);
    }
    assert.deepEqual(fromLand.coast.map(r=>r.pressure),z.coast.map(r=>r.pressure));
    assert.deepEqual(fromWater.coast.map(r=>r.burden),z.coast.map(r=>r.burden));
    const x=z.g.coastalOpportunityMap;
    const bank=shoreChange(fromLand.g.coastalOpportunityMap,x);
    const approach=shoreChange(fromWater.g.coastalOpportunityMap,x);
    assert(bank.harborQualityScore.changed>0&&approach.harborQualityScore.changed>0);
    assert(approach.harborQualityScore.low>=0);
    assert(bank.harborQualityScore.low>=0);
    const swapped=A.seas(v.w,plan.slice().reverse(),v.t.storm);
    assert.deepEqual(swapped.records.reverse(),z.g.seaRegions);
    const replay=A.linked(v,plan,v.t.storm,true);
    assert.deepEqual(z,replay);
    return {bank,approach,wet:effects(z.water.map(r=>r.pressure),fromWater.water.map(r=>r.pressure)),
            wear:effects(z.coast.map(r=>r.burden),fromLand.coast.map(r=>r.burden)),replay:C.hash(replay.g)};
}
function rejects(v){
    const bad=[];
    const fail=(k,f)=>{assert.throws(f,undefined,k);bad.push(k);};
    for(const k of Object.keys(A.input(v.q)))fail(k,()=>A.bind(v.q,{...v.t,[k]:null},v.w,v.seal));
    for(const [name,change] of [
        ['load',a=>a.storm[0]=NaN],['mask',a=>a.land[0][0]=a.land[1][0]],['risk',a=>a.bounds.pop()],
        ['duplicate',a=>a.basins.push(a.basins[0])],
        ['frame',a=>a.basins[0].open=!a.basins[0].open],
        ['missingSea',a=>a.basins.pop()],['shape',a=>a.basins[0].samples[0]=NaN],
        ['perimeter',a=>a.basins[0].lengthKm+=1],['gap',a=>a.contacts[0].faces.pop()],
        ['swap',a=>a.contacts[0].faces[0].reverse()],['duplicateBank',a=>a.contacts[0].faces.push(a.contacts[0].faces[0])],
        ['contact',a=>a.contacts[0].id=a.contacts[1].id],['brokenPair',a=>a.contacts[0].faces[0][1]=-1]
    ]){
        const t=structuredClone(v.t);
        change(t);
        fail(name,()=>{A.bind(v.q,t,v.w,v.seal);A.verify({...v,t});});
    }
    return bad;
}
function run(out,q,chain){
    const v=A.supply(out,q,chain);
    const plan=A.verify(v);
    const z=A.linked(v,plan,v.t.storm,true);
    const strict=A.strict(v.w,z.g);
    const sea=z.water.find(r=>r.id==='sea_'+q.profile.main);
    const main=plan.find(b=>b.body.open);
    const ports=z.g.coastalOpportunityMap;
    const statsOf=(rows,k)=>stats(rows.map(v=>v[k]));
    const result={i:q.i,strict,sea:{...sea,km:main.body.lengthKm,cells:main.cells.length},
        hazard:statsOf(z.water,'hazard'),residual:statsOf(z.water,'residual'),pressure:statsOf(z.water,'pressure'),
        geometryError:stats(z.water.map(r=>Math.abs(r.refinement)*.3)),nudge:z.fields.nudge,
        wet:statsOf(z.coast,'pressure'),wear:statsOf(z.coast,'burden'),
        coast:statsOf(ports,'coastalOpportunityScore'),classes:v.clay.biomeEnvelopeClassification.classificationLegend,
        stress:stats(z.fields.stress.filter(t=>t!==null)),support:extremes(v,z,plan)};
    if([0,1,5,6,10,11].includes(q.i)){
        result.isolate=isolate(v,z,plan);
        result.reject=rejects(v);
    }
    const proof=A.store(v,z);
    assert(!result.isolate||result.isolate.replay===proof.records);
    console.error(q.i,q.seed,z.water.length,ports.length,result.strict.issues,sea.pressure,result.support.sea.high);
    return {proof,...result};
}
if(require.main===module){
    const [out,...indices]=process.argv.slice(2);
    console.log(JSON.stringify(records.filter(q=>!indices.length||indices.includes(String(q.i))).map(q=>run(out,q)),null,1));
}
module.exports={run,stats,effects,shoreChange};
