'use strict';
// A dependent view of a verified sphere. Never changes the root or authorizes admission.
const assert=require('node:assert/strict');
const {join}=require('node:path');
const fs=require('node:fs');
const z=require('node:zlib');
const {execFileSync}=require('node:child_process');
const C=require('./carriers.cjs');
const P=require('./projection.cjs');
const E=require('./root_engine.cjs');
const S=require('./profile_space.cjs');
const Q=require('./recovery_source.cjs');
const T=require('./storm_owner.cjs');
const N=require('./root_windows.cjs');
const version='lab-sphere-gameplay-projection-1';
const count=v=>Number.isSafeInteger(v)&&v>=0;
const key=(t,id)=>t+':'+id;

function physical(w,type,sourcePath,units){
    return {owner:'measured',recordType:type,sourcePackageId:w.phase2.validationReport.sourceMacroGeographyPackageId,
        sourcePath,units,values:[]};
}

function support(w,projection,fields){
    const g=w.phase1,b=w.phase2,{proof,table}=projection;
    assert.deepEqual(proof,w.projection);
    assert.equal(proof.exposure,C.hash(table));
    assert.equal(proof.geometry,w.packet);
    assert.equal(proof.version,Q.version);
    assert.equal(Object.keys(table).length,g.reliefRegions.length);
    assert.deepEqual(projection.hydrology,b.pressureFieldPackage.domains.hydrology);
    const kind='reliefRegions';
    const local=units=>physical(w,kind,['projection','exposure'],units);
    fields.windShelter=local('sheltered_fraction_of_classified_year_round_land');
    fields.wateredShelter=local('sheltered_fraction_with_input_in_every_quarter_of_classified_year_round_land');
    fields.localWaterAccess={...local(proof.units),stepSeconds:proof.stepSeconds,areaM2:proof.areaM2,
        stepsPerQuarter:proof.steps,site:proof.site,horizon:proof.relief,reference:proof.reference};
    fields.routeStructure=P.routeStructure(g,b);
    const measured=b.environmentalRhythmPackage.domains.recovery.recoveryTempo;
    const records=C.index(measured.perReliefScores,'recordId');
    for(const {reliefRegionId:id} of g.reliefRegions){
        const address=key(kind,id),row=table[id],snapshot=records.get(id).supportContextSnapshot;
        const {landCellCount:n,classifiedLandCells:land,shelteredLandCells:shade,wateredLandCells:wet}=row;
        assert([n,land,shade,wet].every(count)&&wet<=shade&&shade<=land&&land<=n);
        assert.equal(n,snapshot.landCellCount);
        const description=Q.describe(row),actual=snapshot.localWater;
        if(description){
            for(const [k,v]of Object.entries(description))assert.deepEqual(actual[k],v,'inconsistent supply '+id+'.'+k);
        }else assert.equal(actual,undefined);
        fields.windShelter.values.push([address,land?shade/land:null]);
        fields.wateredShelter.values.push([address,land?wet/land:null]);
        fields.localWaterAccess.values.push([address,{...row,access:description??null,
            applicable:n>0,horizonObserved:land>0}]);
    }
}

function gusts(w,out,python){
    // Decode the two versioned arrays in the producing environment, rechecking their sealed bytes.
    const stem='coupled-2-16-1-ticks/bound/'+w.seed+'-';
    const args=['conditional-series','grid'].flatMap(k=>{
        const file=stem+k+'.npz',digest=w.physical.files[file];
        assert.match(digest,/^[0-9a-f]{64}$/);
        return [join(out,file),digest];
    });
    const data=execFileSync(python,[join(__dirname,'root_gusts.py'),...args],{maxBuffer:16*1024*1024});
    return {series:args[1],mask:args[3],...JSON.parse(data)};
}

function shifts(m){
    const [cells,off,pairs,delta,delta2,local2]=m;
    const total=35*cells;
    assert(m.length===6&&m.every(count)&&cells>0&&off<=36*cells&&pairs<=total);
    assert(pairs>=total-2*off&&pairs<=total-Math.max(0,off-cells));
    assert(local2<=delta2&&(pairs||!local2)&&delta**2<=total*delta2);
    return {cells,off,comparisons:total,scoped:pairs,absoluteBins:delta,squaredBins:delta2,
        scopedSquaredBins:local2,rmsChange:Math.sqrt(delta2/total)/10,
        scopedRmsChange:pairs?Math.sqrt(local2/pairs)/10:null};
}
function weather(w,context,peaks){
    const type='climateBands',r=w.phase2.environmentalRhythmPackage;
    const history=physical(w,type,['physical','files'],{wind:'m/s',time:'6h slots',blocks:'40 consecutive slots',
        risk:'empirical cell-time exposure for one realized year'});
    history.series=peaks.series;
    history.mask=peaks.mask;
    history.binWidth=0.1;
    history.onsets=context.ref.sha;
    history.confidence='outside means a conditioning variable fell outside the fitted envelope';
    const meter=new Map(peaks.rows.map(([id,...x])=>['band_'+id,shifts(x)]));
    assert.equal(peaks.rows.length,meter.size);
    assert.equal(meter.size,context.entries.size);
    const ownership=T.fields.map(name=>[name,C.index(r.domains.storms[name].perBandScores,'recordId')]);
    for(const [id,value] of context.entries){
        const {observed,support,expected,scores}=value;
        const prior=Object.fromEntries(context.ref.keys.map((k,j)=>[k,expected[j]]));
        for(const [k,index]of ownership){
            const rec=index.get(id);
            assert.equal(rec.value,Math.round(scores[k]*1e6)/1e6);
            assert.deepEqual(rec.timingContextSnapshot,{observed,source:history.onsets,support,expected:prior});
        }
        const data=context.wind.readings.climate.get(id);
        const block=meter.get(id);
        assert.equal(block.cells,data.cells);
        assert.equal(block.off,data.off);
        const [strong,storm]=data.signals.slice(2).map((signal,j)=>{
            const {amount,rise,left,right,peak}=signal;
            const possible=data.cells*1440;
            const below=possible-amount,ends=rise+left-right;
            const spells=rise+left;
            const supported=data.trust[j];
            // Within one cell each event after its first leaves one bounded lull.
            const bounded=spells-peak;
            assert(count(bounded)&&ends>=bounded);
            assert.equal(supported.hours,6*amount);
            const scoped=possible-40*data.off;
            assert(supported.local/6<=scoped&&supported.outside/6<=possible-scoped);
            return {level:j?24.5:17.2,slots:possible,amount,rise,left,right,occupiedCells:peak,spells,ends,
                bounded,meanObservedSpan:spells?amount/spells:null,below,fractionBelow:below/possible,
                fractionBelowScoped:scoped?(scoped-supported.local/6)/scoped:null,confidence:supported};
        });
        assert.equal(storm.amount*6,observed.hours);
        assert.deepEqual(storm.confidence,support);
        history.values.push([key(type,id),{block,strong,storm,observed,conditionalExpectation:prior}]);
    }
    return history;
}

function coverage(ledger,sea,flags){
    assert(sea.length>0&&flags.length===32768);
    const outsideKm=Array(36).fill(0);
    for(const [cell,distance] of sea){
        const bits=flags[cell];
        assert(count(bits)&&bits<2**36&&Number.isFinite(distance)&&distance>0);
        for(let k=0;k<36;k++)if(Math.floor(bits/2**k)%2)outsideKm[k]+=distance;
    }
    const width=ledger.year/36;
    const uncertain=N.intervals(outsideKm.flatMap((m,k)=>m>0?[[k*width,(k+1)*width]]:[]),ledger.year);
    const scoped=x=>N.except(x,uncertain,ledger.year);
    return {outsideKm,blockLength:width,allInScope:scoped(ledger.direct),
        belowStrongInScope:scoped(ledger.strong.usable),belowStormInScope:scoped(ledger.storm.usable)};
}

function lanes(w,nav,space,peaks){
    const lanes=physical(w,'macroRoutes',['physical','files'],{wind:'m/s',time:'integer counts divided by year'});
    lanes.series=peaks.series;
    const {ticks,slots}=nav.ref;
    assert.equal(ticks,w.projection.steps*4);
    assert.equal(slots,1440);
    for(const {routeId:id} of w.phase1.macroRoutes){
        const {clock}=nav.intervals.get(id);
        const ledger=N.ledger(clock,ticks,slots);
        assert.equal(ledger.source,nav.ref.sha);
        assert.equal(ledger.calendar,nav.ref.calendar);
        const envelope=coverage(ledger,space.routes.get(id).sea,peaks.flags);
        lanes.values.push([key('macroRoutes',id),{...ledger,envelope}]);
    }
    return lanes;
}

function extend(view,space,w,channels){
    // Include all actual profiles, even when a secondary address owns no primary scalar.
    assert.deepEqual(w.profiles,space.receipt);
    const names=Object.entries(S.idKeys).flatMap(([kind,id])=>w.phase1[kind].map(row=>{
        assert(space.rows[kind].has(row[id]));
        return key(kind,row[id]);
    })).sort();
    assert.equal(names.length,w.profiles.total);
    assert.equal(new Set(names).size,names.length);
    for(const ids of Object.values(view.sourceProfiles))assert.deepEqual([...ids].sort(),names);
    view.directProfileIds=view.recordBindingProfileIds;
    view.recordBindingProfileIds=names;
    view.footprints=w.profiles;
    Object.assign(view.channels,channels);
    for(const [layer,axis,scope,signals]of [
        ['survival','exposurePersistence','wind_spells_by_lane_and_cell',['laneWindows','windHistory']],
        ['hazard','hazardVolatility','changes_of_local_ten_day_peak_wind_and_recorded_onsets',['windHistory']],
        ['relief','safeWindowFrequency','same_lane_open_without_strong_wind_only',['laneWindows']],
        ['relief','temporaryCalmLikelihood','empirical_time_below_gale_not_general_safety',['windHistory','laneWindows']],
        ['relief','navigableIntervalStrength','same_lane_intervals',['laneWindows']],
        ['traversal','routeWindowReliability','same_lane_and_network_separately',['laneWindows']],
        ['relief','recoveryWindowStrength','local_input_in_exposed_quarters',['localWaterAccess']],
        ['relief','resourcePocketLikelihood','sheltered_land_with_local_input',['localWaterAccess']]
    ]){
        const x=view[layer][axis];
        x.scope=scope;
        for(const field of signals)x.sources.push({field,owner:view.channels[field].owner});
    }
    return view;
}

function build(model,peaks,scope=E.observations(model)){
    const {world:w,projection}=model;
    const {space,nav,context}=scope;
    const {fields,bindings}=P.fieldIndex(w.phase1,w.phase2,nav.intervals);
    support(w,projection,fields);
    const view=P.assemble(w.phase1,w.phase2,fields,bindings,'sphere_incoming_face_final_relief',version);
    const extras={laneWindows:lanes(w,nav,space,peaks),windHistory:weather(w,context,peaks)};
    extend(view,space,w,extras);
    view.root={seed:w.seed,algorithm:w.algorithm,packet:w.packet,physical:C.hash(w.physical)};
    view.projectionId=version+':'+C.hash([view.root,view.projectionId]);
    return structuredClone(view);
}

function project(model,out,python='python'){
    return build(model,gusts(model.world,out,python));
}

function encode(view){
    const raw=Buffer.from(JSON.stringify(view)),packed=z.gzipSync(raw);
    const stamp={version,id:view.projectionId,root:view.root,sha256:C.rawHash(raw),stored:packed.length,
        bytes:raw.length,addresses:view.recordBindingProfileIds.length,direct:view.directProfileIds.length,
        channels:Object.keys(view.channels).length};
    return {packed,stamp};
}

function verify(raw,known){
    assert.equal(known?.version,version);
    assert(Number.isSafeInteger(known.bytes)&&known.bytes>0);
    const restored=z.gunzipSync(raw,{maxOutputLength:known.bytes});
    assert.equal(restored.length,known.bytes);
    assert.equal(C.rawHash(restored),known.sha256,'projection differs from trusted view');
    const view=JSON.parse(restored);
    assert.equal(view.version,known.version);
    assert.equal(view.projectionId,known.id);
    assert.deepEqual(view.root,known.root);
    return view;
}

function write(model,out,python,root){
    const admission=require('./root_admission.cjs').survey(model.bound,C.read(join(out,'geography.json')));
    assert.deepEqual(admission,C.read(join(out,'admission.json')));
    assert.equal(admission.eligible,true,'geography not admitted');
    assert.deepEqual(C.read(join(out,'assessment.json')),{phase:'phase2',strictExport:true,eligible:true,status:'accepted'});
    const scope=E.observations(model);
    const view=build(model,gusts(model.world,out,python),scope);
    const {packed,stamp}=encode(view);
    fs.writeFileSync(join(out,'view.json.gz'),packed,{flag:'wx'});
    verify(fs.readFileSync(join(out,'view.json.gz')),stamp);
    const places=require('./root_places.cjs').write(model,view,scope.space,root,stamp,out);
    return {view:stamp,places};
}
module.exports={version,project,build,weather,gusts,shifts,support,lanes,coverage,extend,encode,verify,write};
