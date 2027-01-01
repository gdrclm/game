'use strict';
// Counterfactuals at one owner. Source interventions never masquerade as
// geographical input to the validation or selection gates.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const C=require('./carriers.cjs');
const K=require('./recovery_checks.cjs');
const O=require('./recovery_owner.cjs');
const W=require('./wind_binding.cjs');
const H=require('./hazard_owner.cjs');
const V=require('./profile_runs.cjs');
const file='phase2/pressure/index.js';
const source=fs.readFileSync(join(__dirname,'../../../../js/worldgen',file),'utf8');
const env=C.owner(file,'inferCatastropheSignals,createScoreMap,buildVolcanicZoneIndexByReliefRegion');
const names=['stormBreakRisk','volcanicInstability','floodBreakRisk','droughtBreakRisk','catastrophePressure'];
function inspect(wind){
    const systems={worldgenPhase2:{...C.p,__contractFirstStubs:{}}};
    const scope={Game:{systems}};
    const patch=H.patch(wind);
    const text=patch.apply(file,source).replace(/\}\)\(\);\s*$/,'window.inspect=inferCatastropheSignals;})();');
    compileFunction(text,['window',patch.name])(scope,patch.api);
    return scope.inspect;
}
const sample=row=>Object.fromEntries(names.map(k=>[k,row[k]]));
function toy(){
    const region={reliefRegionId:'a',elevationBias:.4,coastalInfluence:.1,adjacentSeaRegionIds:['s']};
    const zone={sourceType:'arc',activityBias:.5,zoneContinuity:.7};
    const context={coverage:{reliefRegions:{a:{climateBandCells:{c:1},riverBasinCells:{d:1}}}},
        seaStormPressure:{s:.5},climateScores:{climateExposurePressure:{c:.5}},
        hydrologyScores:{floodInstability:{d:.55},droughtPressure:{d:.5},waterStress:{d:.5}},
        volcanicZonesByReliefRegion:{a:[zone]}};
    const make=annual=>inspect([['a',{annual}]]);
    const test=make(.5),value=(q=test)=>sample(q(region,context));
    const first=value();
    const arms=[];
    for(const [j,key] of ['wind','activityBias','floodInstability','droughtPressure'].entries()){
        const apply=v=>{
            if(j===0)return value(make(v));
            if(j===1)zone.activityBias=v;
            else context.hydrologyScores[key].d=v;
            return value();
        };
        const down=apply(0),up=apply(1);
        assert(up[names[j]]>first[names[j]]&&down[names[j]]<first[names[j]],key);
        for(const [k,name] of names.slice(0,4).entries())if(j!==k){
            assert.equal(up[name],first[name]);
            assert.equal(down[name],first[name]);
        }
        assert.deepEqual(apply(j===2?.55:.5),first);
        arms.push({key,down,up});
    }
    zone.sourceType='other';
    context.seaStormPressure.s=0;
    assert.deepEqual(value(),first);
    context.volcanicZonesByReliefRegion.a=[];
    assert.equal(value().volcanicInstability,0);
    for(const q of [[],[['a',{annual:NaN}]], [['a',{annual:1.01}]]])assert.throws(()=>value(inspect(q)));
    return {first,arms,negative:3};
}
function recorded(g,domains){
    const v=domains.hydrology;
    return {coverage:g.environmentalCoverage,
        seaStormPressure:Object.fromEntries(g.seaRegions.map(s=>[s.seaRegionId,s.stormPressure])),
        volcanicZonesByReliefRegion:env.buildVolcanicZoneIndexByReliefRegion(g.volcanicZones),
        climateScores:{climateExposurePressure:env.createScoreMap(domains.climate.climateExposurePressure.perBandScores)},
        hydrologyScores:Object.fromEntries(['waterStress','droughtPressure','floodInstability'].map(k=>
            [k,env.createScoreMap(v[k].perBasinScores)]))};
}
function world(out,i){
    const origin=K.load(out,i);
    const {g,x}=origin.bound;
    const wind=W.load(x.c);
    const map=H.project({wind});
    const stamp=require(join(out,'profile-reentry-'+i+'.json'));
    const read=k=>V.read(out,stamp,k,'reentry');
    const {domains}=read('pressureFieldPackage');
    const inputBundle=read('phase2InputBundle');
    const input={inputBundle,phase2InputBundle:inputBundle,phase2RecordBindingLayer:read('phase2RecordBindingLayer')};
    const api=O.install(origin.bound,origin.projection,O.all,[H.patch(map)]).x.p;
    const domain=api.createCatastropheSusceptibilityGenerator({deterministicSeed:x.c.v.w.streams.pressureSeed})
        .run(input).domain;
    const signals=inspect(map);
    const old=env.inferCatastropheSignals;
    const ctx=recorded(g,domains);
    const muted={...ctx,seaStormPressure:Object.fromEntries(Object.keys(ctx.seaStormPressure).map(k=>[k,0]))};
    const calm=inspect([...map.keys()].map(id=>[id,{annual:0}]));
    const movedZones=structuredClone(ctx.volcanicZonesByReliefRegion);
    for(const list of Object.values(movedZones))for(const zone of list)zone.sourceType='arc_hotspot';
    const stats={};
    const count=k=>{stats[k]=(stats[k]??0)+1;};
    const view=(d,j)=>Object.fromEntries(names.map(k=>[k,d[k].perReliefScores[j].value]));
    for(const [j,v] of g.reliefRegions.entries()){
        const id=v.reliefRegionId;
        const w=map.get(id);
        const row=sample(signals(v,ctx));
        const other=sample(calm(v,ctx));
        const previous=sample(old(v,ctx));
        const noSea=sample(old(v,muted));
        assert.deepEqual(previous,view(domains.catastrophe,j));
        assert.deepEqual(row,view(domain,j));
        assert.deepEqual(row,sample(signals(v,muted)));
        assert.deepEqual(row,sample(signals(v,{...ctx,volcanicZonesByReliefRegion:movedZones})));
        if(row.stormBreakRisk!==other.stormBreakRisk)count('windResponse');
        assert.equal(other.stormBreakRisk,0);
        const table=domain.stormBreakRisk.perReliefScores[j];
        assert.equal(table.recordId,id);
        assert.deepEqual(table.upstreamBurdenSnapshot.localLoad,w);
        for(const name of names.slice(1,4)){
            assert.equal(row[name],other[name]);
            if(previous[name]!==noSea[name])count('cross_'+name);
        }
        if(!ctx.volcanicZonesByReliefRegion[id]){
            count('noSource');
            assert.equal(row.volcanicInstability,0);
        }
        if(row.volcanicInstability)count('volcanicActive');
        if(!v.adjacentSeaRegionIds.length&&row.stormBreakRisk)count('inland');
    }
    assert.equal(map.size,g.reliefRegions.length);
    assert(stats.windResponse>0);
    return {seed:stamp.seed,i,mask:wind.ref.sha,n:map.size,stats,
        before:C.hash(domains.catastrophe),after:C.hash(domain),means:Object.fromEntries(names.map(k=>
            [k,[domains.catastrophe[k].summary.mean,domain[k].summary.mean]]))};
}
if(require.main===module){
    const [out,...indices]=process.argv.slice(2);
    console.log(JSON.stringify({toy:toy(),worlds:indices.map(k=>world(out,+k))},null,1));
}
module.exports={toy,world,inspect,recorded};
