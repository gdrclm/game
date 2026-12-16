'use strict';
const assert = require('node:assert/strict');
const {hash} = require('../local-material/material.cjs');
module.exports = (hook,index)=>{
    const phase = hook.systems.worldgenPhase0;
    const {seed,causal} = require('../provinces/keys.json')[index];
    const original = phase.createPhase0World;
    const bundle = original(seed,{},causal.streams);
    assert.equal(hash(bundle),causal.profile);
    assert.equal(hash(bundle.worldSubSeedMap),causal.map);
    hook.trial = bundle;
    if (process.env.L_VOLATILITY !== 'intervene') return;
    const {worldTone,worldSeed,...axes} = bundle.worldSeedProfile;
    const v = axes.environmentalVolatility;
    const adjusted = {...axes,environmentalVolatility:v+(v>.9?-.1:.1)};
    const options = {hardConstraintsProfile:adjusted};
    const trial = original(seed,options,causal.streams);
    assert.deepEqual(trial.worldSubSeedMap,bundle.worldSubSeedMap);
    assert.deepEqual(trial.worldSeedProfile,{worldSeed,worldTone:trial.worldSeedProfile.worldTone,...adjusted});
    assert.deepEqual(original(seed,{hardConstraintsProfile:axes},causal.streams),bundle);
    phase.createPhase0World = (root,_,version)=>{
        assert.equal(root,seed);
        assert.equal(version,causal.streams);
        return original(root,options,version);
    };
    hook.trial = trial;
};
