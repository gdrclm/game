'use strict';
// A separate, read-only view over a verified export. Never an input to admission.
const assert=require('node:assert/strict');
const {hash}=require('../atlas4/core.cjs');
const VERSION='phase2-lab-projection-v1';
const MAPPING={
    traversal:{
        traversalPressure:['travelExposure','movementUncertaintyPressure'],
        terrainPenaltyExpectation:['mobilityTerrainPenalty','slopeBurden'],
        routeFragility:['routeStructure','routeReliabilityInverse','accessFragility'],
        routeWindowReliability:['navigationWindowReliability'],
        chokepointTraversalStress:['chokepointPressure','failureImpactPressure','dependencyConcentration'],
        detourBurden:['detourBurden']
    },
    survival:{
        foodReliability:['foodReliabilityInverse','shortageRecurrence'],
        waterReliability:['waterReliabilityInverse','localWaterAccess'],
        shelterReliability:['windShelter'],
        recoveryTempo:['recoveryTempo','stabilizationInterval'],
        exposurePersistence:['climateExposurePressure','peripheralExposure','deficitPersistence'],
        scarcityPressure:['scarcityBaseline','foodStress','waterStress']
    },
    hazard:{
        hazardIntensity:['catastrophePressure','stormBreakRisk','droughtPressure'],
        hazardVolatility:['cadenceIrregularity','stormBurstClustering','calmToStormTransitionSharpness'],
        weatherAggression:['stormBreakRisk','heatPressure','coldPressure','stormCadence'],
        ruptureFrequency:['ruptureFrequency'],
        catastropheRisk:['volcanicInstability','droughtBreakRisk','floodBreakRisk','stormBreakRisk'],
        disruptionCadence:['stormCadence','scarcityCadence','blockedIntervalFrequency']
    },
    relief:{
        safeWindowFrequency:['blockedIntervalFrequency','temporalTrustworthiness'],
        stableZoneLikelihood:['ecologicalStabilityInverse','reliefPersistence'],
        recoveryWindowStrength:['environmentalForgiveness','reliefPersistence'],
        resourcePocketLikelihood:['wateredShelter','fertilitySupportInverse'],
        temporaryCalmLikelihood:['stormCadence','stormBurstClustering'],
        navigableIntervalStrength:['safeRouteIntervalStrength']
    }
};
const INDIRECT=new Set(['safeWindowFrequency','temporaryCalmLikelihood','exposurePersistence','hazardVolatility']);
const IDS={macroRoutes:'routeId',reliefRegions:'reliefRegionId',climateBands:'climateBandId',
    riverBasins:'riverBasinId',chokepoints:'chokepointId',isolatedZones:'zoneId'};
const UNIT='normalized_model_index';
const token=(kind,id)=>kind+':'+id;
function fieldIndex(a,b,clocks){
    if(clocks!==undefined){
        assert.equal(a.marineRouteSurvey?.landWaterSource,'signed-refined-sphere-8');
        assert.equal(clocks.size,a.macroRoutes.length);
        assert.equal(a.marineRouteSurvey.weatherByRoute.length,clocks.size);
    }
    const p=b.pressureFieldPackage,r=b.environmentalRhythmPackage;
    assert.equal(b.validationReport.finalStatus,'pass');
    assert.equal(b.validationReport.sourcePressureFieldPackageId,p.packageId);
    assert.equal(b.validationReport.sourceEnvironmentalRhythmPackageId,r.packageId);
    assert.equal(p.sourceMacroGeographyPackageId,r.sourceMacroGeographyPackageId);
    assert.equal(b.validationReport.sourceMacroGeographyPackageId,r.sourceMacroGeographyPackageId);
    assert.equal(p.recordBindingContextId,r.recordBindingContextId);
    assert(p.recordBindingContextId);
    const raw=new Map();
    for(const [type,key] of Object.entries(IDS)){
        assert(a[type].length);
        for(const row of a[type]){
            const id=row[key];
            assert(typeof id==='string'&&id&&!raw.has(token(type,id)),'unbound or repeated source');
            raw.set(token(type,id),row);
        }
    }
    const fields={},known=new Map();
    const weather=new Map((a.marineRouteSurvey?.weatherByRoute||[]).map(row=>[row.routeId,row]));
    if(clocks)assert.equal(weather.size,clocks.size);
    for(const [owner,pkg] of [['pressure',p],['rhythm',r]]){
        const summaries=b.summaries[owner];
        assert.deepEqual(summaries[owner].summaries,pkg.summaries);
        assert.deepEqual(summaries.recordBoundProfiles,pkg.regionalProfiles,'profile copy');
        const bound=new Map();
        for(const row of pkg.regionalProfiles){
            const address=token(row.recordType,row.recordId);
            assert(!bound.has(address)&&row.sourcePackageId===pkg.packageId&&row.profileId===address,'profile identity');
            bound.set(address,row.profileId);
        }
        for(const [domain,group] of Object.entries(pkg.domains)){
            for(const [key,f] of Object.entries(group)){
                assert(f.fieldId===key&&f.domainId===domain&&f.ownership===owner&&!Object.hasOwn(fields,key),'field ownership');
                const surfaces=Object.keys(f).filter(n=>n.endsWith('Scores'));
                assert.equal(surfaces.length,1);
                const kind=f.sourceRecordType;
                const records=f[surfaces[0]];
                const signalKey=domain==='climate'?key.replace(/Pressure$/,'Signal'):key;
                assert.equal(records.length,a[kind].length,'field coverage');
                const seen=new Set(),values=[],pathTiming=[];
                for(const row of records){
                    const binding=token(kind,row.recordId);
                    const original=raw.get(binding);
                    assert(original&&bound.has(binding)&&!seen.has(binding)&&row.recordType===kind&&row.signalKey===signalKey,
                        key+' record binding');
                    seen.add(binding);
                    assert(Number.isFinite(row.value)&&row.value>=0&&row.value<=1,'field range');
                    assert(row.sourceTruth&&Object.keys(row.sourceTruth).length,'missing source truth');
                    for(const [k,v] of Object.entries(row.sourceTruth)){
                        assert(Number.isFinite(v)&&Number.isFinite(original[k])
                            &&Math.round(original[k]*1e6)/1e6===v,'source truth '+key+'.'+k);
                    }
                    if(domain==='navigation'){
                        const measured=weather.get(row.recordId);
                        if(measured){
                            const {value,...all}=row.pathTiming||{};
                            if(clocks){
                                const {clock,coarse,coarsePath,...context}=all;
                                const expected=clocks.get(row.recordId);
                                assert.deepEqual(context,measured,'route weather source');
                                assert(expected&&Object.hasOwn(expected.scores,key),'unbound lane');
                                assert.deepEqual(clock,expected.clock,'wrong path calendar');
                                assert([coarse,coarsePath].every(v=>Number.isFinite(v)&&v>=0&&v<=1));
                                assert.equal(value,row.value);
                                assert.equal(value,Math.round(expected.scores[key]*1e6)/1e6,'window share');
                            }else assert.deepEqual(all,measured,'route weather source');
                            assert(Number.isFinite(value)&&value>=0&&value<=1,'route timing range');
                            pathTiming.push([binding,structuredClone(row.pathTiming)]);
                        }else assert(!clocks&&!row.pathTiming,'unsupported weather record');
                    }
                    values.push([binding,row.value]);
                }
                fields[key]={owner,signalKey,recordType:kind,units:UNIT,sourcePackageId:pkg.packageId,
                    sourcePath:['domains',domain,key,surfaces[0]],values,
                    ...(domain==='navigation'?{pathTiming}:{})};
            }
        }
        for(const key of raw.keys()){
            assert(bound.has(key),'missing regional profile '+key);
            known.set(key,bound.get(key));
        }
    }
    return {fields,bindings:[...known.values()]};
}

function routeStructure(a,b){
    return {owner:'measured',recordType:'macroRoutes',units:'source_indices',
        sourcePackageId:b.validationReport.sourceMacroGeographyPackageId,sourcePath:['macroRoutes'],
        values:a.macroRoutes.map(({routeId,fragility,redundancy,baseCost})=>{
            assert([fragility,redundancy,baseCost].every(v=>Number.isFinite(v)&&v>=0&&v<=1),'route inputs');
            return [token('macroRoutes',routeId),{fragility,redundancy,baseCost}];
        })};
}

function support(a,b,fields){
    const coverage=a.environmentalCoverage;
    const refuges=coverage.reliefRefuges;
    const physical=(sourcePath,units)=>({owner:'measured',recordType:'reliefRegions',
        sourcePackageId:b.validationReport.sourceMacroGeographyPackageId,sourcePath,units,values:[]});
    const path=['environmentalCoverage','reliefRefuges','regions'];
    fields.windShelter=physical(path,'sheltered_fraction_of_classified_land');
    fields.wateredShelter=physical(path,'watered_sheltered_fraction_of_classified_land');
    fields.localWaterAccess=physical(['environmentalCoverage','localWater','reliefRegions'],'macro_water_access');
    fields.windShelter.coverage=[];
    fields.wateredShelter.patches=[];
    fields.routeStructure=routeStructure(a,b);
    for(const {reliefRegionId:id} of a.reliefRegions){
        const k=token('reliefRegions',id),ref=refuges.regions[id];
        const n=coverage.reliefRegions[id].landCellCount;
        const {classifiedLandCells:land,shelteredLandCells:shade,wateredLandCells:wet}=ref;
        assert([n,land,shade,wet].every(Number.isSafeInteger)&&land<=n&&n>0&&land>=shade&&shade>=wet&&wet>=0,
               'shelter denominator');
        fields.windShelter.coverage.push([k,{total:n,classified:land,sheltered:shade}]);
        fields.wateredShelter.patches.push([k,structuredClone(ref)]);
        fields.windShelter.values.push([k,land?shade/land:null]);
        fields.wateredShelter.values.push([k,land?wet/land:null]);
        const access=coverage.localWater.reliefRegions[id];
        assert.deepEqual(b.reliefWaterAccess[id],access,'water source copy');
        assert.equal(access.landCellCount,n);
        fields.localWaterAccess.values.push([k,structuredClone(access)]);
    }
    return refuges.method;
}

// Vector components remain distinct. Indices of cadence do not count events.
// A physical region, route and basin may all be relevant but have different addresses.
function project(a,b){
    const {fields,bindings}=fieldIndex(a,b);
    const windMethod=support(a,b,fields);
    return assemble(a,b,fields,bindings,windMethod);
}
function assemble(a,b,fields,bindings,windMethod,version=VERSION){
    const layers={},selected=new Set();
    for(const [layer,axes] of Object.entries(MAPPING)){
        layers[layer]={};
        for(const [axis,keys] of Object.entries(axes)){
            const sources=keys.map(key=>{
                assert(Object.hasOwn(fields,key),'missing '+key);
                selected.add(key);
                return {field:key,owner:fields[key].owner};
            });
            layers[layer][axis]={sources,scope:INDIRECT.has(axis)?'partial_evidence':'environmental_components'};
        }
    }
    const p=b.pressureFieldPackage,r=b.environmentalRhythmPackage;
    const channels=Object.fromEntries([...selected].map(key=>[key,fields[key]]));
    const addresses=[...new Set(Object.values(channels).flatMap(f=>f.values.map(([k])=>k)))].sort();
    assert.deepEqual(addresses,[...bindings].sort());
    const recovery=r.summaries.recoverySummary;
    const windows=r.summaries.windowSummary;
    assert(recovery&&windows&&p.summaries.traversalSummary&&p.summaries.survivalSummary);
    return {version,projectionId:version+':'+hash([a,b]),sourcePressureProfileId:p.packageId,
        sourceRhythmProfileId:r.packageId,recordBindingProfileIds:addresses,recordBindingContextId:p.recordBindingContextId,
        sourceProfiles:{pressure:p.regionalProfiles.map(v=>v.profileId),rhythm:r.regionalProfiles.map(v=>v.profileId)},
        ...layers,channels,windMethod,summaries:{pressureSummary:p.summaries.pressureSummary,rhythmSummary:r.summaries.rhythmSummary,
            gameplaySummary:[p.summaries.traversalSummary,p.summaries.survivalSummary,windows,recovery].join(' ')}};
}

function fromVerified(w,expectedHash){
    if(!expectedHash||hash(w)!==expectedHash)throw new Error('unverified export');
    return project(w.phase1.macroGeographyPackage,w.phase2);
}

function checkView(view,w,expectedHash){
    if(hash(view)!==hash(fromVerified(w,expectedHash)))throw new Error('projection deviates from source');
    return true;
}
module.exports={VERSION,MAPPING,fromVerified,checkView,fieldIndex,assemble,routeStructure};
