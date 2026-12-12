'use strict';
// Standalone diagnostic. Stop in the real relief owner before any water or
// emergence decision. The separate readout below never re-enters the owner.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {join} = require('node:path');
const vm = require('node:vm');
const {createHash} = require('node:crypto');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const archived = require('node:zlib').gunzipSync(fs.readFileSync(join(__dirname,
    '../transmission/interventions.jsonl.gz'))).toString().trim().split('\n').map(s=>JSON.parse(s));
const {atlas,interior} = require('../transmission/sample.json');
const root = process.argv[2];
const config = {};
function replace(source, old, updated) {
    assert.equal(source.split(old).length,2,old);
    return source.replace(old,updated);
}
const compile = vm.compileFunction;
vm.compileFunction = (source,args,options) => {
    if (options.filename.endsWith('/tectonic-skeleton-generator.js')) {
        // Keep the classified graph intact. Gate its outgoing edges to load
        // readers, including the divergent basin and volcanic arc branches.
        const marker='function resolvePlateBoundaryClassification(input = {}, normalizedInput = normalizeInput(input), sourceOutputs = {}) {';
        source=replace(source,marker,marker+`
            if (audit.quiet) {
                if (!input.plateBoundaryClassification) throw Error('Missing contact source');
                return {...input.plateBoundaryClassification, boundaryClassifications:[], boundaryCount:0};
            }`);
        const pipeline='const arcFormationHelper = generateArcFormationHelper({';
        const start=source.indexOf('function createTectonicSkeletonPipeline(');
        source=source.slice(0,start)+replace(source.slice(start),pipeline,
            'if (audit.noBasins) basinSeeds.basinSeeds=[]; '+pipeline);
    } else if (options.filename.endsWith('/relief-elevation-generator.js')) {
        const sample='function readCoarseSeedBias(seed, x, y, worldBounds) {';
        source=replace(source,sample,sample+`
            const channel=audit.names.get(seed>>>0);
            if (!channel) throw Error('Unknown source '+seed);
            if (audit.mute.has(channel)) return .5;`);
        const marker='const percentileBias = 0.5 + ((hashUnit(seed ^ 0x27d4eb2d, width, height) - 0.5) * 0.12);';
        source=replace(source,marker,`
            audit.stop({Y:blendedValues, I:inheritedBlend, X:rawValues,
                Z:macro.depositInheritedHotspotChain(blendedValues,worldBounds,
                    sourceInputs.hotspotVolcanicSeedHelper.hotspotSeeds).elevation,
                M:sourceInputs.baseContinentalMassField.values,
                C:sourceInputs.macroElevationField.values,
                z:sourceInputs.macroElevationField.initialSubmarineElevationValues});
            `+marker);
    } else return compile(source,args,options);
    const script=compile(source,[...args,'audit'],options);
    return (...a)=>script(...a,config);
};
const {worldgenMacro:m,worldgenPhase0:p}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
vm.compileFunction=compile;
m.buildIndependentShoreline=m.selectContinentalShoreline=()=>{throw Error('Downstream shoreline entered');};
const bounds={width:256,height:128};
const aux=['mass','warpX','warpY','mountain','basin','plateau','final'];
function measure(seed) {
    const target=join(root,String(seed));
    fs.mkdirSync(target,{recursive:true});
    const macroSeed=p.createPhase0OrchestrationAdapter().run(seed).outputs.phase0Bundle.worldSubSeedMap.macroGeographySeed;
    const sub=name=>m.deriveMacroSubSeed(macroSeed,'macro.reliefElevation.'+name);
    const sources={z:sub('macroElevationComposite'),mass:sub('baseContinentalMass'),
        warpX:(sub('domainWarping')^0x9e3779b9)>>>0,warpY:(sub('domainWarping')^0x85ebca6b)>>>0,
        mountain:(sub('mountainAmplification')^0x165667b1)>>>0,basin:(sub('basinDepression')^0x41c64e6d)>>>0,
        plateau:(sub('plateauCandidates')^0x27d4eb2d)>>>0,final:(sub('seaLevelApplication')^0x5bd1e995)>>>0};
    config.names=new Map(Object.entries(sources).map(([id,s])=>[s,id]));
    assert.equal(config.names.size,8);
    const base={macroSeed,worldBounds:bounds,independentSeaLevel:true};
    const inventory=m.referenceBasinWaterInventory(macroSeed,.2);
    const states={},checks={},arrays={};
    const save=(id,a)=>{
        assert.equal(a.length,32768);
        assert(a.every(Number.isFinite));
        const bytes=Buffer.from(Float64Array.from(a).buffer);
        arrays[id]=createHash('sha256').update(bytes).digest('hex');
        fs.writeFileSync(join(target,id+'.bin'),bytes);
    };
    const previous=model=>archived.find(r=>r.seed===seed && r.model===model);
    let primary, crust, reference;
    function skeleton(model,quiet=false,noBasins=false){
        Object.assign(config,{quiet,noBasins});
        const input={...base,finiteContact:model!=='default',transmitRidgeLoad:model==='transmission'};
        const tectonicSkeleton=m.generateObservedContactTectonicSkeleton(input);
        const {intermediateOutputs:k,fields:t}=tectonicSkeleton.outputs;
        const plates=k.plateSeedDistribution.plateSeeds;
        const edges=k.plateBoundaryClassification.boundaryClassifications;
        const current=m.buildContinentalCrust(plates,bounds);
        const facts={plates:hash(plates),motion:hash(k.plateMotionVectors),
            contacts:hash(edges.map(({loadSpan,...e})=>e)),material:hash(current.sources)};
        const old=previous(model);
        for(const [key,value] of Object.entries(facts)) assert.equal(value,old.sources[key],key);
        assert.equal(old.inventory,inventory.equivalentDepth);
        if(!primary){
            primary={facts,plates:plates.map(({plateId,plateClass,seedPoint})=>({plateId,plateClass,seedPoint})),
                edges:edges.map(({boundaryId,loadSpan})=>({boundaryId,loadSpan})),spans:hash(edges)};
            crust=current;
            save('q',m.sampleContinentalCrust(crust));
        }
        assert.deepEqual(primary.facts,facts);
        if(input.finiteContact) assert.equal(hash(edges),primary.spans);
        if(quiet) {
            for(const f of [t.upliftField,t.subsidenceField,t.fractureMaskField,t.platePressureField,
                t.ridgeDirectionField]) assert((f.values??f.loadValues??f.xValues).every(x=>x===0));
            assert(t.ridgeDirectionField.yValues.every(x=>x===0));
            assert.equal(t.ridgeDirectionField.ridgeLines.length+k.arcFormationHelper.arcGuides.length+
                k.mountainBeltCandidates.mountainBeltCandidates.length,0);
            if(noBasins) assert.equal(k.basinSeeds.basinSeeds.length,0);
        }
        if(!quiet) {
            save(model+'-direct',t.upliftField.values.map((u,i)=>Number(u>0 || t.subsidenceField.values[i]>0 ||
                t.fractureMaskField.values[i]>0 || t.ridgeDirectionField.xValues[i]!==0 ||
                t.ridgeDirectionField.yValues[i]!==0)));
        }
        if(!quiet && model==='transmission') {
            for(const [key,f] of [['u',t.upliftField],['s',t.subsidenceField],['f',t.fractureMaskField]]) {
                save(key,f.values);
            }
            save('ridge',t.ridgeDirectionField.loadValues);
        }
        return {...input,tectonicSkeleton,continentalCrust:crust};
    }
    function run(id,input,mute=[],model=null){
        config.mute=new Set(mute);
        const stop=Symbol();
        let data;
        config.stop=value=>{data=value; throw stop;};
        try { m.createReliefElevationPipeline(input); }
        catch(error) { if(error!==stop) throw error; }
        assert(data,'missed pre-water observation');
        const {z,M,C,I,X,Y,Z}=data;
        const W=inventory.equivalentDepth;
        const h=m.solveIndependentWaterDatum(Z,W);
        const h0=m.solveIndependentWaterDatum(Y,W);
        const balance=m.measureWaterAccommodation(Z,bounds,h);
        assert(Math.abs(balance.equivalentDepth-W)<1e-12);
        const signed=Z.map(value=>Math.round((value-h)*1e6)/1e6);
        const fields={initial:z,mass:M,composite:C,deformed:X,inheritedBlend:I,responded:Y,preMarine:signed};
        const hashes=Object.fromEntries(Object.entries(fields).map(([k,a])=>[k,hash(a)]));
        if(model) {
            const row=previous(model);
            for(const [k,v] of Object.entries(hashes)) assert.equal(v,row.sources[k],k);
            assert.equal(h,row.stage.entries[0].datum);
            checks[model]=hashes;
        }
        if(id==='111'){
            reference=data;
            save('z',z);
            assert(z.every((v,i)=>v===m.sampleInitialSubmarineBed(sources.z,i%256,i>>8,bounds)));
        }
        if(!mute.includes('z')) assert.deepEqual(z,reference.z);
        else assert(z.every(x=>x===-.5));
        if(id==='011') {
            assert.deepEqual(M,reference.M);
            assert.equal(hashes.responded,previous('transmission').stage.entries.find(e=>e.id==='bed').bedHash);
        }
        if(id==='restore') assert.deepEqual(data,reference);
        if(id==='111'||id==='110'||id==='plane'){
            save(id+'-qEffect',Y.map((v,i)=>v-I[i]));
            const neutral=m.applyCrustReliefResponse(I,X,{...crust,sources:[]},.26);
            const inverse=m.applyCrustReliefResponse(I,X,{...crust,sources:crust.sources.map(s=>({...s,
                material:s.material==='continental'?'oceanic':'continental'}))},.26);
            assert.deepEqual(neutral,I);
            assert(Y.every((v,i)=>Math.abs(v+inverse[i]-2*I[i])<1e-14));
            if(id==='111') assert.equal(hash(I),previous('transmission').stage.entries.find(e=>e.id==='q').bedHash);
            if(id==='plane') assert.deepEqual(Y,I);
        }
        for(const [key,a] of Object.entries({Y,M,Z})) save(id+'-'+key,a);
        states[id]={mute,basins:input.tectonicSkeleton.outputs.intermediateOutputs.basinSeeds.basinSeeds.length,
            h,h0,water:balance.equivalentDepth,hashes};
    }
    const full=skeleton('transmission');
    run('111',full,[],'transmission');
    run('default',skeleton('default'),[],'default');
    run('mainland',skeleton('mainland'),[],'mainland');
    const quiet=skeleton('transmission',true);
    for(const z of [0,1]) for(const others of [0,1]) for(const contacts of [0,1]){
        const id=''+z+others+contacts;
        if(id!=='111') run(id,contacts?full:quiet,[...z?[]:['z'],...others?[]:aux]);
    }
    for(const mode of ['default','mainland']) {
        run(mode+'Quiet',skeleton(mode,true));
        assert.deepEqual(states[mode+'Quiet'],states['110']);
    }
    const bare=skeleton('transmission',true,true);
    run('plane',bare,['z',...aux]);
    run('bedOnly',bare,aux);
    run('background',bare);
    for(const key of aux) run('minus-'+key,full,[key]);
    run('restore',skeleton('transmission'),[],'transmission');
    assert.equal(hash(reference.Y),checks.transmission.responded);
    fs.writeFileSync(join(target,'trace.json'),JSON.stringify({seed,macroSeed,sources,inventory,primary,checks,states,arrays}));
    console.log(seed,Object.keys(states).length,'states, source replay and restoration OK');
}
for(const seed of [...atlas,...interior]) measure(seed);
