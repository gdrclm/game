'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { mkdirSync, writeFileSync } = require('node:fs');
const { join, resolve } = require('node:path');
const args = process.argv.slice(2);
function option(name) {
    const i = args.indexOf(name);
    if (i < 0) return undefined;
    const [, value] = args.splice(i, 2);
    assert(value);
    return value;
}
const baseline = option('--baseline');
const maps = option('--maps');
const inventory = option('--water-inventory');
const switches = new Set(args.filter(value => value.startsWith('--')));
const seeds = args.filter(value => !switches.has(value)).map(value => {
    assert(/^\d+$/.test(value) && Number(value) <= 0xffffffff);
    return Number(value);
});
assert(seeds.length && [...switches].every(key => ['--repeat', '--without-routes', '--first-datum'].includes(key)));
if (maps) mkdirSync(maps, { recursive: true });

const loader = baseline ? resolve(baseline, 'js/worldgen/foundation/node.cjs') : '../js/worldgen/foundation/node.cjs';
const { worldgenMacro: macro, worldgenFoundation } = require(loader).loadWorldGen();
if (inventory) require('./submarine-water-inventory.cjs').installInventoryIntervention(macro, Number(inventory));
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
if (switches.has('--first-datum')) {
    macro.selectContinentalShoreline = (values, bounds, percentile) => {
        const sorted = values.slice().sort((a, b) => a - b);
        const cutoff = sorted[Math.floor((sorted.length - 1) * percentile)];
        const land = values.map(value => Number(value > cutoff));
        const minimum = macro.getContinentMinimumSize(land.length);
        const majorSizes = macro.collectLandWaterComponents(land, bounds.width, bounds.height, 1)
            .map(body => body.cellCount).filter(size => size >= minimum).sort((a, b) => b - a);
        return { cutoff, land, percentile, attempts: [{ cutoff, percentile, majorSizes }] };
    };
}
let observation;
let rasters;
const original = macro.buildMacroGeographyPackage;
macro.buildMacroGeographyPackage = input => {
    const geography = original(input);
    const relief = input.reliefElevation.outputs.fields;
    const marine = input.marineCarving.outputs.fields;
    const tectonics = input.tectonicSkeleton.outputs.fields;
    const climate = input.climateEnvelope.outputs.fields;
    const { width, height, values: signed } = marine.finalRelativeElevationField;
    const { seaLevelModel, crustReliefTrace } = relief.seaLevelAppliedElevationField;
    const { regionalGeography: regional, surface } = input.regionalArchipelago || {};
    const drainage = input.finalDrainage;
    const graph = input.connectivityGraph.outputs.intermediateOutputs;
    const hydro = { landCells: drainage.summary.landCellCount, receivers: drainage.summary.landCellsByReceiver,
        outlets: drainage.outlets.length, maxContributors: drainage.contributingCells.reduce((a, b) => Math.max(a, b), 0) };
    for (const [cell, next] of drainage.downstreamCellIndices.entries()) {
        if (next >= 0) assert(signed[cell] > Math.max(0, signed[next]));
    }
    assert.equal(drainage.outlets.reduce((total, outlet) => total + outlet.contributingCells, 0), hydro.landCells);
    const marineChanged = signed.filter((value, cell) => value !== marine.preMarineRelativeElevationField.values[cell]).length;
    const margin = marine.finalSurfaceOriginField;
    observation = {
        phases: { tectonics: hash(tectonics), material: geography.continentalCrust?.reliefResponse,
            precursor: hash(marine.preMarineRelativeElevationField.values), final: hash(signed), climate: hash(climate.wetnessField),
            drainage: hash(drainage) },
        macro: { datum: seaLevelModel.seaLevelThreshold, initialDatum: seaLevelModel.shorelineAttempts[0]?.cutoff,
            equivalentDepth: seaLevelModel.shorelineAttempts[0]?.physicalEquivalentDepth,
            attemptedLevels: seaLevelModel.shorelineAttempts.length, initialBodies: seaLevelModel.shorelineAttempts[0]?.majorSizes,
            continentCount: geography.continents.length, marineChanged, hydro,
            isolatedInlandWater: geography.isolatedInlandWater,
            marineClimate: geography.climateBands.filter(row => row.marineSource),
            routes: geography.marineRouteGeometry?.length ?? 0, routeGeometryHash: hash(geography.marineRouteGeometry ?? []),
            chokepoints: geography.chokepoints.length,
            twoSupportedBodies: macro.evaluateContinentalCrust(geography.continentalCrust, 0.5).hasTwoContinentalBodies }
    };
    if (regional) {
        const project = macro.measureRegionalWaterProjection?.(surface, width);
        const continuity = regional.continuityEvidence;
        const restoredCuts = new Map(regional.islandRecords.map(row => [row.islandId, row.physicalOrigin.restoredSeparationPath]));
        const regionHash = hash(regional.elevationRaster);
        observation.regional = { hash: regionHash, bodies: regional.islandRecords.length,
            capacity: macro.measureRegionalIslandEligibility(regional, [0.25])[0].largestConnectedEligibleCount,
            cutWitnesses: continuity.map(row => [row.islandId, row.mechanism, restoredCuts.get(row.islandId)]),
            restoredSeparationCells: regional.processAttempts.reduce((n, attempt) => n + (attempt.restoredSeparationCells ?? 0), 0),
            seaSteps: project && { blocked: project.blocked.size, detours: project.detourCount, inlandAnchors: project.closedLandfalls.size },
            wave: surface.waveLowering && { active: surface.waveLowering.reduce((n, value) => n + Number(value > 0), 0),
                mean: surface.waveLowering.reduce((n, value) => n + value, 0) / surface.waveLowering.length } };
        if (switches.has('--without-routes')) {
            const filtered = { ...input.connectivityGraph, outputs: { ...input.connectivityGraph.outputs, intermediateOutputs: {
                ...graph, seaConnectivityGraph: { ...graph.seaConnectivityGraph, edges: [] }
            } } };
            const without = macro.buildRegionalArchipelago({ ...input, connectivityGraph: filtered });
            observation.regional.routeAblation = { hash: hash(without.regionalGeography.elevationRaster),
                bodies: without.regionalGeography.islandRecords.length,
                capacity: macro.measureRegionalIslandEligibility(without.regionalGeography, [0.25])[0].largestConnectedEligibleCount,
                sameSources: hash(surface.inherited) === hash(without.surface.inherited)
                    && hash(surface.vents) === hash(without.surface.vents) };
        }
    }
    if (maps) {
        rasters = { width, height, signed, preMarine: marine.preMarineRelativeElevationField.values,
            initial: relief.macroElevationField.initialSubmarineElevationValues, deformed: crustReliefTrace?.deformed,
            respondsToMaterial: crustReliefTrace?.responded, marineOrigins: margin?.values,
            fault: tectonics.fractureMaskField.values, temperature: climate.temperatureColdLoadField.values,
            wetness: climate.wetnessField.values, flow: drainage.contributingCells, receivers: drainage.outlets,
            paths: graph.seaConnectivityGraph.edges.map(edge => edge.waterPathCellIndices).filter(Boolean),
            grid: surface?.grid, inherited: surface && Array.from(surface.inherited), regional: surface && Array.from(surface.signed),
            beforeWave: surface?.beforeWave && Array.from(surface.beforeWave),
            wave: surface?.waveLowering && Array.from(surface.waveLowering) };
    }
    return geography;
};

function run(seed) {
    observation = rasters = undefined;
    try {
        const result = worldgenFoundation.runWorldGenFoundation(seed);
        return { seed, exported: true, observation, hashes: ['phase0', 'phase1', 'phase2'].map(key => hash(result[key])) };
    } catch (error) {
        if (!error.phase || (!observation && !inventory)) throw error;
        return { seed, exported: false, phase: error.phase, reason: error.message, observation,
            checks: Object.values(error.evidence?.phase2Report || {}).flatMap(row => row?.checks || [])
                .filter(row => row.status !== 'pass').map(row => [row.checkId, row.details]) };
    }
}

for (const seed of seeds) {
    const first = run(seed);
    if (switches.has('--repeat')) {
        assert.deepEqual(run(seed), first);
        first.deterministic = true;
    }
    if (maps) writeFileSync(join(maps, `${seed}.json`), JSON.stringify({ ...first, rasters }));
    console.log(JSON.stringify(first));
}
