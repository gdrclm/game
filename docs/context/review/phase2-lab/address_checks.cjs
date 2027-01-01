'use strict';
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const P=require('./owner_probe.cjs');
const F=require('./fact_owner.cjs');
const A=require('./address_owner.cjs');
const {subset,from,different}=P;
const view=(owner,name,args,d)=>subset(owner['infer'+name+'Signals'](...args),d);
function toy(){
    const row=(id,weight,unit='km')=>({id,weight,unit});
    const S=a=>A.support(a,'km');
    const real=[row('a',1),row('b',3)];
    const original=S(real);
    assert.equal(original.mean({a:0,b:1}),.75);
    assert.equal(S([row('a',1),row('c',1),row('d',2)]).mean({a:0,c:1,d:1}),.75);
    assert.equal(S(real.slice().reverse()).mean({a:0,b:1}),.75);
    assert.equal(S([]).mean({}),null);
    assert.equal(original.mean({a:0,b:0}),0);
    for(const k of [[row('a',2,'cells')],[row('a',NaN)],[row('a',0)],[...real,real[0]]])assert.throws(()=>S(k));
    for(const v of [{a:1},{a:1,b:NaN},{a:1,b:-1}])assert.throws(()=>original.mean(v));
    return {absent:null,observedZero:0,split:.75,negative:7};
}
const overlays=(b,s)=>[F.patch(b,s),A.patch(b,s)];
function ownerProof(q,after,actual){
    const changes={};
    const renamed='dry_humid_seasonal_land_strong_remote_zone_mountain_coast';
    const {g,space,ctx,p,r,routes}=q;
    const table=actual.api;
    const old=P.old;
    const index=after.indexMountainSystemsByReliefRegion(g.mountainSystems);
    function compare(name,domain,original,args){
        const prev=view(old,name,original,domain),next=view(after,name,original,domain);
        for(const arm of args)assert.deepEqual(next,view(after,name,arm,domain),name);
        const row=changes[name]??={records:0,changed:0,renamed:0};
        row.records++;
        row.renamed+=args.length;
        if(different(next,prev))row.changed++;
        return [prev,next];
    }
    const nav={};
    const events=[];
    function hit(k){nav[k]=(nav[k]??0)+1;}
    for(const a of g.climateBands){
        const id=a.climateBandId;
        const b={...a,bandType:renamed},other={...a,bandType:'observed'};
        compare('Climate',p.climate,[a],[[b],[other]]);
        compare('Seasonality',r.seasonality,[a],[[b],[other]]);
        compare('Food',p.food,[a,ctx],[[other,ctx]]);
        const paths=table.timing(id),d=r.predictability;
        const [,v]=compare('Predictability',d,[a,ctx],[]);
        const f=(owner,x)=>view(owner,'Predictability',[a,x],d);
        const readings=after.inferPredictabilitySignals(a,ctx);
        assert.deepEqual(readings.navigationSupport,paths.proof);
        const linked=new Set(a.reliefRegionIds.flatMap(k=>ctx.routeIdsByReliefRegion[k]??[]));
        const cut=[...linked].filter(k=>!paths.ids.includes(k));
        if(!paths.ids.length){
            hit('unsupported');
            for(const k of A.navigation)assert.equal(readings[k],null);
            assert.deepEqual(f(after,{...ctx,navigationScores:{}}),v);
        }else{
            hit('present');
            for(const k of A.navigation){
                const values=ctx.navigationScores[k];
                const expected=paths.ids.reduce((s,key)=>{
                    const crosses=space.rows.macroRoutes.get(key).find(t=>t.t==='climateBands'&&t.id===id);
                    assert(crosses?.weight>0);
                    return s+values[key]*crosses.weight;
                },0)/paths.proof.total;
                assert(Math.abs(readings[k]-expected)<=5.001e-7);
            }
            if(paths.ids.length===1){
                const ref={...ctx,routeIdsByReliefRegion:{[a.reliefRegionIds[0]]:paths.ids}};
                assert.deepEqual(f(old,ref),v);
                hit('single');
            }
        }
        // Replace unrelated clocks with extremal values at fixed geography.
        const flip=keys=>({...ctx,navigationScores:from(ctx.navigationScores,(d,k)=>({
            ...d,...Object.fromEntries(keys.map(id=>[id,k==='blockedIntervalFrequency'?1:0]))
        }))});
        if(cut.length){
            const stalled=flip(cut);
            const before=f(old,ctx),intervention=f(old,stalled);
            if(different(before,intervention)){
                hit('foreignBefore');
                if(!events.length)events.push({id,route:cut[0],before,intervention,after:v});
            }
            assert.deepEqual(f(after,stalled),v);
        }
        if(paths.ids.length&&different(f(after,flip(paths.ids)),v))hit('own');
        if(paths.ids.some(k=>!linked.has(k)))hit('restored');
    }
    for(const a of g.reliefRegions){
        const ranges=index[a.reliefRegionId]??[];
        const b={...a,reliefType:renamed};
        compare('Terrain',p.terrain,[a,ranges],[[b,ranges.map(t=>({...t,systemType:'other'}))]]);
        compare('Ecology',p.ecology,[a,ctx],[[b,ctx]]);
    }
    for(const a of g.chokepoints)compare('Chokepoint',p.chokepoints,[a],[[{...a,type:'observed'}]]);
    for(const a of g.isolatedZones)compare('Isolation',p.isolation,[a],[[{...a,type:renamed}]]);
    for(const a of routes){
        compare('Travel',p.travel,[a,ctx],[[{...a,type:renamed},ctx],[{...a,through:['a','b','c','d','e','f','g','h']},ctx]]);
        const info=after.inferTravelSignals(a,ctx);
        const {row,land}=space.routes.get(a.routeId);
        const dist=info.pathSupport.distance;
        M.close(row.km,dist.km);
        const use=(score,type,index)=>land.reduce((s,[k,w])=>s+w*score[type+index[k]],0)/(row.km-row.wetKm);
        for(const [k,v] of [['terrainHarshness',use(ctx.terrainScores.terrainHarshness,'relief_',q.bound.x.c.mesh.rock)],
                            ['waterStress',use(ctx.hydrologyScores.waterStress,'drain_',q.bound.x.c.mesh.drainage)]]){
            assert(Math.abs(info[k]-v)<=5.001e-7);
        }
        assert.throws(()=>after.inferTravelSignals({...a,riverBasinIds:['foreign']},ctx));
    }
    assert(nav.foreignBefore&&nav.own&&nav.single&&nav.unsupported);
    assert.throws(()=>after.inferChokepointSignals({chokepointId:'foreign'}));
    assert.throws(()=>after.inferTerrainSignals({reliefRegionId:'foreign'}));
    const a=g.climateBands.find(z=>z.temperatureBias<.5);
    const mutate=x=>({...a,temperatureBias:x});
    assert.notDeepEqual(view(after,'Climate',[mutate(0)],p.climate),view(after,'Climate',[mutate(1)],p.climate));
    assert.notDeepEqual(view(after,'Seasonality',[{...a,seasonalityBias:0}],r.seasonality),
        view(after,'Seasonality',[{...a,seasonalityBias:1}],r.seasonality));
    return {changes,nav,events};
}
function run(out,i){
    const q=P.bind(out,i),[facts,actual]=overlays(q.bound,q.space);
    const src=require('./evidence/owner-source.json').find(r=>r.i===i);
    assert.deepEqual(src.auth,q.space.receipt);
    assert.deepEqual(P.verify(q),src.labels);
    assert.deepEqual(P.incidences(q),src.support);
    const after=P.inspect([facts,actual]);
    const test=ownerProof(q,after,actual);
    console.error(i,test.nav);
    return {seed:q.stamp.seed,i,packet:src.auth.packet,source:src.auth.derivation,...test};
}
if(require.main===module){
    const [out,...indices]=process.argv.slice(2);
    console.log(JSON.stringify({toy:toy(),worlds:indices.map(k=>run(out,+k))},null,1));
}
module.exports={toy,overlays,ownerProof,run};
