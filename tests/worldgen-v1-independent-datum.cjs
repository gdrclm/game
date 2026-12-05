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

const cutBounds = { width: 23, height: 20 };
const cutBed = new Array(cutBounds.width * cutBounds.height).fill(-1);
const cutCell = (x, y) => y * cutBounds.width + x;
const mainland = Array.from({ length: 6 }, (_, y) => cutCell(8, y));
const island = Array.from({ length: 4 }, (_, y) => cutCell(8, y + 7));
for (const cell of mainland.concat(island)) cutBed[cell] = 1;
const cutMask = { ...cutBounds, values: cutBed, threshold: 0 };
cutMask.stitchedWater = macro.createStitchedWaterGrid(cutMask, {
    grid: { ...cutBounds, originX: 0, originY: 0, subdivision: 1 }, signed: cutBed
});
const cutTopology = { islandGroupId: 'islands',
    islands: [{ islandId: 'island', cellIndices: island }],
    approachShorelines: [{ continentId: 'mainland', shoreCellIndices: mainland }],
    ports: [3, 15].map(x => ({ waterCellIndex: cutCell(x, 6), seaRegionId: 'sea' })) };
const lane = macro.buildMarineAccessEdges(cutTopology.ports, cutMask, () => 'navigable')[0];
const cutRoutes = new Map([[lane.edgeId, ['route']]]);
const measure = existing => macro.measureRegionalPassages(cutTopology, cutMask, { islandRecords: [] },
    [lane], cutRoutes, existing);
const [independent] = measure([]);
assert.deepEqual(independent.restrictedVertices, [cutMask.stitchedWater.offset + cutCell(8, 6)]);
assert.equal(independent.bypassTravelCells, 22);
assert.deepEqual(measure([{ islandIds: ['other'], restrictedCellIndices: [cutCell(8, 6)] }]), []);

const seriesBounds = { width: 38, height: 30 };
const seriesCell = (x, y) => y * seriesBounds.width + x;
const bank = (islandId, x, minY, maxY) => ({
    islandId, cellIndices: Array.from({ length: maxY - minY + 1 }, (_, i) => seriesCell(x, minY + i))
});
const islandBanks = [
    bank('near_north', 12, 7, 11), bank('near_south', 12, 13, 27),
    bank('far_north', 25, 1, 11), bank('far_south', 25, 13, 17)
];
const seriesBed = new Array(seriesBounds.width * seriesBounds.height).fill(-1);
for (const { cellIndices } of islandBanks) {
    for (const cell of cellIndices) seriesBed[cell] = 1;
}
const seriesMask = { ...seriesBounds, values: seriesBed, threshold: 0 };
const seriesGrid = macro.createStitchedWaterGrid(seriesMask, {
    grid: { ...seriesBounds, originX: 0, originY: 0, subdivision: 1 }, signed: seriesBed
});
seriesMask.stitchedWater = seriesGrid;
const seriesPorts = [2, 35].map(x => ({ waterCellIndex: seriesCell(x, 12), seaRegionId: 'sea' }));
const seriesTopology = { islandGroupId: 'islands', islands: islandBanks, approachShorelines: [], ports: seriesPorts };
const seriesLane = macro.buildMarineAccessEdges(seriesPorts, seriesMask, () => 'navigable')[0];
const nearCut = new Set([seriesCell(12, 12)]);
const farCut = new Set([seriesGrid.offset + seriesCell(25, 12)]);
const seriesStart = seriesPorts[0].waterCellIndex;
const seriesEnd = seriesPorts[1].waterCellIndex;
const seriesTravel = (cells, vertices) =>
    seriesGrid.trace(seriesStart, [seriesEnd], cells, vertices).distance[seriesGrid.anchors[seriesEnd]];
const serialCounterfactual = [
    seriesTravel(), seriesTravel(nearCut), seriesTravel(undefined, farCut), seriesTravel(nearCut, farCut)
];
assert.deepEqual(serialCounterfactual, [33, 45, 45, 57]);
const seriesRoutes = new Map([[seriesLane.edgeId, ['route']]]);
const measureSeries = existing => macro.measureRegionalPassages(seriesTopology, seriesMask, { islandRecords: [] },
    [seriesLane], seriesRoutes, existing);
const [farPassage] = measureSeries([{
    islandIds: ['near_north', 'near_south'], restrictedCellIndices: [...nearCut], hybridEdgeId: seriesLane.edgeId
}]);
assert.deepEqual(farPassage.islandIds, ['far_north', 'far_south']);
assert.deepEqual(farPassage.restrictedVertices, [...farCut]);
assert.deepEqual(measureSeries([]).map(row => row.bypassTravelCells), [45, 45]);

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
let passageEvidence, passageGrid;
const build = macro.buildMacroGeographyPackage;
macro.buildMacroGeographyPackage = input => {
    const result = build(input);
    const { outputs } = input.tectonicSkeleton;
    const relief = input.reliefElevation.outputs.fields.seaLevelAppliedElevationField;
    const finalBed = input.marineCarving.outputs.fields.finalRelativeElevationField;
    const graph = input.connectivityGraph.outputs.intermediateOutputs;
    passageEvidence = graph.coastalAccessTopology?.islandPassages;
    if (input.regionalArchipelago && passageEvidence?.length) {
        passageGrid = macro.createStitchedWaterGrid({ ...finalBed, threshold: Number.MIN_VALUE }, input.regionalArchipelago.surface);
    }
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
assert.throws(() => foundation.runWorldGenFoundation(3224355349), error =>
    error.phase === 'phase1' && error.evidence?.phase1Report?.scores.chokeValue === 0.2881);
assert.equal(passageEvidence.length, 1);
const oldClosure = new Set(passageEvidence[0].restrictedCellIndices);
const fineClosure = new Set(Array.from({ length: 71 }, (_, i) => 106953 - i * 336));
assert([...fineClosure].every(vertex => passageGrid.validVertex(vertex) && passageGrid.wet[vertex]));
function waterDistance(from, to, macroCells, vertices) {
    assert([from, to].every(terminal => passageGrid.isTerminal(terminal, macroCells, vertices)));
    return passageGrid.trace(from, [to], macroCells, vertices).distance[passageGrid.anchors[to]]
        / passageGrid.grid.subdivision;
}
const distance = closures => waterDistance(7766, 29288, ...closures);
const counterfactual = [[undefined, undefined], [oldClosure, undefined],
    [undefined, fineClosure], [oldClosure, fineClosure]].map(distance);
assert.deepEqual(counterfactual, [115.75, 141.5, 131.25, 141.5]);

foundation.runWorldGenFoundation(424999842);
const preserved = passageEvidence.filter(row => row.restrictedVertices).slice(0, 4)
    .map(row => [row.passageId, row.travelCells, row.bypassTravelCells]);
assert.deepEqual(preserved, [
    ['regional_passage_91022_93764', 84.25, 85.25],
    ['regional_passage_395484_398226', 55, 56],
    ['regional_passage_307114_315331', 38, 39.75],
    ['regional_passage_309832_309870', 87, null]
]);
console.log(JSON.stringify({ seed: 42, syntheticContactCases: 3, low, high,
    passage: { seed: 3224355349, travel: counterfactual, score: 0.2881, duplicateRejected: true,
        serialCounterfactual, preserved }
}, null, 2));
