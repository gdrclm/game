'use strict';
// Diagnostic-only pre-water replay. Never a generation version.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const vm=require('node:vm');
const {createHash}=require('node:crypto');
const hashBytes=a=>createHash('sha256').update(a).digest('hex');
const hash=a=>hashBytes(JSON.stringify(a));
const archive=require('../broad/sources.json');
const {atlas,interior}=require('../transmission/sample.json');
const root=process.argv[2], cache=process.argv[3];
const bounds={width:256,height:128};
assert.deepEqual(archive.worlds.map(w=>w.seed),[...atlas,...interior]);
fs.mkdirSync(root,{recursive:true});
const compile=vm.compileFunction;
const probe={
    reverse:false, quiet:false,
    velocity(data) {
        if(this.reverse) for(const row of data.plateMotionVectors) {
            for(const k of ['motionVector','unitVector']) {
                row[k]={x:-row[k].x,y:-row[k].y};
            }
            row.angleTurns=(row.angleTurns+.5)%1;
            row.angleRadians=(row.angleRadians+Math.PI)%(2*Math.PI);
        }
        return data;
    }
};
function patch(src,marker,newText){
    assert.equal(src.split(marker).length,2,marker);
    return src.replace(marker,newText);
}
vm.compileFunction=(src,args,options)=>{
    if(options.filename.endsWith('/tectonic-skeleton-generator.js')){
        const motion='function generatePlateMotionVectors(input = {}) {';
        src=patch(src,motion,motion+' return probe.velocity(original(input)); } function original(input) {');
        // Regenerate just the archived background when its raw data is not available.
        const edges='function resolvePlateBoundaryClassification(input = {}, normalizedInput = normalizeInput(input), sourceOutputs = {}) {';
        src=patch(src,edges,edges+`
            if (probe.quiet) return {...input.plateBoundaryClassification,boundaryClassifications:[],boundaryCount:0};`);
    }else if(options.filename.endsWith('/relief-elevation-generator.js')){
        const stop='const percentileBias = 0.5 + ((hashUnit(seed ^ 0x27d4eb2d, width, height) - 0.5) * 0.12);';
        src=patch(src,stop,`probe.capture(blendedValues,inheritedBlend,rawValues,
            sourceInputs.macroElevationField.initialSubmarineElevationValues); `+stop);
    }else return compile(src,args,options);
    const script=compile(src,[...args,'probe'],options);
    return (...a)=>script(...a,probe);
};
const {worldgenMacro:m,worldgenPhase0:p}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
vm.compileFunction=compile;
m.buildIndependentShoreline=m.selectContinentalShoreline=()=>{throw Error('Downstream shoreline entered');};
const diff=(a,b)=>a.map((v,i)=>v-b[i]);
const norm=a=>Math.sqrt(a.reduce((s,v)=>s+v*v,0)/a.length);
const peak=a=>a.reduce((s,v)=>Math.max(s,Math.abs(v)),0);
function inspect(row){
    const {seed,states,primary,arrays,inventory}=row;
    const macroSeed=p.createPhase0OrchestrationAdapter().run(seed).outputs.phase0Bundle.worldSubSeedMap.macroGeographySeed;
    assert.equal(macroSeed,row.macroSeed);
    assert.deepEqual(m.referenceBasinWaterInventory(macroSeed,.2),inventory);
    const reserved=Object.fromEntries(['domain','thickness'].map(name=>[name,
        m.deriveMacroSubSeed(macroSeed,'macro.inheritedColumn.v1.'+name)]));
    assert.notEqual(reserved.domain,reserved.thickness);
    const statesUsed=[];
    for(const [id,s] of Object.entries(states)){
        assert(Math.abs(s.water-inventory.equivalentDepth)<1e-12);
        for(const f of ['M','Y','Z']) assert.match(arrays[id+'-'+f],/^[a-f0-9]{64}$/);
        assert.equal(s.hashes.initial,states[id].mute.includes('z')?states['000'].hashes.initial:states['111'].hashes.initial);
        statesUsed.push(id);
    }
    assert.equal(statesUsed.length,23);
    const prior=states.plane.Ymean;
    assert(Math.abs(states.plane.Ymin-states.plane.Ymax)<1e-13);
    const inputs={macroSeed,worldBounds:bounds,independentSeaLevel:true,finiteContact:true,transmitRidgeLoad:true};
    function capture(reverse,quiet=false){
        Object.assign(probe,{reverse,quiet});
        const skeleton=m.generateObservedContactTectonicSkeleton(inputs);
        const {intermediateOutputs:k,fields:t}=skeleton.outputs;
        const plates=k.plateSeedDistribution.plateSeeds;
        const edges=k.plateBoundaryClassification.boundaryClassifications;
        assert.deepEqual(edges.map(({boundaryId,loadSpan})=>({boundaryId,loadSpan})),primary.edges);
        assert.equal(t.ridgeDirectionField.loadModel,'winning_ridge_load_v1');
        assert.equal(hash(plates),primary.facts.plates);
        const crust=m.buildContinentalCrust(plates,bounds);
        assert.equal(hash(crust.sources),primary.facts.material);
        assert.equal(hashBytes(Buffer.from(m.sampleContinentalCrust(crust).buffer)),arrays.q);
        let stage;
        const stop=Symbol();
        probe.capture=(Y,I,X,z)=>{ stage={Y,I,X,z};throw stop; };
        try { m.createReliefElevationPipeline({...inputs,tectonicSkeleton:skeleton,continentalCrust:crust}); }
        catch(e){ if(e!==stop)throw e; }
        const {Y,I,X,z}=stage;
        assert.equal(hash(z),states['111'].hashes.initial);
        assert.deepEqual(m.applyCrustReliefResponse(I,X,crust,.26),Y);
        if(!reverse){
            const base=states[quiet?'110':'111'].hashes;
            assert.equal(hash(k.plateMotionVectors),primary.facts.motion);
            assert.equal(hash(edges),primary.spans);
            assert.equal(hash(Y),base.responded);
            assert.equal(hash(I),base.inheritedBlend);
            assert.equal(hash(X),base.deformed);
        }
        return {Y,exchange:diff(Y,I),motion:k.plateMotionVectors.plateMotionVectors,
            motionHash:hash(k.plateMotionVectors),normal:edges.map(e=>e.relativeMotion.normalComponent),
            tangent:edges.map(e=>e.relativeMotion.tangentialComponent)};
    }
    function fromCache(name){
        const buf=fs.readFileSync(join(cache,String(seed),name+'.bin'));
        assert.equal(hashBytes(buf),arrays[name]);
        return Array.from(new Float64Array(buf.buffer,buf.byteOffset,buf.byteLength/8));
    }
    const quiet=cache?{Y:fromCache('110-Y'),exchange:fromCache('110-qEffect')}:capture(false,true);
    const reversedQuiet=capture(true,true);
    assert.deepEqual(reversedQuiet.Y,quiet.Y);
    assert.deepEqual(reversedQuiet.exchange,quiet.exchange);
    const base=capture(false),rev=capture(true),restore=capture(false);
    assert.deepEqual(base,restore);
    assert.notEqual(base.motionHash,rev.motionHash);
    for(const [i,v] of base.motion.entries()){
        const next=rev.motion[i];
        assert.equal(next.magnitude,v.magnitude);
        for(const axis of ['x','y']) assert.equal(next.motionVector[axis],-v.motionVector[axis]);
    }
    for(const key of ['normal','tangent']) {
        assert(base[key].every((v,i)=>Math.abs(v+rev[key][i])<1.01e-6));
    }
    const anomaly=quiet.Y.map(v=>v-prior);
    function account(stage){
        const u=diff(stage.Y,quiet.Y);
        const exchange=diff(stage.exchange,quiet.exchange);
        const inherited=anomaly.map(b=>prior+b);
        const reconstructed=u.map((v,i)=>inherited[i]+v);
        const once=peak(diff(reconstructed,stage.Y));
        const rawIncrement=diff(diff(stage.Y,stage.exchange),diff(quiet.Y,quiet.exchange));
        const budgetError=peak(diff(u,rawIncrement.map((v,i)=>v+exchange[i])));
        assert(budgetError<1e-14);
        const twice=norm(diff(reconstructed.map((v,i)=>v+anomaly[i]),stage.Y));
        assert(once<1e-14 && twice>0 && Math.abs(twice-norm(anomaly))<1e-14);
        const exchangeSum=exchange.reduce((a,b)=>a+b,0);
        assert(Math.abs(exchangeSum)<1e-12 && norm(exchange)>0);
        const level=m.solveIndependentWaterDatum(stage.Y,inventory.equivalentDepth);
        const mean=stage.Y.reduce((s,z)=>s+Math.max(0,level-z),0)/stage.Y.length;
        assert(Math.abs(mean-inventory.equivalentDepth)<1e-12);
        return {motionHash:stage.motionHash,heightHash:hash(stage.Y),incrementHash:hash(u),
            rmsIncrement:norm(u),onceError:once,duplicateErrorRMS:twice,
            exchangeSum,budgetError,exchangeDifferenceRMS:norm(exchange),level,mean};
    }
    const normal=account(base),reversed=account(rev);
    assert.equal(normal.level,states['111'].h0);
    const change=norm(diff(rev.Y,base.Y));
    assert(change>0);
    const series={anomaly,increment:diff(base.Y,quiet.Y),reversed:diff(rev.Y,quiet.Y)};
    const maps={};
    for(const [key,a] of Object.entries(series)){
        const buf=Buffer.from(Float64Array.from(a).buffer);
        fs.writeFileSync(join(root,seed+'-'+key+'.bin'),buf);
        maps[key]=hashBytes(buf);
    }
    return {seed,macroSeed,statesUsed,archiveHash:hash(row),reserved,inventory,reference:prior,
        sources:primary.facts,spans:hash(primary.edges),quietHash:hash(quiet.Y),reversedQuietHash:hash(reversedQuiet.Y),
        equivalentAnomalyRMS:norm(anomaly),normal,reversed,change,restored:true,maps};
}
const rows=archive.worlds.map(inspect);
console.log(JSON.stringify({version:'column-balance-lab-v1',basis:archive.program,
    archiveStates:rows.reduce((s,r)=>s+r.statesUsed.length,0),rows},null,2));
