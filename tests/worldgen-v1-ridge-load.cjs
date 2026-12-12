'use strict';
// Bounded 06-A2 test. No search or large cohort.
const assert = require('node:assert/strict');
const {worldgenMacro:m,worldgenFoundation:f} = require('../js/worldgen/foundation/node.cjs').loadWorldGen();
const versions=f.generationVersions;
assert.equal(f.defaultGenerationVersion,versions.independent);
assert.equal(versions.transmissionExperiment,'worldgen-v1-06a2-ridge-load');
const input={macroSeed:2026,worldBounds:{width:256,height:128},finiteContact:true};
const generate=transmitRidgeLoad=>m.generateObservedContactTectonicSkeleton({...input,transmitRidgeLoad}).outputs;
const before=generate(false), after=generate(true);
assert.deepEqual(generate(true),after);
assert.deepEqual(generate(false),before);
const k=after.intermediateOutputs;
for(const name of ['plateSeedDistribution','plateMotionVectors','plateBoundaryClassification']) {
    assert.deepEqual(k[name],before.intermediateOutputs[name]);
}
for(const name of ['upliftField','subsidenceField','fractureMaskField']) {
    assert.deepEqual(after.fields[name],before.fields[name]);
}
const r=after.fields.ridgeDirectionField;
const {loadModel,loadValues,...direction}=r;
assert.deepEqual(before.fields.ridgeDirectionField,direction);
assert.equal(k.plateContactEvidence.ridgeLoad,m.ridgeLoadModel);
assert.equal(loadModel,m.ridgeLoadModel);
assert.equal(loadValues.length,32768);
// Only six decimal places of line strength are public. The carrier retains
// the unrounded winner, including loads below a millionth at the periphery.
let weak=0;
for(const [i,z] of loadValues.entries()) {
    const expected=Math.max(0,...r.ridgeLines.map(l=>l.ridgeStrength*
        m.finiteContact.finiteContactWeight(l.startPoint,l.endPoint,i%256,i>>8,l.influenceRadius,2)));
    assert(Math.abs(z-expected)<=5.1e-7);
    if(z>0 && z<1e-4) weak++;
    assert.equal(m.readRidgeLoad(r,i),z);
}
assert(weak>0);
assert.notDeepEqual(before.fields.platePressureField.values,after.fields.platePressureField.values);
assert.throws(()=>m.readRidgeLoad({...r,loadValues:[]},1),/Invalid local/);
assert.throws(()=>m.readRidgeLoad({...r,loadModel:'unknown'},0),/Invalid local/);
assert.throws(()=>m.readRidgeLoad({...r,loadValues:loadValues.map((v,i)=>i===1?NaN:v)},1),/Invalid local/);
assert.throws(()=>m.generateObservedContactTectonicSkeleton({...input,finiteContact:false,transmitRidgeLoad:true}),/finite contact/);
console.log('06-A2 load, same sources, overlap, weak edges, replay and invalid data passed.');
