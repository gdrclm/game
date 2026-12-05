'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { resolve } = require('node:path');
const recorded = require('../docs/context/review/f8t/closure/prompt-05e1c-causal-closure-verification.json').reproduced;
const { worldgenMacro: macro, worldgenFoundation } =
    require(resolve(process.argv[2] ?? '.', 'js/worldgen/foundation/node.cjs')).loadWorldGen();

const namespace = 'Paths/F8/SubmarineReconciliation/Dry-bed-scale-v1';
const span = 2 ** 29;
const seeds = Array.from({ length: 8 }, (_, index) =>
    index * span + (createHash('sha256').update(`${namespace}/${index}`).digest().readUInt32BE() & (span - 1)));
assert(seeds.every(seed => !Object.hasOwn(recorded.knownCases, seed) && !Object.hasOwn(recorded.freshCases, seed)));
const source = macro.generateReliefElevation;
const sentinel = new Error('Pre-water measurement complete');
let crust;
let observation;
macro.generateReliefElevation = input => {
    crust = input.continentalCrust;
    return source(input);
};
macro.selectContinentalShoreline = bed => {
    const affinity = macro.sampleContinentalCrust(crust);
    assert.equal(bed.length, affinity.length);
    let continental = 0, oceanic = 0, continentalSum = 0, oceanicSum = 0;
    for (const [cell, height] of bed.entries()) {
        const share = affinity[cell];
        continental += share;
        oceanic += 1 - share;
        continentalSum += share * height;
        oceanicSum += (1 - share) * height;
    }
    const continentalElevation = continentalSum / continental;
    const oceanicElevation = oceanicSum / oceanic;
    observation = { continentalElevation, oceanicElevation, contrast: continentalElevation - oceanicElevation };
    throw sentinel;
};

const cases = seeds.map(seed => {
    observation = undefined;
    try {
        worldgenFoundation.runWorldGenFoundation(seed);
    } catch (error) {
        assert.equal(error.cause, sentinel);
    }
    assert(observation);
    return { seed, ...observation };
});
const contrasts = cases.map(row => row.contrast).sort((a, b) => a - b);
const modelMedian = (contrasts[3] + contrasts[4]) / 2;
const etopoLandOceanContrastKm = 0.797 + 3.686;
console.log(JSON.stringify({ namespace, cases, modelMedian, etopoLandOceanContrastKm,
    hypotheticalKmPerUnit: etopoLandOceanContrastKm / modelMedian,
    limitation: 'ETOPO means use emerged or submerged terrain classes. Model means use inherited crust affinity before water.' }, null, 2));
