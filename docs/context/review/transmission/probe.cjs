'use strict';
// Diagnostic process only. Tap the winning scalar BEFORE direction serialization.
// Scale the local load after the radius, threshold and geometry are fixed.
const assert=require('node:assert/strict');
const vm=require('node:vm');
const compile=vm.compileFunction;
let scale=1, values;
vm.compileFunction=(src,args,options)=>{
    if (!options.filename.endsWith('/tectonic-skeleton-generator.js')) return compile(src,args,options);
    const marker='strengthTracker.write(x, y, nextStrength);';
    assert.equal(src.split(marker).length,2);
    const code=src.replace(marker,marker+' tap(x,y,nextStrength);')
        .replace('const nextStrength = clampUnitInterval(strength, 0);',
            'const nextStrength = clampUnitInterval(multiplier()*strength, 0);');
    const script=compile(code,[...args,'tap','multiplier'],options);
    return (...a)=>script(...a,(x,y,z)=>{values[y*256+x]=z;},()=>scale);
};
const {worldgenMacro:m,worldgenPhase0:p}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
vm.compileFunction=compile;
const samples=require('./sample.json');
for(const seed of Object.values(samples).flat()){
    const macroSeed=p.createPhase0OrchestrationAdapter().run(seed).outputs.phase0Bundle.worldSubSeedMap.macroGeographySeed;
    for(const finiteContact of [false,true]){
        const input={macroSeed,worldBounds:{width:256,height:128},finiteContact};
        function run(gain) {
            scale=gain;
            values=new Array(32768).fill(0);
            const fields=m.generateObservedContactTectonicSkeleton(input).outputs.fields;
            const r=fields.ridgeDirectionField;
            const norms=r.xValues.map((x,i)=>Math.hypot(x,r.yValues[i]));
            return {fields,values,norms};
        }
        const full=run(1),half=run(.5);
        assert.deepEqual(full.fields,half.fields);
        assert.deepEqual(half.values,full.values.map(v=>v*.5));
        const active=full.values.filter(v=>v>0);
        const norms=full.norms.filter(v=>v>0);
        assert(active.length===norms.length && active.length>0);
        assert(norms.every(v=>Math.abs(v-1)<2e-6));
        const mean=v=>v.reduce((sum,z)=>sum+z,0)/v.length;
        const i=full.values.indexOf(Math.min(...active));
        console.log(JSON.stringify({seed,finiteContact,active:active.length,min:Math.min(...active),max:Math.max(...active),
            mean:mean(active),norm:mean(norms),below01:active.filter(z=>z<.1).length,
            witness:{i,strength:full.values[i],norm:full.norms[i],pressure:full.fields.platePressureField.values[i]},
            halfStrengthIdenticalPublishedFields:true}));
    }
}
