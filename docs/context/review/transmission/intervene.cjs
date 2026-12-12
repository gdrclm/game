'use strict';
// In-memory single-source interventions. Use the actual owners through the
// independent water solve. These diagnostic states never enter selection.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const vm=require('node:vm');
const compile=vm.compileFunction;
const {createHash}=require('node:crypto');
const hash=a=>createHash('sha256').update(JSON.stringify(a)).digest('hex');
const dir=join(process.argv[2],'raw');
fs.mkdirSync(dir,{recursive:true});
let cut='',hold,winning;
const diag={
    match:name=>cut===name,
    capture:tracker=>{winning=tracker.snapshot();},
    hook(name,obj) {
        if (name==='P' && cut.endsWith('_holdP')) obj.values=hold;
        if (name!==cut) return;
        if(name==='A') obj.arcGuides=[];
        if(name==='B') obj.basinSeeds=[];
        if(name==='P') obj.values=obj.values.map(()=>0);
    }
};
function replace(s,a,b) {
    assert.equal(s.split(a).length,2,a);
    return s.replace(a,b);
}
vm.compileFunction=(src,args,options)=>{
    if(options.filename.endsWith('/tectonic-skeleton-generator.js')){
        for(const [name,id] of [['Uplift','U'],['Subsidence','S'],['Fracture','F']]){
            const a='function getBoundary'+name+'Potential(boundary) {';
            src=replace(src,a,a+" if (diag.match('"+id+"') || diag.match('"+id+"_holdP')) return 0;");
        }
        const start=src.indexOf('function createTectonicSkeletonPipeline(');
        let tail=src.slice(start);
        for(const [name,id,key] of [['arcFormationHelper','B','basinSeeds'],['hotspotVolcanicSeedHelper','A','arcFormationHelper'],['mountainBeltCandidates','P','platePressureField']]){
            const a='const '+name+' = generate';
            tail=replace(tail,a,"diag.hook('"+id+"',"+key+"); "+a);
        }
        src=src.slice(0,start)+tail;
        const emit='return serializeDirectionalField(ridgeArtifacts.directionField, {';
        src=replace(src,emit,'diag.capture(ridgeArtifacts.strengthTracker); '+emit);
        const load='const nextStrength = clampUnitInterval(strength, 0);';
        src=replace(src,load,"const nextStrength = clampUnitInterval(diag.match('half')?strength/2:strength,0);");
        const mag='function readSerializedDirectionalFieldMagnitude(field, point, fallback = 0) {';
        src=replace(src,mag,mag+" if (diag.match('R')) return 0;");
        const potential='const volcanicPotential = clampUnitInterval(futureSignals.volcanicPotential, 0);';
        src=replace(src,potential,"const volcanicPotential = diag.match('V') ? 0 : clampUnitInterval(futureSignals.volcanicPotential, 0);");
        const ridgeTerm='(ridge * componentWeights.ridge)';
        src=replace(src,ridgeTerm,"((diag.match('R_pressure')?0:ridge) * componentWeights.ridge)");
        const release='(subsidence * componentWeights.subsidenceRelease)';
        src=replace(src,release,"((diag.match('release')?0:subsidence) * componentWeights.subsidenceRelease)");
        const basin='(basinRelease * componentWeights.basinRelease)';
        src=replace(src,basin,"((diag.match('release')?0:basinRelease) * componentWeights.basinRelease)");
        const marker='function materializePlatePressureField(field, worldBounds, sourceInputs) {';
        src=replace(src,marker,'macro.inspectPressure = {readBasinSeedInfluenceAtPoint,readArcGuideInfluenceAtPoint}; '+marker);
    } else if(options.filename.endsWith('/relief-elevation-generator.js')){
        const mag='function readSerializedDirectionalFieldMagnitude(field, x, y, fallback = 0) {';
        src=replace(src,mag,mag+" if (diag.match('R')) return 0;");
        const bed='const initialBed = sampleInitialSubmarineBed(seed, x, y, worldBounds);';
        src=replace(src,bed,"const initialBed = diag.match('bed') ? -0.5 : sampleInitialSubmarineBed(seed,x,y,worldBounds);");
        const material='? macro.applyCrustReliefResponse(inheritedBlend, rawValues, crust, componentWeights.rawBlend)';
        src=replace(src,material,"? diag.match('q') ? inheritedBlend : macro.applyCrustReliefResponse(inheritedBlend, rawValues, crust, componentWeights.rawBlend)");
        const mass='function materializeBaseContinentalMassField(field, worldBounds, sourceInputs, seed) {';
        src=replace(src,mass,'macro.inspectRelief={readCoarseSeedBias,smoothUnitGridValues}; '+mass+ `
            for(const [key,name] of [['P_mass','platePressureField'],['U_mass','upliftField']]) {
                if(diag.match(key)) sourceInputs={...sourceInputs,[name]:null};
            }`);
        const stop='const landWaterMaskField = generateLandWaterMaskField({\n            ...sourceInput,';
        const start=src.indexOf('function createReliefElevationPipeline(');
        src=src.slice(0,start)+replace(src.slice(start),stop,`
            return {baseContinentalMassField,macroElevationField,domainWarpedMacroElevationField,
                    mountainAmplificationField,basinDepressionField,plateauCandidateField,seaLevelAppliedElevationField};
            `+stop);
    } else return compile(src,args,options);
    const script=compile(src,[...args,'diag'],options);
    return (...a)=>script(...a,diag);
};
const {worldgenMacro:m,worldgenPhase0:p}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
vm.compileFunction=compile;
const samples=require('./sample.json');
const seeds=process.argv.slice(3).map(Number);
const bounds={width:256,height:128};
const indices=Array.from({length:32768},(_,i)=>i);
const modes=['default','mainland','transmission'];
function run(seed,model){
    const macroSeed=p.createPhase0OrchestrationAdapter().run(seed).outputs.phase0Bundle.worldSubSeedMap.macroGeographySeed;
    const input={macroSeed,worldBounds:bounds,finiteContact:model!=='default',transmitRidgeLoad:model==='transmission',independentSeaLevel:true};
    const target=join(dir,model+'-'+seed);
    fs.mkdirSync(target,{recursive:true});
    const save=(key,values)=>{
        assert(values.length===32768 && values.every(Number.isFinite),key);
        fs.writeFileSync(join(target,key+'.bin'),Buffer.from(Float64Array.from(values).buffer));
    };
    let baseline,ref;
    const interventions=['base','bed','U','S','F','R','A','B','release','P','P_mass','U_mass','U_holdP','S_holdP','F_holdP','R_pressure','V','q','half','restore'];
    const entries=[];
    for(const id of interventions){
        cut=id;
        const repeatTectonics=!['bed','P_mass','U_mass','q'].includes(id);
        const tectonicSkeleton=repeatTectonics?m.generateObservedContactTectonicSkeleton(input):baseline;
        const {fields:t,intermediateOutputs:k}=tectonicSkeleton.outputs;
        const continentalCrust=m.buildContinentalCrust(k.plateSeedDistribution.plateSeeds,bounds);
        const fields=m.createReliefElevationPipeline({...input,continentalCrust,tectonicSkeleton});
        const sea=fields.seaLevelAppliedElevationField, datum=sea.seaLevelModel.waterDatum;
        const {inheritedBlend,deformed,responded}=sea.crustReliefTrace;
        assert(Math.abs(datum.afterVolcanism.equivalentDepth-datum.equivalentDepth)<1e-10);
        const f={initial:fields.macroElevationField.initialSubmarineElevationValues,
            uplift:t.upliftField.values,subsidence:t.subsidenceField.values,fracture:t.fractureMaskField.values,
            pressure:t.platePressureField.values,plain:t.plainLowlandSmoothingField.values,
            mass:fields.baseContinentalMassField.values,composite:fields.macroElevationField.values,
            warp:fields.domainWarpedMacroElevationField.values,mountain:fields.mountainAmplificationField.values,
            basin:fields.basinDepressionField.values,plateau:fields.plateauCandidateField.values,
            deformed,inheritedBlend,responded,volcanic:sea.hotspotUpliftValues,preMarine:sea.relativeElevationValues};
        const ridge=t.ridgeDirectionField;
        if(id==='base'){
            baseline=tectonicSkeleton;
            ref=f;
            hold=t.platePressureField.values;
            for(const [key,arr] of Object.entries(f)) save(key,arr);
            save('load',winning);
            save('unit',indices.map(i=>Math.min(1,Math.hypot(ridge.xValues[i],ridge.yValues[i]))));
            save('q',Array.from(m.sampleContinentalCrust(continentalCrust)));
            const {readBasinSeedInfluenceAtPoint:B,readArcGuideInfluenceAtPoint:A}=m.inspectPressure;
            const sample=fn=>indices.map(i=>fn({x:i%256,y:i>>8}));
            save('arc',sample(pt=>A(k.arcFormationHelper,pt,bounds)));
            save('unload',sample(pt=>B(k.basinSeeds,pt,bounds)));
            const bias=s=>sample(pt=>m.inspectRelief.readCoarseSeedBias(s,pt.x,pt.y,bounds)-.5);
            save('biasMass',bias(fields.baseContinentalMassField.seed));
            save('biasFinal',bias(sea.seed^0x5bd1e995));
        }
        for(const name of ['plateSeedDistribution','plateMotionVectors','plateBoundaryClassification']){
            assert.deepEqual(k[name],baseline.outputs.intermediateOutputs[name]);
        }
        if(id!=='bed') assert.deepEqual(f.initial,ref.initial);
        if(id==='restore'||(id==='half' && model!=='transmission')) assert.deepEqual(f,ref);
        if(id==='half' && model==='transmission') {
            assert.deepEqual(ridge.loadValues,baseline.outputs.fields.ridgeDirectionField.loadValues.map(v=>v/2));
            assert.notDeepEqual(f.pressure,ref.pressure);
        }
        if(id==='q') assert.deepEqual(responded,inheritedBlend);
        if(id==='V') assert.equal(k.arcFormationHelper.arcGuides.length,0);
        if(id.endsWith('_holdP')) assert.deepEqual(f.pressure,ref.pressure);
        const rms=a=>Math.sqrt(a.reduce((s,v)=>s+v*v,0)/a.length);
        const delta=Object.fromEntries(Object.keys(f).map(key=>[key,rms(f[key].map((v,i)=>v-ref[key][i]))]));
        const hashFields=id==='base'?Object.fromEntries(Object.entries(f).map(([k,a])=>[k,hash(a)])):undefined;
        if(!['base','restore'].includes(id)){
            save(id+'-bed',responded);
            save(id+'-signed',f.preMarine);
        }
        entries.push({id,datum:datum.cutoff,inventory:datum.equivalentDepth,delta,hashFields,
            lines:ridge.ridgeLines.length,arcs:k.arcFormationHelper.arcGuides.length,
            basins:k.basinSeeds.basinSeeds.length,belts:k.mountainBeltCandidates.mountainBeltCandidates.length,
            bedHash:hash(responded),signedHash:hash(f.preMarine)});
    }
    fs.writeFileSync(join(target,'trace.json'),JSON.stringify({seed,macroSeed,model,entries}));
    console.log(model,seed);
}
for(const seed of seeds.length?seeds:Object.values(samples).flat()) for(const model of modes)run(seed,model);
