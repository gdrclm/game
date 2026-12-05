'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');
const { verifyLocalRecovery } = require('./worldgen-v1-recovery.cjs');

const { worldgenMacro: macro, worldgenFoundation: foundation, worldgenPhase2: phase2 } = loadWorldGen();
const { analyzeIsolationPeriphery, buildMacroGeographyPackage, generateMacroGeographyEndToEnd } = macro;
const seed = 2638811423;
const targetNodeId = 'land_node_regseg_002';
let closed, observation;

macro.generateMacroGeographyEndToEnd = input => generateMacroGeographyEndToEnd({
    ...input, useObservedPlateContacts: true, independentSeaLevel: true
});

macro.analyzeIsolationPeriphery = input => {
    const bundle = input.connectivityGraph;
    const graph = bundle.outputs.intermediateOutputs;
    const incident = graph.hybridConnectivityGraph.edges.filter(edge =>
        [edge.fromNodeId, edge.toNodeId].includes(targetNodeId));
    assert.equal(incident.length, 1);
    const [connection] = incident;
    assert(connection.landGraphEdge && connection.edgeType === 'interregional_link');
    const { edgeId } = connection;
    observation.connection = connection;

    // Apply a temporary loss of supply access at the analyzer boundary.
    // The surveyed transport network and physical world remain available for comparison.
    const result = analyzeIsolationPeriphery(closed ? {
        ...input,
        connectivityGraph: {
            ...bundle,
            outputs: {
                ...bundle.outputs,
                intermediateOutputs: {
                    ...graph,
                    hybridConnectivityGraph: { ...graph.hybridConnectivityGraph,
                        edges: graph.hybridConnectivityGraph.edges.filter(edge => edge.edgeId !== edgeId) },
                    macroRoutes: { ...graph.macroRoutes,
                        candidateRoutes: graph.macroRoutes.candidateRoutes.filter(route => !route.edgePathIds.includes(edgeId)) },
                    macroCorridors: { ...graph.macroCorridors,
                        macroCorridors: graph.macroCorridors.macroCorridors.filter(corridor => !corridor.corridorEdgeIds.includes(edgeId)) }
                }
            }
        }
    } : input);
    observation.node = result.outputs.intermediateOutputs.isolationAnalysis.nodeIsolationRows
        .find(row => row.nodeId === targetNodeId);
    return result;
};

macro.buildMacroGeographyPackage = input => {
    const geography = buildMacroGeographyPackage(input);
    const fields = input.climateEnvelope.outputs.fields;
    observation.physicalHash = createHash('sha256').update(JSON.stringify([
        input.marineCarving.outputs.fields.finalRelativeElevationField.values,
        input.regionalArchipelago.regionalGeography.elevationRaster,
        input.finalDrainage, fields.climateStressField, fields.stormCorridorField,
        geography.continentalCrust, geography.reliefRegions, geography.marineRouteGeometry
    ])).digest('hex');
    observation.continentalSupport = macro.evaluateContinentalCrust(geography.continentalCrust, 0.5).hasTwoContinentalBodies;
    observation.islandCapacity = macro.measureRegionalIslandEligibility(input.regionalArchipelago.regionalGeography, [0.25])[0]
        .largestConnectedEligibleCount;
    return geography;
};

function replay(connectionClosed) {
    closed = connectionClosed;
    observation = {};
    const world = foundation.runWorldGenFoundation(seed);
    const { isolatedZones } = world.phase1.macroGeographyPackage;
    const zones = isolatedZones.filter(row => row.continentIds.length && row.reliefRegionIds.length);
    assert(observation.continentalSupport && observation.islandCapacity >= 30);
    return { ...observation, zones, world };
}

const open = replay(false);
const closedRoute = replay(true);
assert.equal(open.physicalHash, closedRoute.physicalHash);
assert.deepEqual(open.connection, closedRoute.connection);
assert.deepEqual(open.zones, []);
assert(open.node.coreTravelCost > 0 && closedRoute.node.coreTravelCost === null);
assert(open.node.resupplyCost < closedRoute.node.resupplyCost);
assert.deepEqual(closedRoute.zones.map(zone => zone.nodeIds), [[targetNodeId]]);
const recovery = verifyLocalRecovery(phase2, closedRoute.world);
const reopened = replay(false);
assert.equal(open.physicalHash, reopened.physicalHash);
assert.deepEqual(open.zones, reopened.zones);
assert.deepEqual(open.node, reopened.node);

console.log(JSON.stringify({ seed, physicalHash: open.physicalHash, islandCapacity: open.islandCapacity,
    connection: open.connection.edgeId, nodeId: targetNodeId,
    travelToCore: [open.node.coreTravelCost, closedRoute.node.coreTravelCost],
    resupply: [open.node.resupplyCost, closedRoute.node.resupplyCost],
    culturalDrift: [open.node.culturalDriftPotential, closedRoute.node.culturalDriftPotential],
    recovery }, null, 2));
