'use strict';
// Counterfactuals on the private decision functions. Only replayed owner observations
// qualify. A probe cannot become a replacement for a signed Phase 1 packet.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const C=require('./carriers.cjs');
const B=require('./strategy_binding.cjs');
const S=require('./profile_space.cjs');
const V=require('./profile_runs.cjs');
const names={
    pressure:['inferClimateSignals','inferTerrainSignals','inferChokepointSignals','inferIsolationSignals',
        'inferTravelSignals','inferFoodSignals','inferEcologySignals','indexMountainSystemsByReliefRegion','createScoreMap'],
    rhythm:['inferSeasonalitySignals','inferPredictabilitySignals','buildRouteIdsByReliefRegion']
};
function inspect(overlays=[]){
    const systems={worldgenPhase2:{...C.p,__contractFirstStubs:{}}};
    const scope={Game:{systems}};
    const table={};
    for(const [k,list] of Object.entries(names)){
        const file='phase2/'+k+'/index.js';
        const filename=join(__dirname,'../../../../js/worldgen',file);
        let text=fs.readFileSync(filename,'utf8');
        for(const patch of overlays)text=patch.apply(file,text);
        const end=/\}\)\(\);\s*$/;
        assert.match(text,end);
        text=text.replace(end,'window.inspection={'+list.join(',')+'};})();');
        compileFunction(text,['window',...overlays.map(a=>a.name)],{filename})(scope,...overlays.map(a=>a.api));
        Object.assign(table,scope.inspection);
    }
    return table;
}
const old=inspect();
const from=(o,f)=>Object.fromEntries(Object.entries(o).map(([k,v])=>[k,f(v,k)]));
const list=f=>f[Object.keys(f).find(k=>/^per\w+Scores$/.test(k))];
const subset=(row,domain)=>from(domain,(v,k)=>{
    const signal=list(v)[0].signalKey??k;
    assert(Number.isFinite(row[signal]),k+' '+signal);
    return row[signal];
});
function different(a,b){
    assert.deepEqual(Object.keys(a),Object.keys(b));
    return Object.entries(a).some(([k,y])=>y!==b[k]);
}
function bind(out,i,mode='hazard'){
    const bound=B.load(out,i);
    const space=S.load(bound);
    const stamp=require(join(out,'profile-'+mode+'-'+i+'.json'));
    const read=k=>V.read(out,stamp,k,mode);
    const u=read('phase2InputBundle');
    const binding=read('phase2RecordBindingLayer');
    const p=read('pressureFieldPackage').domains,r=read('environmentalRhythmPackage').domains;
    assert.equal(stamp.seed,bound.header.seed);
    assert.equal(C.hash(u),C.hash(bound.x.p.createPhase2InputBundle({macroGeographyPackage:bound.g})));
    const g={...u.recordCollections.physical,...u.recordCollections.structural};
    const routes=bound.x.p.bindMacroRouteCarriers(g.macroRoutes,binding);
    const ctx={
        coverage:u.rootSupport.environmentalCoverage,
        routeIdsByReliefRegion:old.buildRouteIdsByReliefRegion(routes),
        isolatedZoneIdsByReliefRegion:C.p.indexIsolationByRelief(g.reliefRegions,g.isolatedZones)
    };
    for(const a of ['climate','hydrology','terrain','isolation','seasonality','navigation','storm','scarcity']){
        const fields=p[a]??r[a]??r[a+'s']??r[a+'Cadence'];
        assert(fields,a+': '+Object.keys(r));
        ctx[a+'Scores']=from(fields,v=>old.createScoreMap(list(v)));
    }
    return {i,bound,stamp,space,u,g,routes,p,r,ctx};
}
function verify(q,owner=old){
    const {g,routes,p,r,ctx}=q,domains={...p,...r};
    const mountains=owner.indexMountainSystemsByReliefRegion(g.mountainSystems);
    const results={};
    function record(key,rows,fn,mutate){
        const d=domains[key];
        const diff=from(d,()=>0);
        let altered=0;
        for(const [j,row] of rows.entries()){
            const v=subset(fn(row),d);
            const ref=from(d,f=>list(f)[j].value);
            assert.deepEqual(v,ref,key+' '+j+' '+JSON.stringify([v,ref]));
            const x=subset(mutate?mutate(row):fn(row),d);
            if(different(x,v))altered++;
            for(const k in v)if(v[k]!==x[k])diff[k]++;
        }
        results[key]={n:rows.length,altered,diff};
    }
    const rename=x=>({...x,bandType:'observed'});
    const f=owner.inferClimateSignals,t=owner.inferTerrainSignals,s=owner.inferSeasonalitySignals;
    const c=owner.inferChokepointSignals,z=owner.inferIsolationSignals;
    record('climate',g.climateBands,f,a=>f(rename(a)));
    record('seasonality',g.climateBands,s,a=>s(rename(a)));
    const links=x=>mountains[x.reliefRegionId]??[];
    record('terrain',g.reliefRegions,a=>t(a,links(a)),a=>t(a,links(a).map(v=>({...v,systemType:'observed'}))));
    record('chokepoints',g.chokepoints,c,a=>c({...a,type:'observed'}));
    record('isolation',g.isolatedZones,z,a=>z({...a,type:'observed'}));
    record('food',g.climateBands,a=>owner.inferFoodSignals(a,ctx));
    record('travel',routes,a=>owner.inferTravelSignals(a,ctx),a=>owner.inferTravelSignals({...a,type:'land'},ctx));
    record('ecology',g.reliefRegions,a=>owner.inferEcologySignals(a,ctx));
    record('predictability',g.climateBands,a=>owner.inferPredictabilitySignals(a,ctx));
    return results;
}
function incidences(q){
    const {g,routes,space,ctx}=q;
    const observed={};
    function compare(name,record,src,target,found){
        const measured=space.rows[src].get(record).filter(x=>x.t===target);
        const a=new Set(found),b=new Set(measured.map(v=>v.id));
        const v=observed[name]??={records:0,nominal:0,actual:0,unrelated:0,missing:0,
            falseSupport:0,distinctWeights:0,without:0,example:null};
        const extra=[...a].filter(k=>!b.has(k));
        v.records++;v.nominal+=a.size;v.actual+=b.size;
        v.unrelated+=extra.length;
        v.missing+=[...b].filter(k=>!a.has(k)).length;
        if(!b.size)v.without++;
        if(!b.size&&a.size)v.falseSupport++;
        if(new Set(measured.map(w=>w.weight)).size>1)v.distinctWeights++;
        if(extra.length&&!v.example)v.example=[record,extra[0]];
    }
    for(const b of g.climateBands){
        const id=b.climateBandId;
        compare('timing',id,'climateBands','macroRoutes',b.reliefRegionIds.flatMap(k=>ctx.routeIdsByReliefRegion[k]??[]));
        compare('food',id,'climateBands','reliefRegions',b.reliefRegionIds);
    }
    for(const t of routes){
        compare('routeLand',t.routeId,'macroRoutes','reliefRegions',t.reliefRegionIds);
        compare('routeWater',t.routeId,'macroRoutes','riverBasins',t.riverBasinIds);
        compare('routeCuts',t.routeId,'macroRoutes','chokepoints',t.chokepointIds);
    }
    for(const b of g.reliefRegions){
        const id=b.reliefRegionId;
        compare('isolation',id,'reliefRegions','isolatedZones',ctx.isolatedZoneIdsByReliefRegion[id]??[]);
        compare('road',id,'reliefRegions','macroRoutes',ctx.routeIdsByReliefRegion[id]??[]);
    }
    return observed;
}
function run(out,i){
    const q=bind(out,i);
    const result={i,seed:q.stamp.seed,auth:q.space.receipt,labels:verify(q),support:incidences(q)};
    console.error(i,result.labels.climate.altered,result.support.timing.unrelated);
    return result;
}
if(require.main===module){
    const [out,...indices]=process.argv.slice(2);
    console.log(JSON.stringify(indices.map(k=>run(out,+k)),null,1));
}
module.exports={bind,verify,inspect,old,incidences,subset,from,list,different,run};
