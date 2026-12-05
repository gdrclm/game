'use strict';

const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const { verifyMarineRouteSurvey } = require('./worldgen-v1-geography.cjs');

const [checkout] = process.argv.slice(2);
const { worldgenMacro: macro } = require(resolve(checkout, 'js/worldgen/foundation/node.cjs')).loadWorldGen();
const legacy = verifyMarineRouteSurvey(macro);
const worldBounds = { width: 7, height: 4 };
const surface = { ...worldBounds, values: Array(28).fill(1) };
for (const i of [8, 9, 11, 12]) surface.values[i] = -1;
const grid = { originX: 2, originY: 1, width: 5, height: 3, subdivision: 2 };
const signed = new Float32Array(grid.width * grid.height).fill(1);
for (const i of [0, 4, 5, 6, 7, 8, 9]) signed[i] = -1;

const landRuns = [];
for (const [cell, z] of surface.values.entries()) {
    if (z > 0) landRuns.push([cell, 1]);
}
const stitched = macro.createStitchedWaterGrid({ ...surface, threshold: Number.MIN_VALUE }, { grid, signed });
const first = 8, last = 12;
const path = stitched.readPath(stitched.trace(first, [last]), first, last);
assert.deepEqual(path.map(stitched.point), [[1, 1], [2, 1], [2, 1.5], [2.5, 1.5],
    [3, 1.5], [3.5, 1.5], [4, 1.5], [4, 1], [5, 1]]);
assert.equal(stitched.travel(path), 5);
assert.equal(surface.values[10], 1);
assert.equal(stitched.readPath(stitched.trace(first, [last], new Set([17])), first, last), undefined);
assert.deepEqual(stitched.readPath(stitched.trace(first, [first]), first, first), [first]);

const macroRoutes = [{ routeId: 'route', fromRegion: 'left', toRegion: 'right', type: 'mixed' }];
const leg = { fromLandCellIndex: 1, toLandCellIndex: 5, fromWaterCellIndex: first, toWaterCellIndex: last,
    vertices: path, travelMacroCells: 5 };
const geography = { macroSeed: 42, worldBounds, continentalCrust: { landRuns },
    regionalArchipelago: { grid, elevationRaster: macro.encodeRegionalElevation(signed) }, macroRoutes,
    marineGeometryVersion: 2, marineRouteGeometry: [{ routeId: 'route', legs: [leg] }] };
const climate = { storm: surface.values.map((_, i) => Math.floor(i / 7) / 3),
    seasonality: surface.values.map(() => 0.4), seaClusters: [] };
const surveyed = { ...geography, marineRouteSurvey: macro.surveyStitchedMarineGeometry(geography, surface, climate) };
assert.deepEqual(macro.validateMarineRouteGeometry(surveyed), []);
assert.deepEqual(surveyed.marineRouteSurvey.weatherByRoute.map(({ cellVisits, travelMacroCells, seasonalityMean }) =>
    [cellVisits, travelMacroCells, seasonalityMean]), [[8, 5, 0.4]]);
const invalidPaths = [
    { ...leg, vertices: [first, 10, last] },
    { ...leg, vertices: path.slice(0, 2).concat(path.slice(3)) },
    { ...leg, vertices: [first, stitched.offset + 2, last] },
    { ...leg, toLandCellIndex: last },
    { ...leg, travelMacroCells: 4 },
    { ...leg, vertices: [...path].reverse() }
];
for (const invalid of invalidPaths) {
    const bad = { ...surveyed, marineRouteGeometry: [{ routeId: 'route', legs: [invalid] }] };
    assert.throws(() => macro.surveyStitchedMarineGeometry(bad, surface, climate), /dry, disconnected or incompatible/);
    assert(macro.validateMarineRouteGeometry(bad).length);
}
const staleTerrain = signed.slice();
staleTerrain[14] = 2;
const stale = { ...surveyed, regionalArchipelago: { grid, elevationRaster: macro.encodeRegionalElevation(staleTerrain) } };
assert.deepEqual(macro.validateMarineRouteGeometry(stale), ['Stitched marine survey comes from a different surface or route.']);
assert(macro.validateMarineRouteGeometry({ ...surveyed, marineGeometryVersion: 1 }).length);
console.log(JSON.stringify({ legacy, calibratedMidpointStorm: surveyed.marineRouteSurvey.weatherByRoute[0].stormMean,
    exactWaterLength: 5, testedInvalidLegs: invalidPaths.length, stale: true, exactClosure: true, sharedTerminal: true }));
