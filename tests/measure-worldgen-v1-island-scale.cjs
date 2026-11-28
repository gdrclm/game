'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');
const { worldgenMacro: macro, worldgenFoundation: foundation } = loadWorldGen();

const AREAS = [0.125, 0.25, 0.375, 0.5, 0.75, 1, 2, 4];
const round = value => Math.round(value * 1e6) / 1e6;
const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');

function distances(origins, cells, grid, elevation) {
    const steps = new Map(origins.map(cell => [cell, 0]));
    const ascent = new Map(origins.map(cell => [cell, 0]));
    const queue = origins.slice();
    for (let i = 0; i < queue.length; i += 1) {
        const cell = queue[i];
        const length = steps.get(cell) + 1;
        macro.forEachCardinalNeighbor(cell, grid.width, elevation.length, next => {
            if (!cells.has(next)) return;
            const climb = ascent.get(cell) + Math.max(0, elevation[next] - elevation[cell]);
            if (!steps.has(next)) {
                steps.set(next, length);
                ascent.set(next, climb);
                queue.push(next);
            } else if (steps.get(next) === length && ascent.get(next) > climb) {
                ascent.set(next, climb);
            }
        });
    }
    return { steps, ascent };
}

function footprint(island, grid, elevation, landfall, environment) {
    const cells = new Set();
    for (const [start, length] of island.landRuns) {
        for (let i = 0; i < length; i += 1) cells.add(start + i);
    }
    assert.equal(cells.size, island.areaCells);
    assert([...cells].every(cell => elevation[cell] > 0));

    const coast = new Set();
    let squares = 0;
    for (const cell of cells) {
        let neighbors = 0;
        macro.forEachCardinalNeighbor(cell, grid.width, elevation.length, next => {
            neighbors += Number(cells.has(next));
        });
        if (neighbors < 4) coast.add(cell);
        if (cell % grid.width < grid.width - 1 && cells.has(cell + 1)
            && cells.has(cell + grid.width) && cells.has(cell + grid.width + 1)) squares += 1;
    }
    const { steps: fromEdge } = distances([...coast], cells, grid, elevation);
    assert.equal(fromEdge.size, cells.size);
    const interior = new Set([...fromEdge].filter(([, distance]) => distance > 0).map(([cell]) => cell));
    let largestInterior = 0;
    const remaining = new Set(interior);
    while (remaining.size) {
        const start = remaining.values().next().value;
        const component = distances([start], remaining, grid, elevation).steps;
        largestInterior = Math.max(largestInterior, component.size);
        for (const cell of component.keys()) remaining.delete(cell);
    }

    let dry = null;
    if (landfall) {
        assert(cells.has(landfall.landCell));
        const { steps, ascent } = distances([landfall.landCell], cells, grid, elevation);
        assert.equal(steps.size, cells.size);
        const length = [...steps.values()].sort((a, b) => a - b);
        const climbs = [...ascent.values()].sort((a, b) => a - b);
        dry = { p90Distance: round(length[Math.ceil(length.length * 0.9) - 1] / grid.subdivision),
            maxDistance: round(length.at(-1) / grid.subdivision),
            p90AscentFromLandfall: round(climbs[Math.ceil(climbs.length * 0.9) - 1]) };
    }
    const { waterAccess, waterDelivery, shelteredWaterAccess, physicalSetting } = environment;
    const area = island.areaCells / grid.subdivision ** 2;
    const coastLength = island.shoreLengthMacroCellUnits;
    return { id: island.islandId, anchor: island.anchor, cells: island.areaCells, area,
        width: (2 * Math.max(...fromEdge.values()) + 1) / grid.subdivision,
        interior: largestInterior / grid.subdivision ** 2, squares,
        compactness: round(4 * Math.PI * area / coastLength ** 2),
        elevationRange: round(island.elevation.max - island.elevation.min), slope: island.meanSlopePerMacroCell,
        wetLandfall: landfall?.waterCell ?? null, dry,
        sourceLandShare: round(waterAccess.reachableCellCount / island.areaCells),
        sourceDistanceP90: waterDelivery.distance?.p90 ?? null,
        sourceAscentP90: waterDelivery.ascent?.p90 ?? null,
        unshieldedWaterDistanceP90: waterDelivery.unshieldedDistance?.p90 ?? null,
        lowInflowDensity: round(waterAccess.lowInputPotential / area),
        shelteredLandShare: round(physicalSetting.terrainShelter.shelteredLandCells / island.areaCells),
        shelteredSourceLandShare: round(shelteredWaterAccess.reachableCellCount / island.areaCells),
        temperature: physicalSetting.climateRange.temperature.mean,
        seasonality: physicalSetting.climateRange.seasonality.mean,
        storms: physicalSetting.climateRange.storm.mean };
}

function measure(result, { plot } = {}) {
    const geography = result.phase1.macroGeographyPackage;
    const { grid, islandRecords, islandEnvironment, waterNetwork, summary } = geography.regionalArchipelago;
    const elevation = macro.decodeRegionalElevation(geography.regionalArchipelago);
    const landfalls = new Map(waterNetwork.landfalls.map(row => [row.islandId, row]));
    const environments = new Map(islandEnvironment.records.map(row => [row.islandId, row]));
    const islands = islandRecords.map(island => footprint(island, grid, elevation,
        landfalls.get(island.islandId), environments.get(island.islandId)));
    const capacity = macro.measureRegionalCarrierCapacity(islandRecords, waterNetwork, AREAS);
    assert.deepEqual(capacity.filter(row => [0.125, 0.25, 0.5, 1].includes(row.minAreaMacroCellUnits)), summary.areaSensitivity);
    return {
        grid, capacity, mountainCount: geography.mountainSystems.length,
        chokepointTypes: [...new Set(geography.chokepoints.map(row => row.type))].sort(),
        links: waterNetwork.links.map(link => [link.fromIslandId, link.toIslandId, link.distanceMacroCellUnits]),
        islands,
        ...(plot && { map: { elevation, footprints: islandRecords.map(row => ({ id: row.islandId, runs: row.landRuns })),
            waterNetwork } })
    };
}

let sourceMetrics;
const build = macro.buildMacroGeographyPackage;
macro.buildMacroGeographyPackage = input => {
    const result = build(input);
    const graph = input.connectivityGraph.outputs.intermediateOutputs;
    const topology = graph.coastalAccessTopology;
    const records = input.chokepoints.outputs.intermediateOutputs.chokepointRecords;
    sourceMetrics = { signedRaster: hash(input.marineCarving.outputs.fields.finalRelativeElevationField.values),
        macroRoutes: hash(graph.macroRoutes), hybridGraph: hash(graph.hybridConnectivityGraph),
        measuredPassages: [...(topology?.islandPassages || []), ...(topology?.coastalInletPassages || [])].map(passage => ({
            id: passage.passageId, routes: passage.routeIds, travel: passage.travelCells, bypass: passage.bypassTravelCells,
            ...(passage.surveyMode === 'port_network' && { surveyMode: passage.surveyMode, shore: passage.shoreCellIndices,
                cut: passage.restrictedCellIndices, terminals: passage.terminalCellIndices,
                affectedLanes: passage.affectedHybridEdgeIds, corridorIds: passage.corridorIds })
        })),
        publishedMeasuredIds: records.recordLinks.filter(row => row.sourceReferenceId)
            .map(row => [row.chokepointId, row.sourceReferenceId]) };
    return result;
};

const options = process.argv.slice(2);
const repeat = options.includes('--repeat');
const plot = options.includes('--plot');
const summarize = result => Object.fromEntries(['phase0', 'phase1', 'phase2'].map(id => [id, hash(result[id])]));
const readRejection = error => {
    if (!error.phase) throw error;
    return { phase: error.phase, reason: error.message, admission: error.evidence?.geographyAdmission,
        sourceMetrics };
};
for (const arg of options.filter(option => !['--plot', '--repeat'].includes(option))) {
    assert(/^\d+$/.test(arg) && Number(arg) <= 0xffffffff, `Expected uint32 seed, got ${arg}`);
    const seed = Number(arg);
    sourceMetrics = null;
    let result;
    try {
        result = foundation.runWorldGenFoundation(seed);
    } catch (error) {
        const rejection = readRejection(error);
        if (repeat) assert.throws(() => foundation.runWorldGenFoundation(seed), next => {
            assert.deepEqual(readRejection(next), rejection);
            return true;
        });
        console.log(JSON.stringify({ seed, exported: false, ...rejection, ...(repeat && { deterministic: true }) }));
        continue;
    }
    const hashes = summarize(result);
    const metrics = sourceMetrics;
    if (repeat) {
        assert.deepEqual(summarize(foundation.runWorldGenFoundation(seed)), hashes);
        assert.deepEqual(sourceMetrics, metrics);
    }
    console.log(JSON.stringify({ seed, exported: true, sourceMetrics: metrics, hashes,
        ...(repeat && { deterministic: true }), ...measure(result, { plot }) }));
}
