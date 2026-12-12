'use strict';
// Diagnostic Node preload. Inject one velocity intervention before *both*
// contact classifications. No inherited-kinematics path or package edits.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const compile = vm.compileFunction;
const [from,to] = process.env.ALIGN.split(',');
function align(result) {
    const velocities = result.plateMotionVectors;
    const a = velocities.find(v => v.plateId === from);
    const b = velocities.find(v => v.plateId === to);
    for (const key of ['motionVector','unitVector','angleRadians','angleTurns','magnitude']) a[key]=b[key];
    return result;
}
vm.compileFunction = function(code, params, options) {
    if (options?.filename !== 'js/worldgen/macro/tectonic-skeleton-generator.js') {
        return compile(code,params,options);
    }
    const marker = 'function generatePlateMotionVectors(input = {}) {';
    assert.equal(code.split(marker).length,2);
    const source=code.replace(marker,
        'function generatePlateMotionVectors(input) { return align(rawVelocity(input)); }\n'+
        'function rawVelocity(input = {}) {');
    const script=compile(source,[...params,'align'],options);
    return (...args)=>script(...args,align);
};
const loader = require('../../../../js/worldgen/foundation/node.cjs');
const load = loader.loadWorldGen;
loader.loadWorldGen = (...args) => {
    const systems = load(...args);
    const m = systems.worldgenMacro;
    const generate = m.generateObservedContactTectonicSkeleton;
    m.generateObservedContactTectonicSkeleton = input => {
        const changed = generate(input);
        const k = changed.outputs.intermediateOutputs;
        const list = k.plateBoundaryClassification.boundaryClassifications;
        const pair = list.find(r=>r.plateIds.includes(from)&&r.plateIds.includes(to));
        assert.equal(pair.relativeMotion.magnitude,0);
        return changed;
    };
    return systems;
};
