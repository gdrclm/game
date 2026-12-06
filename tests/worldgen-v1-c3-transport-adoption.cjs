'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');
const pinned = require('../docs/context/review/f8t/closure/independent-datum/measured-strategic-transport-verification.json');

const { worldgenMacro: macro, worldgenFoundation: foundation } = loadWorldGen();
const { legacy, independent } = foundation.generationVersions;
const build = macro.buildMacroGeographyPackage;
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
let latest;
macro.buildMacroGeographyPackage = input => {
    const geography = build(input);
    latest = { input, geography };
    return geography;
};

function capture(version, seed, expectedRejection) {
    latest = undefined;
    const run = () => foundation.runWorldGenFoundation(seed, { generationVersion: version });
    let world;
    if (expectedRejection) assert.throws(run, expectedRejection);
    else world = run();
    if (world) {
        assert.equal(world.generationVersion, version);
        assert.equal(world.phase0.outputs.phase0Bundle.worldSeedProfile.worldSeed, seed);
    }
    const { input, geography } = latest;
    const graph = input.connectivityGraph.outputs.intermediateOutputs;
    const topology = graph.coastalAccessTopology;
    const passages = [...topology.islandPassages, ...topology.coastalInletPassages || []];
    const bed = input.marineCarving.outputs.fields.finalRelativeElevationField;
    const regional = input.regionalArchipelago;
    const mask = input.marineCarving.outputs.fields.coastJaggednessControlledLandWaterMaskField;
    const water = macro.createStitchedWaterGrid(mask, regional.surface);
    const sources = {
        final: hash(bed.values), regional: hash(regional.regionalGeography.elevationRaster),
        drainage: hash(input.finalDrainage), routes: hash(geography.marineRouteGeometry),
        weather: hash(geography.marineRouteSurvey.weatherByRoute), ports: hash(topology.ports),
        waterLanes: hash(graph.seaConnectivityGraph.edges.filter(edge => edge.measuredWaterPath).map(edge => edge.measuredWaterPath))
    };
    const capacity = macro.measureRegionalIslandEligibility(regional.regionalGeography, [0.25])[0].largestConnectedEligibleCount;
    return { world, geography, graph, passages, topology, water, sources, capacity };
}

function restrictions(...passages) {
    return {
        cells: new Set(passages.flatMap(row => row.restrictedCellIndices || [])),
        vertices: new Set(passages.flatMap(row => row.restrictedVertices || []))
    };
}

function distances(replay, cuts, pairs) {
    const { water, topology } = replay;
    assert(topology.ports.every(port => water.isTerminal(port.waterCellIndex, cuts.cells, cuts.vertices)));
    return pairs.map(([from, to]) => {
        const trace = water.trace(from, [to], cuts.cells, cuts.vertices);
        const units = trace.distance[water.anchors[to]];
        return units < 0 ? null : units / water.grid.subdivision;
    });
}

assert.equal(foundation.defaultGenerationVersion, independent);
assert.throws(() => foundation.runWorldGenFoundation(3224355349, { generationVersion: 'unknown' }), RangeError);
const old = capture(legacy, 3224355349);
assert.deepEqual(['phase0', 'phase1', 'phase2'].map(id => hash(old.world[id])), [
    '7e11f6c5d0e4fe525eb462dfb7ff314af2705740aaa11116cc33104e56fee55b',
    'e2bcad15cb8c0e5903a16239a652b135cb3d6deadd99f4b239bbc915c10e0df6',
    'fd1d11f9c1e99b6995ab089ab5cf18b893326a99db160f099e6376e79a55abd3'
]);
assert.deepEqual(old.passages.filter(row => row.passageId.startsWith('coastal_inlet'))
    .map(row => [row.passageId, row.bypassTravelCells]), [
    ['coastal_inlet_3482_6045', null], ['coastal_inlet_21361_24177', null]
]);

const rejected = capture(independent, 3224355349, error =>
    error.phase === 'phase1' && error.generationVersion === independent
    && error.message === '[worldgen/foundation] phase1: Invalid Phase 1 handoff.'
    && error.evidence.phase1Report.scores.chokeValue === 0.2881
    && JSON.stringify(error.evidence.phase1Report.failReasons) === JSON.stringify(pinned.outcome.phase1Reasons));
assert.deepEqual(rejected.sources, pinned.physical);
assert.equal(rejected.geography.continents.length, 2);
assert(macro.evaluateContinentalCrust(rejected.geography.continentalCrust, 0.5).hasTwoContinentalBodies);
assert.equal(rejected.capacity, 44);
assert.equal(rejected.geography.mountainSystems.length, 5);
assert.equal(rejected.graph.macroRoutes.candidateRoutes.length, 6);
assert.equal(rejected.passages.length, 1);
assert.deepEqual(rejected.passages[0], pinned.passage);
assert.deepEqual(rejected.graph.macroCorridors.macroCorridors, pinned.corridors);
assert.deepEqual(rejected.geography.chokepoints, [pinned.choke]);
const { controlValue, tradeDependency, bypassDifficulty, collapseSensitivity } = rejected.geography.chokepoints[0];
const score = (0.9 / 3 + 0.7 / 3 + 1.3 * (controlValue + tradeDependency) / 2
    + (0.7 * bypassDifficulty + 0.3 * (1 - collapseSensitivity))) / 4.7;
assert(Math.abs(score - pinned.score.unrounded) < 1e-15 && score < 0.30);
const a = rejected.passages[0];
const b = { restrictedVertices: pinned.closures.B.vertices };
const c = { restrictedVertices: [pinned.closureC.address] };
const negativeCuts = [[], [a], [b], [a, b], [c]];
const negativeDistances = negativeCuts.map(cut => distances(rejected, restrictions(...cut), [[7766, 29288], [20109, 13065]]));
assert.deepEqual(negativeDistances, [
    [115.75, 207.25], [141.5, 207.25], [131.25, 207.25], [141.5, 207.25], [115.75, 208.5]
]);

function eligibleControl(seed, passageIds, linePairs, expectedDistances) {
    const world = capture(independent, seed);
    const { geography, graph, passages, sources } = world;
    assert(macro.evaluateContinentalCrust(geography.continentalCrust, 0.5).hasTwoContinentalBodies);
    assert(world.capacity >= 30);
    assert(geography.mountainSystems.length && geography.archipelagoRegions.length);
    const cuts = passageIds.map(id => passages.find(row => row.passageId === id));
    assert(cuts.every(Boolean));
    const strategic = passageIds.map(id => {
        const corridor = graph.macroCorridors.macroCorridors.find(row => row.sourcePassageId === id);
        return corridor.dependenceSampleRows.filter(row => row.relativeDetourPenalty > 0
            && row.alternativeEdgePathIds.length);
    });
    assert(strategic.every(rows => rows.length));
    if (passageIds.length === 2) assert(strategic.every((rows, i) =>
        rows.some(row => !strategic[1 - i].some(other => other.routeId === row.routeId))));
    const variants = [[], ...cuts.map(cut => [cut]), ...(cuts.length === 2 ? [cuts] : [])];
    const observed = variants.map(cut => distances(world, restrictions(...cut), linePairs));
    assert.deepEqual(observed, expectedDistances);
    return { seed, sources, passageIds, linePairs, observed, strategic };
}

const mixed = eligibleControl(1168653571, ['coastal_inlet_26972_27478', 'island_passage_14914_15950'],
    [[27481, 11026], [14918, 15946]], [[135, 8], [null, 8], [135, 32], [null, 32]]);
const secondInlet = eligibleControl(1541067307, ['coastal_inlet_24940_26221'], [[25708, 28316]], [[66], [null]]);
console.log(JSON.stringify({ legacy: old.sources, authorizedRejection: { score, sources: rejected.sources, negativeDistances },
    positiveControls: [mixed, secondInlet] }, null, 2));
