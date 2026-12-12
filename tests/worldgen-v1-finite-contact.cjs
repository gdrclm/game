'use strict';

const assert = require('node:assert/strict');
const { worldgenMacro: macro, worldgenFoundation: f } = require('../js/worldgen/foundation/node.cjs').loadWorldGen();
const { projectContact, finiteContactWeight: weight } = macro.finiteContact;
const near = (x,y) => assert(Math.abs(x-y) < 1e-8, [x,y].join(' != '));
const line = { plateIds:['a','b'], seedPoints:{ a:{x:1,y:2}, b:{x:8,y:2} } };
const faces = Array.from({length:5}, (_,y)=>({x:4.5,y,vertical:true}));
assert.deepEqual(projectContact(line,faces), [{x:4.5,y:-0.5},{x:4.5,y:4.5}]);
assert.throws(()=>projectContact(line,[]));
const a={x:0,y:0}, b={x:20,y:0};
for (const p of [1,2]) {
    near(weight(a,b,10,0,4,p),1);
    near(weight(a,b,0,0,4,p),0.5);
    near(weight(a,b,10,4,4,p),0);
    near(weight(a,b,24,0,4,p),0);
    assert(weight(a,{x:1,y:0},0,0,4,p)<0.5);
    // Compare closed form against direct load integration and a rotated source.
    for (const [x,y] of [[-1,2],[9,1],[19,0.5],[21,1]]) {
        const value = weight(a,b,x,y,4,p);
        let sum = 0;
        const step = 1/2048;
        for (let t=step/2;t<20;t+=step) sum+=Math.max(0,1-Math.hypot(x-t,y)/4)**p;
        near(value,sum*step*(p+1)/8);
        near(value,weight(b,a,x,y,4,p));
        near(value,weight(a,{x:12,y:16},.6*x-.8*y,.8*x+.6*y,4,p));
    }
}
const versions=f.generationVersions;
assert.equal(f.defaultGenerationVersion,versions.independent);
assert.equal(f.retryPolicy,'measured-suitability-v1');
assert.equal(versions.mainlandExperiment,'worldgen-v1-06a-finite-contact');
async function checkpoint() {
    const controller=new AbortController();
    controller.abort();
    const resume=await f.selectWorld(0,{signal:controller.signal,generationVersion:versions.mainlandExperiment});
    for (const generationVersion of [versions.independent,versions.legacy]) {
        await assert.rejects(f.selectWorld(0,{generationVersion,resume}),/checkpoint/);
    }
    const input={macroSeed:2026,worldBounds:{width:256,height:128}};
    const build = finiteContact=>macro.generateObservedContactTectonicSkeleton({...input,finiteContact}).outputs;
    const c3=build(false), test=build(true);
    assert.deepEqual(build(false),c3);
    assert.deepEqual(build(true),test);
    for(const key of ['plateSeedDistribution','plateMotionVectors']) {
        assert.deepEqual(test.intermediateOutputs[key],c3.intermediateOutputs[key]);
    }
    const boundaries = outputs=>outputs.intermediateOutputs.plateBoundaryClassification.boundaryClassifications;
    assert.deepEqual(boundaries(test).map(({loadSpan,...rest})=>rest),boundaries(c3));
    assert.notDeepEqual(test.fields.upliftField.values,c3.fields.upliftField.values);
    for (const row of boundaries(test)) {
        const [u,v]=row.loadSpan;
        const [s,t]=row.plateIds.map(id=>row.seedPoints[id]);
        near((u.x-v.x)*(s.x-t.x)+(u.y-v.y)*(s.y-t.y),0);
    }
    console.log('Finite contact, quadrature, rotation, identity and checkpoint isolation passed.');
}
checkpoint().catch(error=>{console.error(error);process.exitCode=1;});
