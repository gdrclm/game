'use strict';
// Isolated bridge to the actual archived inputs, movement and water operator.
// No registration or production source edits.
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const fs=require('node:fs');
const vm=require('node:vm');
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const earth=require('../earth/ledger.json');
const prior=require('../earth/results.json');
const motion=require('../columns/motion.json');
const [mode,folder]=process.argv.slice(2);
assert.equal(prior.rows.length,6);
assert.equal(prior.rows.flatMap(r=>Object.values(r.scenarios)).length,36);
const G=earth.oceanKm3/(4*Math.PI*earth.radiusKm**2);
const Hstar=G/(1-2*Math.log(4/3));
const probe={reverse:mode==='reverse',change(data){
    if(this.reverse) for(const row of data.plateMotionVectors){
        for(const k of ['motionVector','unitVector'])row[k]={x:-row[k].x,y:-row[k].y};
        row.angleTurns=(row.angleTurns+.5)%1;
        row.angleRadians=(row.angleRadians+Math.PI)%(2*Math.PI);
    }
    return data;
}};
const compile=vm.compileFunction;
vm.compileFunction=(src,args,options)=>{
    if(!options.filename.endsWith('/tectonic-skeleton-generator.js')) return compile(src,args,options);
    const marker='function generatePlateMotionVectors(input = {}) {';
    assert.equal(src.split(marker).length,2);
    const js=src.replace(marker,marker+' return probe.change(original(input)); } function original(input) {');
    const script=compile(js,[...args,'probe'],options);
    return (...a)=>script(...a,probe);
};
const {worldgenMacro:m,worldgenPhase0:p}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
vm.compileFunction=compile;
const {domains,reference,coupled}=require('../earth/lab.cjs');
const {ref}=reference('volumeMean');
assert(Math.abs(ref.thickness-earth.H*earth.T0/Hstar)<1e-14);
assert.equal(ref.water,earth.beta);
const stop=()=>{throw new Error('Production geography outside the lab');};
m.createReliefElevationPipeline=m.buildIndependentShoreline=m.selectContinentalShoreline=stop;
function source(row){
    const {seed,macroSeed}=row;
    const bundle=p.createPhase0OrchestrationAdapter().run(seed).outputs.phase0Bundle;
    assert.equal(bundle.worldSubSeedMap.macroGeographySeed,macroSeed);
    const sk=m.generateObservedContactTectonicSkeleton({macroSeed,worldBounds:{width:256,height:128},
        independentSeaLevel:true,finiteContact:true,transmitRidgeLoad:true}).outputs;
    const k=sk.intermediateOutputs;
    const old=motion.rows.find(r=>r.seed===seed);
    assert.equal(hash(k.plateSeedDistribution.plateSeeds),old.sources.plates);
    assert.equal(hash(k.plateMotionVectors),old[probe.reverse?'reversed':'normal'].motionHash);
    assert.equal(sk.fields.ridgeDirectionField.loadModel,'winning_ridge_load_v1');
    const inventory=m.referenceBasinWaterInventory(macroSeed,earth.H);
    assert.deepEqual(inventory,old.inventory);
    assert.equal(row.W,inventory.equivalentDepth);
    const key=m.deriveMacroSubSeed(macroSeed,'macro.inheritedBodies.labV1');
    const grid=domains({macroSeed,width:16,height:12});
    assert.equal(hash(grid),row.gridHash);
    return {seed,macroSeed,key,inventory,grid,velocity:hash(k.plateMotionVectors),
        edges:hash(k.plateBoundaryClassification.boundaryClassifications)};
}
function wet(row){
    const {seed,macroSeed,W}=row;
    const input=JSON.parse(fs.readFileSync(folder+'/'+seed+'.json','utf8'));
    const output={};
    const stored=m.referenceBasinWaterInventory(macroSeed,earth.H);
    assert.equal(W,stored.equivalentDepth);
    for(const [name,profiles] of Object.entries(input)){
        const columns=profiles.map(([T,rho])=>({thickness:T*earth.H/Hstar,density:rho/earth.mantle[1]}));
        const locked=hash(columns);
        const run=inventory=>{
            const args={ref,columns,W:inventory,support:columns.map(()=>0)};
            const a=coupled(args);
            const mean=a.output.reduce((s,c)=>s+Math.max(0,a.level-c.surface),0)/columns.length;
            assert(Math.abs(mean-inventory)<1e-11);
            assert(a.residual<1e-11);
            assert.equal(hash(columns),locked);
            return {h:a.level,load:a.residual,water:mean-inventory,field:hash(a.output)};
        };
        const before=run(W);
        const low=run(earth.H/3),high=run(earth.H/2);
        assert(low.h<before.h && before.h<high.h);
        assert.deepEqual(run(W),before);
        output[name]={...before,lowH:low.h,highH:high.h,input:locked};
    }
    return {seed,output};
}
assert(['forward','reverse','water'].includes(mode));
console.log(JSON.stringify(prior.rows.map(mode==='water'?wet:source)));
