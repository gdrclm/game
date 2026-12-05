'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');

const { worldgenMacro: macro, worldgenFoundation: foundation } = loadWorldGen();
const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');

const bounds = { width: 5, height: 5 };
const basin = new Array(25).fill(5);
basin[0] = 1;
basin[12] = 2;
assert.deepEqual(macro.measureWaterAccommodation(basin, bounds, 3), {
    openEquivalentDepth: 2 / 25, enclosedEquivalentDepth: 1 / 25, equivalentDepth: 3 / 25,
    openWetCells: 1, enclosedWetCells: 1
});
assert.equal(macro.solveIndependentWaterDatum(basin, 3 / 25), 3);
assert.equal(macro.solveIndependentWaterDatum(basin.map(z => z + 1), 3 / 25), 4);
assert.throws(() => macro.solveIndependentWaterDatum([0, NaN], 1));
assert.throws(() => macro.solveIndependentWaterDatum([0, 1], 0));

function contactEvidence(seed, width, height) {
    const input = { macroSeed: seed, worldBounds: { width, height } };
    const nearest = macro.generateTectonicSkeleton(input);
    const observed = macro.generateObservedContactTectonicSkeleton(input);
    const evidence = observed.outputs.intermediateOutputs.plateContactEvidence;
    const expected = evidence.selected === 'nearestSeedGraphV1' ? nearest : macro.generateSharedFaceTectonicSkeleton(input, nearest);
    assert.deepEqual(observed.outputs.fields, expected.outputs.fields);
    assert.deepEqual(observed.outputs.intermediateOutputs.plateMotionVectors,
        nearest.outputs.intermediateOutputs.plateMotionVectors);
    return evidence;
}

assert.equal(contactEvidence(0, 12, 12).selected, 'nearestSeedGraphV1');
assert.deepEqual(contactEvidence(2, 12, 12).omittedSharedFaces, ['boundary_plate_03_plate_04']);
assert.deepEqual(contactEvidence(1, 32, 16).withoutSharedFace, ['boundary_plate_01_plate_03']);

const generate = macro.generateMacroGeographyEndToEnd;
macro.generateMacroGeographyEndToEnd = input => generate({
    ...input, useObservedPlateContacts: true, independentSeaLevel: true
});
macro.selectContinentalShoreline = () => {
    throw new Error('Physical candidate must never call eligibility-based shoreline search.');
};

let current;
let passageEvidence;
const build = macro.buildMacroGeographyPackage;
macro.buildMacroGeographyPackage = input => {
    const result = build(input);
    const { outputs } = input.tectonicSkeleton;
    const relief = input.reliefElevation.outputs.fields.seaLevelAppliedElevationField;
    const finalBed = input.marineCarving.outputs.fields.finalRelativeElevationField;
    const graph = input.connectivityGraph.outputs.intermediateOutputs;
    passageEvidence = graph.coastalAccessTopology?.islandPassages.filter(row => row.restrictedVertices);
    current = {
        plate: hash(result.plateContactProvenance), crust: hash(input.continentalCrust),
        deformation: hash(outputs.fields), preWaterBed: hash(relief.crustReliefTrace.responded),
        volcanic: hash(relief.hotspotUpliftValues), finalTerrain: hash(finalBed.values),
        datum: relief.seaLevelModel.waterDatum,
        finalBudget: macro.measureWaterAccommodation(finalBed.values, finalBed, 0)
    };
    return result;
};

const inventorySource = macro.referenceBasinWaterInventory;
function replay(seed, curvature) {
    macro.referenceBasinWaterInventory = (macroSeed, referenceDepth) => ({
        ...inventorySource(macroSeed, referenceDepth), curvature, equivalentDepth: referenceDepth * curvature / (curvature + 2)
    });
    current = undefined;
    let rejection;
    try {
        foundation.runWorldGenFoundation(seed);
    } catch (error) {
        if (!current || !['phase1', 'phase2'].includes(error.phase) || !error.evidence?.phase1Report) throw error;
        rejection = error.message;
    }
    assert(current, 'World must reach Phase 1 package assembly.');
    assert(Math.abs(current.datum.equivalentDepth - current.datum.afterVolcanism.equivalentDepth) < 1e-12);
    return { ...current, rejection };
}

const low = replay(42, 1);
const high = replay(42, 2);
assert.deepEqual(replay(42, 2), high);
for (const key of ['plate', 'crust', 'deformation', 'preWaterBed', 'volcanic']) {
    assert.equal(low[key], high[key], key);
}
assert(high.datum.cutoff > low.datum.cutoff);
assert.notEqual(low.finalTerrain, high.finalTerrain);

macro.referenceBasinWaterInventory = inventorySource;
const passageWorld = foundation.runWorldGenFoundation(3224355349);
const { macroGeographyPackage } = passageWorld.phase1;
const extraPassage = passageEvidence.find(row => row.travelCells === 115.75 && row.bypassTravelCells === 131.25);
assert(extraPassage?.shoreVertices.length === 2 && extraPassage.restrictedVertices.length);
assert(extraPassage.islandIds.length && extraPassage.shoreContinentId);
assert(macroGeographyPackage.chokepoints.some(row => row.chokepointId === `chk_${extraPassage.passageId}`));
assert(macroGeographyPackage.macroRoutes.some(row => row.through.includes(`chk_${extraPassage.passageId}`)));
assert(macroGeographyPackage.validationReport.scores.chokeValue >= 0.30);
console.log(JSON.stringify({ seed: 42, syntheticContactCases: 3, low, high,
    passage: { seed: 3224355349, aperture: extraPassage, score: macroGeographyPackage.validationReport.scores.chokeValue }
}, null, 2));
