'use strict';
// A sensitivity test of the registered readers on one exported root. Alternative
// scalars exist only at the inputs of these readers. No new calendar or export.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const W=require('./root_wire.cjs');
const C=require('./carriers.cjs');
const E=require('./root_engine.cjs');
const L=require('./profile_local.cjs');
const A=require('./address_owner.cjs');
const {roundValue:round}=require('./profile_walk.cjs').api;
const map=(v,f)=>Object.fromEntries(Object.entries(v).map(([k,x])=>[k,f(x,k)]));

function run(out,other,file){
    const stamp=C.read(join(other,'world.json'));
    const model=W.open(out,join(out,W.name),stamp.seed,W.version,stamp);
    const d=C.read(file),year=d.unitsPerYear;
    assert.equal(d.root,[W.version,stamp.seed,stamp.sha256].join('/'));
    assert.equal(d.pin,C.rawHash(fs.readFileSync(join(other,'places.json'))));
    assert.deepEqual(d.order,['allOutsideAtOrAbove','observed','allOutsideBelow']);
    const {world}=model;
    const {environmentalRhythmPackage:r,pressureFieldPackage:p}=world.phase2;
    const {navigation,seasonality,storms,scarcity}=r.domains;
    const {bound,control}=E.prepare(model);
    const {x}=bound,{space,input:inputBundle}=control;
    const seed={deterministicSeed:x.c.v.w.streams.rhythmSeed};
    const input={inputBundle,phase2RecordBindingLayer:control.binding};
    const nav=x.p.createNavigationWindowGenerator(seed).run(input);
    const sky=x.p.createStormCadenceInterpreter(seed).run(input);
    assert.equal(C.hash(nav.domain),C.hash(navigation));
    assert.equal(C.hash(sky.domain),C.hash(storms));
    const {timing}=A.tables(space,x.c.price.referenceKm);
    const actual=r.domains.predictability.predictability.perBandScores;
    for(const a of actual){
        const id=a.recordId,q=timing(id);
        assert.deepEqual([...q.ids].sort(),d.bands[id]??[]);
        assert.deepEqual(q.proof,a.timingContextSnapshot.navigationSupport);
        if(!q.ids.length)for(const k of A.navigation)assert.equal(a.timingContextSnapshot[k],null);
    }
    assert.equal(d.unitsPerSlot,world.projection.steps);
    assert.equal(year,d.unitsPerSlot*1440);
    assert.deepEqual(Object.keys(d.lines).sort(),[...space.routes.keys()].sort());
    L.install(x,control.get);
    const predict=x.p.createPredictabilityRuptureAnalyzer(seed);
    const combine=x.p.createEnvironmentalRhythmSynthesis(seed);
    const summarize=x.p.createRhythmSummaryGenerator();
    const [available,closed]=A.navigation;
    function observe(j){
        const changed=new Set();
        const fields=map(navigation,(f,key)=>{
            const perRouteScores=f.perRouteScores.map(rec=>{
                const {direct,strong}=d.lines[rec.recordId];
                assert(direct>0&&direct<=year);
                const value=round(key===closed?1-direct/year:
                    strong[key===available?'duration':'longest'][j]/year);
                assert(value>=0&&value<=1);
                if(value!==rec.value)changed.add(rec.recordId);
                if(j===1||key===closed)assert.equal(value,rec.value);
                // Only values and physical IDs enter the downstream calculations.
                return {recordId:rec.recordId,value};
            });
            const values=perRouteScores.map(s=>s.value);
            const summary={recordCount:values.length,mean:round(values.reduce((a,b)=>a+b,0)/values.length),
                min:Math.min(...values),max:Math.max(...values)};
            if(j===1||key===closed)assert.deepEqual(summary,f.summary);
            return {...f,perRouteScores,summary};
        });
        const before=r.domains.predictability;
        const {domain}=predict.run({...input,seasonalityOutput:{domain:seasonality},
            stormCadenceOutput:sky,scarcityCadenceOutput:{domain:scarcity},navigationWindowOutput:{domain:fields}});
        if(j===1)assert.equal(C.hash(domain),C.hash(before));
        const affected=new Set(actual.filter(a=>timing(a.recordId).ids.some(id=>changed.has(id))).map(a=>a.recordId));
        const counts=map(domain,({perBandScores},k)=>{
            let count=0,max=0;
            const old=before[k].perBandScores;
            for(const [a,rec]of perBandScores.entries()){
                assert.equal(rec.recordId,old[a].recordId);
                const snapshot=rec.timingContextSnapshot,base=old[a].timingContextSnapshot;
                for(const key of [closed,...Object.keys(storms),...Object.keys(seasonality),...Object.keys(scarcity)]){
                    assert.equal(snapshot[key],base[key]);
                }
                if(!affected.has(rec.recordId))assert.deepEqual(rec,old[a]);
                const delta=Math.abs(rec.value-old[a].value);
                count+=Number(delta>0);
                max=Math.max(max,delta);
            }
            return {count,max};
        });
        const domains={...r.domains,navigation:fields,predictability:domain};
        const {synthesized}=combine.run({...input,rhythmDomainLayers:domains});
        const data=summarize.run({phase2RecordBindingLayer:control.binding,
            environmentalRhythmPackage:{...r,domains,synthesized}});
        if(j===1){
            assert.equal(C.hash(synthesized),C.hash(r.synthesized));
            assert.deepEqual(data.rhythm.summaries,r.summaries);
            assert.equal(C.hash(data.recordBoundProfiles),C.hash(r.regionalProfiles));
        }
        const byType={},allowed=new Set();
        for(const [a,rec]of data.recordBoundProfiles.entries()){
            const {profileId,recordType:t,recordId:id}=rec;
            const old=r.regionalProfiles[a];
            assert.equal(old.profileId,profileId);
            const linked=space.rows[t].get(id);
            if(linked.some(u=>(u.t==='macroRoutes'&&changed.has(u.id))||
                    (u.t==='climateBands'&&affected.has(u.id))))allowed.add(profileId);
            if(C.hash(rec)!==C.hash(old)){
                assert(allowed.has(profileId),'changed outside support '+profileId);
                byType[t]=(byType[t]??0)+1;
            }
        }
        return {changedLines:changed.size,means:map(fields,f=>f.summary.mean),
            linkedBands:affected.size,counts,linkedProfiles:allowed.size,changedProfiles:byType,
            synthesis:map(synthesized,s=>s.summary.mean),summaries:data.rhythm.summaries};
    }
    const original=observe(1),uncertain=observe(0),absent=observe(2);
    assert.deepEqual(observe(1),original);
    assert.equal(C.hash(world),stamp.sha256);
    return {root:d.root,trace:C.hash(d),check:{bands:actual.length,profiles:r.regionalProfiles.length,
        linked:Object.keys(d.bands).length,pressure:C.hash(p),sky:C.hash(storms),restored:true},
        observed:original,allOutsideAtOrAbove:uncertain,allOutsideBelow:absent};
}
if(require.main===module)console.log(JSON.stringify(run(...process.argv.slice(2)),null,1));
