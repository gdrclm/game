'use strict';

const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { compileFunction } = require('node:vm');
const { createHash } = require('node:crypto');
const assert = require('node:assert/strict');
const [checkout, ...seeds] = process.argv.slice(2);
const systems = require(resolve(checkout, 'js/worldgen/foundation/node.cjs')).loadWorldGen();
const { worldgenMacro: macro, worldgenFoundation } = systems;

function load(file, transform) {
    const text = readFileSync(resolve(checkout, 'js/worldgen/macro', file), 'utf8');
    const modified = transform(text);
    assert.notEqual(modified, text);
    compileFunction(modified, ['window'])({ Game: { systems } });
}

load('regional-water-projection.js', text => text
    .replace('const blocked = new Set();', 'const blocked = new Set(), detourLengths = new Map();')
    .replace('            const visited = new Set([start]);', '            const visited = new Map([[start, 0]]);')
    .replace('for (const cell of visited)', 'for (const [cell, length] of visited)')
    .replace('                    detourCount += 1;', `                    const anchor = (originY + y / subdivision) * macroWidth + originX + x / subdivision;
                    detourLengths.set(anchor * 2 + dy, length);
                    detourCount += 1;`)
    .replace('visited.add(next);', '{ if (!visited.has(next)) visited.set(next, length + 1); }')
    .replace('return { blocked, closedLandfalls, detourCount, macroWidth };',
        'return { blocked, closedLandfalls, detourCount, detourLengths, subdivision, macroWidth };'));

macro.experimentalFineStepCost = (projection, a, b) => {
    if (!projection) return 1;
    return projection.detourLengths.get(Math.min(a, b) * 2 + Number(Math.abs(a - b) === projection.macroWidth))
        ?? projection.subdivision;
};
macro.experimentalMeasuredWaterDistances = (mask, start, blocked) => {
    const { width, values, threshold, waterProjection } = mask;
    const distance = new Int32Array(values.length).fill(-1);
    if (values[start] >= threshold || blocked?.has(start)) return distance;
    const buckets = [[start]];
    distance[start] = 0;
    for (let weight = 0; weight < buckets.length; weight += 1) {
        for (const cell of buckets[weight] ?? []) {
            if (distance[cell] !== weight) continue;
            macro.forEachCardinalNeighbor(cell, width, values.length, next => {
                if (values[next] >= threshold || blocked?.has(next) || !macro.allowsRegionalWaterStep(waterProjection, cell, next)) return;
                const measured = weight + macro.experimentalFineStepCost(waterProjection, cell, next);
                if (distance[next] !== -1 && distance[next] <= measured) return;
                distance[next] = measured;
                (buckets[measured] ??= []).push(next);
            });
        }
    }
    return distance;
};

load('marine-route-geometry.js', text => {
    const start = text.indexOf('    function traceWaterPaths');
    const end = text.indexOf('    function reconstructPath', start);
    assert(start >= 0 && end > start);
    return text.slice(0, start) + `    function traceWaterPaths(mask, fromCellIndex, blockedCells) {
        return macro.experimentalMeasuredWaterDistances(mask, fromCellIndex, blockedCells);
    }

` + text.slice(end)
        .replace('distance[neighbor] !== distance[cell] - 1',
            'distance[neighbor] < 0 || distance[neighbor] + macro.experimentalFineStepCost(waterProjection, cell, neighbor) !== distance[cell]')
        .replace('const distance = distances[right.waterCellIndex];', 'const distance = distances[right.waterCellIndex] / (mask.waterProjection?.subdivision ?? 1);')
        .replace('const distance = distances[end];', 'const distance = distances[end] / (mask.waterProjection?.subdivision ?? 1);');
});

const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const builder = macro.buildMacroGeographyPackage;
let evidence;
macro.buildMacroGeographyPackage = input => {
    const g = builder(input);
    const graph = input.connectivityGraph.outputs.intermediateOutputs.seaConnectivityGraph;
    evidence = { raster: hash(input.regionalArchipelago?.regionalGeography.elevationRaster),
        routes: g.marineRouteGeometry.length, geometry: hash(g.marineRouteGeometry), chokepoints: g.chokepoints.length,
        fineWeightedLanes: graph.edges.filter(e => e.waterTravelCells > (e.waterPathCellIndices?.length ?? 1) - 1).length,
        laneCount: graph.edges.length };
    return g;
};
for (const seed of seeds.map(Number)) {
    evidence = undefined;
    try {
        worldgenFoundation.runWorldGenFoundation(seed);
        console.log(JSON.stringify({ seed, exported: true, evidence }));
    } catch (error) {
        if (!evidence) throw error;
        console.log(JSON.stringify({ seed, exported: false, reason: error.message, evidence,
            checks: Object.values(error.evidence?.phase2Report || {}).flatMap(row => row?.checks || [])
                .filter(row => row.status !== 'pass').map(row => [row.checkId, row.details]) }));
    }
}
