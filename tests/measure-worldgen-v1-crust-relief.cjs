'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { mkdirSync, writeFileSync } = require('node:fs');
const { join, resolve } = require('node:path');

const args = process.argv.slice(2);
function option(name) {
    const index = args.indexOf(name);
    if (index < 0) return undefined;
    const [, value] = args.splice(index, 2);
    assert(value, `Expected a value for ${name}`);
    return value;
}
const maps = option('--maps');
const baseline = option('--baseline');
const material = option('--material');
const repeat = args.includes('--repeat');
const seeds = args.filter(value => value !== '--repeat');
assert(seeds.length && seeds.every(value => /^\d+$/.test(value) && Number(value) <= 0xffffffff), 'Expected uint32 seeds');
assert(!material || ['neutral', 'invert'].includes(material));
if (maps) mkdirSync(maps, { recursive: true });

const loader = baseline ? resolve(baseline, 'js/worldgen/foundation/node.cjs') : '../js/worldgen/foundation/node.cjs';
const { worldgenMacro: macro, worldgenFoundation } = require(loader).loadWorldGen();
const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
if (material) {
    const natural = macro.sampleContinentalCrust;
    macro.sampleContinentalCrust = carrier => natural(carrier).map(value => material === 'neutral' ? 0.5 : 1 - value);
}

let spatial;
let map;
const build = macro.buildMacroGeographyPackage;
macro.buildMacroGeographyPackage = input => {
    const geography = build(input);
    const { fields } = input.marineCarving.outputs;
    const climate = input.climateEnvelope.outputs.fields;
    const sea = input.reliefElevation.outputs.fields.seaLevelAppliedElevationField;
    const bed = fields.finalRelativeElevationField;
    const land = bed.values.map(value => Number(value > 0));
    const { continentalCrust: crust, regionalArchipelago: region } = geography;
    const modelData = input.tectonicSkeleton.outputs.fields;
    const familyData = region?.islandRecords.map(row => ({
        id: row.islandId, area: row.areaMacroCellUnits, perimeter: row.shoreLengthMacroCellUnits,
        slope: row.meanSlopePerMacroCell, anchor: row.anchor, source: row.physicalOrigin.parentPeakCell,
        mechanism: row.physicalOrigin.mechanism, primaryVentId: row.physicalOrigin.primaryRegionalVentId,
        nearshoreDepth: row.nearshoreDepth.mean
    }));
    spatial = {
        signed: hash(bed), topology: hash(land), landCells: land.reduce((sum, cell) => sum + cell, 0),
        macroShorelineDatum: sea.seaLevelModel.seaLevelThreshold,
        tectonics: hash(modelData), contact: geography.plateContactProvenance.model,
        crust: { supportSources: hash(crust.sources), response: crust.reliefResponse, bodies: crust.bodies,
            twoSupportedBodies: macro.evaluateContinentalCrust(crust, 0.5).hasTwoContinentalBodies },
        drainage: hash(input.finalDrainage), localWater: hash(geography.environmentalCoverage.localWater),
        basinCount: geography.riverBasins.length, seaCount: geography.seaRegions.length, mountainCount: geography.mountainSystems.length,
        routeCount: geography.marineRouteGeometry.length, routes: hash(geography.marineRouteGeometry),
        storm: hash(climate.stormCorridorField), wetness: hash(climate.wetnessField), seasonality: hash(climate.seasonalityField),
        ...(region && { regionRaster: hash(region.elevationRaster),
            capacity: macro.measureRegionalIslandEligibility(region, [0.125, 0.25, 0.5, 1]),
            continuity: region.continuityEvidence, volcanicFamilies: [...new Set(familyData
                .filter(row => row.mechanism === 'volcanic_satellite').map(row => row.source))].length,
            islandCount: region.islandRecords.length })
    };
    if (maps) map = { width: bed.width, height: bed.height, bed: bed.values,
        initialSubmarine: input.reliefElevation.outputs.fields.macroElevationField.initialSubmarineElevationValues,
        preWater: sea.crustReliefTrace?.responded, unrelaxedBed: sea.crustReliefTrace?.inheritedBlend,
        preMarine: fields.preMarineRelativeElevationField.values, offshoreRise: sea.hotspotUpliftValues,
        regionGrid: region?.grid, regionalElevation: region && [...input.regionalArchipelago.surface.signed],
        familyData, footprints: region?.islandRecords.map(row => ({ id: row.islandId, runs: row.landRuns,
            witness: row.physicalOrigin.restoredSeparationPath })),
        parentPeaks: region?.sourcePeaks, vents: region?.sourceVents };
    return geography;
};

function inspect(seed) {
    spatial = map = undefined;
    try {
        const result = worldgenFoundation.runWorldGenFoundation(seed);
        const { pressureFieldPackage, environmentalRhythmPackage } = result.phase2;
        const packaged = result.phase1.macroGeographyPackage;
        const { reliefResponse, ...legacyCrust } = packaged.continentalCrust;
        return { seed, exported: true, spatial,
            hashes: { phase0: hash(result.phase0), phase1: hash(result.phase1), phase2: hash(result.phase2),
                legacyPhase1: hash({ ...result.phase1, macroGeographyPackage: { ...packaged, continentalCrust: legacyCrust } }) },
            pressure: hash(pressureFieldPackage.domains), rhythm: hash(environmentalRhythmPackage.domains),
            recovery: environmentalRhythmPackage.synthesized.recoveryProfile.summary.mean };
    } catch (error) {
        return { seed, exported: false, phase: error.phase, reason: error.message, spatial,
            phase2Checks: Object.values(error.evidence?.phase2Report || {}).flatMap(row => row?.checks || [])
                .filter(row => row.status !== 'pass').map(({ checkId, status, details }) => ({ checkId, status, details })) };
    }
}

for (const seed of seeds.map(Number)) {
    const row = inspect(seed);
    if (repeat) assert.deepEqual(inspect(seed), row);
    if (maps) writeFileSync(join(maps, `${seed}.json`), JSON.stringify({ ...row, map }));
    console.log(JSON.stringify({ ...row, ...(repeat && { deterministic: true }) }));
}
