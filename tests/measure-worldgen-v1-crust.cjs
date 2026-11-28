'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');

const { worldgenMacro: macro, worldgenFoundation } = loadWorldGen();
const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const options = process.argv.slice(2);
const repeat = options.includes('--repeat');
const threshold = [0.25, 1 / 3, 0.5, 2 / 3, 0.75];
let spatial;
const build = macro.buildMacroGeographyPackage;
macro.buildMacroGeographyPackage = input => {
    const geography = build(input);
    const signed = input.marineCarving.outputs.fields.finalRelativeElevationField;
    const crust = geography.continentalCrust;
    assert(crust);
    const minimum = macro.getContinentMinimumSize(signed.values.length);
    const region = geography.regionalArchipelago;
    const legacyBodies = input.reliefElevation.outputs.intermediateOutputs.continentBodies.continentBodies;
    const supports = threshold.map(fraction => {
        const connected = macro.evaluateContinentalCrust(crust, fraction);
        return { fraction, connectedCount: connected.supportedBodies.length,
            totalOnlyCount: crust.bodies.filter(row => row.continentalCells / row.landCells >= fraction).length,
            connectedPlusHalfMinimum: connected.supportedBodies.filter(row =>
                row.largestContinentalPatchCells >= Math.ceil(minimum / 2)).length };
    });
    spatial = {
        signed: hash(signed), contact: geography.plateContactProvenance.model, crust: hash(crust),
        landArea: signed.values.filter(value => value > 0).length, minimum, legacyBodyAreas: legacyBodies.map(row => row.cellCount),
        bodies: crust.bodies, supportMetrics: supports,
        ...(region && {
            policyIndependentIslandCounts: region.summary.areaSensitivity,
            shapeAwareIslandCounts: macro.measureRegionalIslandEligibility(region, [0.125, 0.25, 0.375, 0.5, 1]),
            continuity: region.continuityEvidence,
            originCounts: region.summary.originCounts
        })
    };
    return geography;
};

function inspect(seed) {
    spatial = undefined;
    let result;
    try {
        result = worldgenFoundation.runWorldGenFoundation(seed);
    } catch (error) {
        assert(spatial, error.message);
        return { seed, exported: false, phase: error.phase, reason: error.message, spatial };
    }
    const { regionalArchipelago } = result.phase1.macroGeographyPackage;
    const { continuityEvidence, ...legacyRegional } = regionalArchipelago;
    // Remove additions without changing the preceding root's key order.
    const legacyGeography = { ...result.phase1.macroGeographyPackage, regionalArchipelago: legacyRegional };
    delete legacyGeography.continentalCrust;
    const originalContract = { ...result.phase1, macroGeographyPackage: legacyGeography };
    return { seed, exported: true, hashes: { phase0: hash(result.phase0), phase1: hash(result.phase1),
        legacyPhase1: hash(originalContract), phase2: hash(result.phase2) }, spatial };
}

for (const arg of options.filter(option => option !== '--repeat')) {
    assert(/^\d+$/.test(arg) && Number(arg) <= 0xffffffff, 'Expected uint32 seed');
    const result = inspect(Number(arg));
    if (repeat) assert.deepEqual(inspect(Number(arg)), result);
    console.log(JSON.stringify({ ...result, ...(repeat && { deterministic: true }) }));
}
