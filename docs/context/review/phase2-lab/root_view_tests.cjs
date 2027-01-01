'use strict';
// A direct export and an independently recovered import. No file in this test authorizes itself.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const W=require('./root_wire.cjs');
const P=require('./projection.cjs');
const H=require('./root_projection.cjs');
const E=require('./root_engine.cjs');

const sum=(list,fn)=>list.reduce((s,v)=>s+fn(v),0);

function inspect(v){
    const c=v.channels,addresses=new Set(v.recordBindingProfileIds);
    assert.equal(addresses.size,v.recordBindingProfileIds.length);
    const layers={};
    for(const [name,axes] of Object.entries(P.MAPPING)){
        assert.deepEqual(Object.keys(v[name]),Object.keys(axes));
        layers[name]=Object.keys(axes);
        for(const [axis,sources] of Object.entries(axes)){
            const x=v[name][axis];
            assert.notEqual(x.scope,'partial_evidence');
            for(const field of sources)assert(x.sources.some(v=>v.field===field));
            for(const {field,owner}of x.sources)assert.equal(c[field].owner,owner);
        }
    }
    for(const f of Object.values(c)){
        const ids=f.values.map(v=>v[0]);
        assert.equal(new Set(ids).size,ids.length);
        assert(ids.length&&ids.every(id=>id.startsWith(f.recordType+':')&&addresses.has(id)));
    }
    const a=c.localWaterAccess.values;
    const wet=new Map(c.wateredShelter.values),shade=new Map(c.windShelter.values);
    for(const [id,d]of a){
        assert.equal(d.applicable,d.landCellCount>0);
        if(!d.applicable)assert.equal(d.access,null);
        if(!d.horizonObserved)assert(wet.get(id)===null&&shade.get(id)===null);
        else assert(wet.get(id)<=shade.get(id)&&shade.get(id)<=1);
    }
    const sites={records:a.length,noLand:a.filter(([,u])=>!u.applicable).length,
        noClass:a.filter(([,u])=>u.applicable&&!u.horizonObserved).length};
    for(const k of ['landCellCount','classifiedLandCells','shelteredLandCells','wateredLandCells',
                     'reachableCellCount','sourceTicks','renewedPathTicks','unmeasuredExposure'])
        sites[k]=sum(a,([,v])=>v[k]);
    const r=c.laneWindows.values.map(([,v])=>v);
    const routes={routes:r.length,seasonal:r.filter(v=>v.direct.duration<v.year).length,
        detourTime:r.filter(v=>v.network.duration>v.direct.duration).length,
        affected:r.filter(v=>v.strong.usable.duration<v.direct.duration).length,
        windows:sum(r,v=>v.strong.usable.count),stormWindows:sum(r,v=>v.storm.usable.count),
        unavailable:r.filter(v=>!v.strong.usable.count).length,
        allInScope:r.filter(v=>v.envelope.allInScope.duration===v.direct.duration).length,
        someInScope:r.filter(v=>v.envelope.allInScope.duration>0).length,
        windowsWithinScope:sum(r,v=>v.envelope.belowStrongInScope.count)};
    const h=c.windHistory.values.map(([,v])=>v);
    const wind={records:h.length,cells:sum(h,v=>v.block.cells),
        peakChanges:sum(h,v=>v.block.comparisons),scoped:sum(h,v=>v.block.scoped),
        unscoped:h.filter(v=>v.block.scopedRmsChange===null).length};
    assert.equal(wind.cells,32768);
    for(const name of ['strong','storm']){
        const series=h.map(v=>v[name]);
        const over=sum(series,v=>v.amount);
        assert.equal(over+sum(series,v=>v.below),wind.cells*1440);
        wind[name]={over,inside:sum(series,v=>v.confidence.local)/6,bounded:sum(series,v=>v.bounded),
            active:series.filter(v=>v.amount).length,noObservedSpell:series.filter(v=>v.meanObservedSpan===null).length};
    }
    return {layers,sites,routes,wind};
}

function probes(model,view,stamp,folder,python){
    const {world:w,projection}=model,{phase1:g,phase2:b}=w;
    const {space,nav,context}=E.observations(model);
    const peaks=H.gusts(w,folder,python);
    const rejected=[];
    function fail(name,obj,k,replacement,fn){
        const prev=obj[k];
        assert.notDeepEqual(prev,replacement);
        try{
            obj[k]=replacement;
            assert.throws(fn);
            rejected.push(name);
        }finally{obj[k]=prev;}
    }
    const read=()=>P.fieldIndex(g,b,nav.intervals);
    const q=b.environmentalRhythmPackage.domains;
    const path=q.navigation.navigationWindowReliability.perRouteScores[0].pathTiming;
    fail('missing clock',path,'clock',null,read);
    fail('foreign calendar',path.clock,'calendar','',read);
    fail('missing route',g,'macroRoutes',g.macroRoutes.slice(1),read);
    const wx=()=>H.weather(w,context,peaks);
    const event=q.storms.stormCadence.perBandScores[0].timingContextSnapshot;
    fail('chance for observation',event,'observed',event.expected,wx);
    fail('assumed support',event.support,'outside',-1,wx);
    fail('lost climate band',peaks,'rows',peaks.rows.slice(1),wx);
    const address=Object.values(projection.table).find(x=>x.landCellCount);
    const water=()=>H.support(w,projection,{});
    fail('swapped coverage',address,'landCellCount',0,water);
    const snap=q.recovery.recoveryTempo.perReliefScores.find(x=>x.supportContextSnapshot.localWater);
    fail('rewritten path length',snap.supportContextSnapshot.localWater.sourceAccess,'meanDistance',-1,water);
    fail('absent profile',view.sourceProfiles,'rhythm',view.sourceProfiles.rhythm.slice(1),
        ()=>H.extend(structuredClone(view),space,w,{}));
    fail('unverified source',space.receipt,'derivation','',()=>H.extend(structuredClone(view),space,w,{}));
    const verify=()=>H.verify(H.encode(view).packed,stamp);
    fail('changed route duration',view.channels.laneWindows.values[0][1].strong.usable,'duration',-1,verify);
    fail('changed calm',view.channels.windHistory.values[0][1].strong,'fractionBelow',-1,verify);
    fail('fabricated address',view.recordBindingProfileIds,0,'made-up',verify);
    fail('changed source identity',view.root,'physical','',verify);
    fail('unsupported register',peaks,'flags',[],()=>H.lanes(w,nav,space,peaks));
    const unknown=view.channels.windShelter.values.find(([,value])=>value===null);
    if(unknown)fail('null shelter to number',unknown,1,0,verify);
    else fail('lost shelter',view.channels.windShelter,'values',[],verify);
    assert.equal(C.hash(verify()),stamp.sha256);
    return rejected;
}

function check(out,other,probe,python){
    const stamp=C.read(join(other,'world.json')),before=C.read(join(out,'world.json'));
    assert.deepEqual(stamp,before);
    const model=W.open(out,join(out,W.name),stamp.seed,W.version,stamp);
    const v=H.project(model,out,python);
    const {stamp:receipt,packed}=H.encode(v);
    const after=H.verify(packed,receipt);
    assert.deepEqual(after,v);
    const result={root:stamp.sha256,receipt,...inspect(v)};
    if(probe)result.rejected=probes(model,v,receipt,out,python);
    assert.equal(C.hash(model.world),stamp.sha256);
    return result;
}
if(require.main===module){
    const [out,other,mode,python]=process.argv.slice(2);
    console.log(JSON.stringify(check(out,other,mode==='probe',python||'python'),null,1));
}
module.exports={inspect,check};
