'use strict';
// Bound the consequences before shoreline processing. Never export these trial surfaces.
const assert=require('node:assert/strict');
const {api,m,kinematics,facesFor}=require('./operators.cjs');
const {solve}=require('./probe.cjs');
const {hash,sizes,count}=require('./material.cjs');
const earth=require('../earth/ledger.json');
const {coupled,reference}=require('../earth/lab.cjs');
const {ref}=reference('volumeMean');
const zero=Array(count).fill(0);
const stop=Symbol();
const difference=(a,b)=>a.map((v,i)=>v-b[i]);
function summarize(a,b){
    const d=difference(a,b).map(Math.abs);
    return {changed:d.filter(x=>x>1e-10).length,max:Math.max(...d)};
}
function field(macroSeed,base,delivery,quiet,relabel=false){
    const args={worldBounds:sizes,macroSeed,finiteContact:true,transmitRidgeLoad:true,independentSeaLevel:true};
    let out;
    Object.assign(api,{attach:delivery,foundation:base,quiet,label:x=>relabel?'continental':x,motion:v=>v,
        capture:(I,X,share)=>{out={I,X,share};throw stop;}});
    try{
        const skeleton=m.generateObservedContactTectonicSkeleton(args);
        const k=skeleton.outputs.intermediateOutputs;
        assert.equal(hash(k.arcFormationHelper.arcGuides),hash(delivery.arcs));
        assert.equal(hash(k.hotspotVolcanicSeedHelper.hotspotSeeds),hash(delivery.prepared));
        assert.equal(hash(k.basinSeeds.basinSeeds),hash(api.selectBasinSeeds(delivery.eligible,sizes,8,macroSeed).basinSeeds));
        assert.equal(skeleton.outputs.fields.ridgeDirectionField.loadModel,'winning_ridge_load_v1');
        m.createReliefElevationPipeline({...args,tectonicSkeleton:skeleton});
    }catch(error){if(error!==stop)throw error;}
    finally{delete api.attach; delete api.capture; delete api.foundation; api.quiet=false;}
    assert(out);
    return out;
}
function exchange(raw,q,share){
    const sample=m.sampleContinentalCrust;
    try{
        m.sampleContinentalCrust=()=>q;
        const values=m.applyCrustReliefResponse(zero.map(()=>.5),raw,sizes,share).map(x=>x-.5);
        assert(Math.abs(values.reduce((a,b)=>a+b))<1e-10);
        return values;
    }finally{m.sampleContinentalCrust=sample;}
}
function run(input,cells,delivery,other,maps,full,rock){
    const {macroSeed,inventory,columns:src}=input;
    const columns=src.map(([t,rho])=>({thickness:t*earth.H/earth.analogues.volumeMean.HanalogKm,density:rho/earth.mantle[1]}));
    const W=inventory.equivalentDepth;
    const water=(support,w=W)=>coupled({columns,ref,W:w,support});
    const B=water(zero).output.map(c=>c.free);
    assert.equal(hash(B),hash(maps.B));
    const quiet=kinematics(macroSeed,'quiet'),rest={};
    solve(quiet,facesFor(quiet),cells,'unresolved',false,rest);
    const z=field(macroSeed,B,rest,true);
    const a=field(macroSeed,B,delivery,false);
    const swapped=field(macroSeed,B,other,false);
    assert.equal(hash(a),hash(field(macroSeed,B,delivery,false,true)));
    function step(x,hot,upper=false){
        const displacement=difference(x.I,z.I);
        const raw=difference(x.X,z.X).map((u,i)=>B[i]+u);
        const dx=exchange(raw,cells.map(c=>c.core+(upper?c.margin:0)),x.share);
        const pre=B.map((v,i)=>v+(displacement[i]+dx[i]));
        const volcano=m.depositInheritedHotspotChain(pre,sizes,hot);
        const rise=difference(volcano.elevation,pre);
        const response=rise.map((v,i)=>displacement[i]+dx[i]+v);
        const solution=water(response);
        assert(solution.residual<1e-11&&Math.abs(solution.mean-W)<1e-11);
        const signed=solution.output.map(c=>c.surface-solution.level);
        return {response,signed,displacement,rise,stats:{hotspot:volcano.hotspotChain?.sourcePlateId??null,
            response:hash(response),signed:hash(signed),water:solution.mean-W,load:solution.residual,level:solution.level}};
    }
    const base=step(a,delivery.prepared);
    const center=step(a,delivery.center);
    const polarity=step(swapped,other.prepared);
    const column=step(field(macroSeed,B,full,false),full.prepared);
    const crystalline=step(field(macroSeed,B,rock,false),rock.prepared);
    const upper=step(a,delivery.prepared,true);
    assert.equal(hash(base.displacement),hash(center.displacement));
    assert(water(base.response,earth.H/3).level<water(base.response,earth.H/2).level);
    assert.deepEqual(step(a,delivery.prepared).stats,base.stats);
    const effect=t=>({displacement:summarize(t.displacement,base.displacement),
        response:summarize(t.response,base.response),signed:summarize(t.signed,base.signed),
        wetDry:base.signed.filter((v,i)=>(v>0)!==(t.signed[i]>0)).length});
    const alternative={column:column.stats,crystalline:crystalline.stats,
        displacement:summarize(column.displacement,crystalline.displacement),
        response:summarize(column.response,crystalline.response),
        wetDry:column.signed.filter((v,i)=>(v>0)!==(crystalline.signed[i]>0)).length};
    return {stats:{alternative,base:base.stats,center:center.stats,polarity:polarity.stats,upper:upper.stats,
        siteChange:effect(center),polarityChange:effect(polarity),exchangeChange:effect(upper)},
        fields:{B,response:base.response,signed:base.signed,siteDelta:difference(center.response,base.response),
            polarityDelta:difference(polarity.response,base.response),materialDelta:difference(column.response,crystalline.response)}};
}
module.exports={run};
