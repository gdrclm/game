'use strict';
// Diagnostic preload. Remove spatial contrast in ONE direct input of the
// relief pipeline only. Keep the upstream field, other consumers and mean.
const loader = require('../../../../js/worldgen/foundation/node.cjs');
const assert = require('node:assert/strict');
const load = loader.loadWorldGen;
loader.loadWorldGen = (...args) => {
    const systems = load(...args);
    const m = systems.worldgenMacro, generate = m.generateReliefElevation;
    const id = process.env.UNIFORM;
    assert(['platePressureField','upliftField'].includes(id));
    m.generateReliefElevation = input => {
        const original = input.tectonicSkeleton.outputs.fields[id];
        const values = original.values;
        const mean = values.reduce((sum,z)=>sum+z,0)/values.length;
        assert(Number.isFinite(mean) && mean>0);
        const override = {...original,values:values.map(()=>mean)};
        return generate({...input,fields:{...input.fields,[id]:override}});
    };
    return systems;
};
