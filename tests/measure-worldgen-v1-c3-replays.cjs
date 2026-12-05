'use strict';

const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const { join } = require('node:path');
const previous = require('../docs/context/review/f8t/closure/independent-datum/independent-geology-water-verification.json');

const [cohort, shardArg, shardCountArg] = process.argv.slice(2);
const shard = Number(shardArg);
const shardCount = Number(shardCountArg);
assert(Number.isSafeInteger(shard) && Number.isSafeInteger(shardCount) && shard >= 0 && shard < shardCount);
const known = Object.keys(previous.cases).map(Number);
assert.equal(known.length, 301);
const history = new Set([...known, ...Object.keys(previous.freshCases).map(Number)]);
function stratified(namespace, count) {
    const range = 2 ** 32 / count;
    const seeds = Array.from({ length: count }, (_, i) => {
        const digest = createHash('sha256').update(`${namespace}/${i}`).digest();
        return i * range + (digest.readUInt32BE(0) & (range - 1));
    });
    assert.equal(new Set(seeds).size, count);
    return seeds;
}
const fresh = stratified('Paths/F8/C3/RegionalTransectsHoldout/v1', 16);
const locality = stratified('Paths/F8/C3/ContinentalLocalityPositive/v2', 512);
assert(fresh.every(seed => !history.has(seed)));
assert(locality.every(seed => !history.has(seed) && !fresh.includes(seed)));
const seeds = { known, fresh, locality }[cohort];
assert(seeds, 'Expected known, fresh or locality cohort.');
const assigned = seeds.filter((_, index) => index % shardCount === shard);

function findLocalRecovery(seeds) {
    const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');
    const { verifyLocalRecovery } = require('./worldgen-v1-recovery.cjs');
    const { worldgenMacro: macro, worldgenFoundation: foundation, worldgenPhase2: phase2 } = loadWorldGen();
    const generate = macro.generateMacroGeographyEndToEnd;
    macro.generateMacroGeographyEndToEnd = input => generate({ ...input,
        useObservedPlateContacts: true, independentSeaLevel: true });
    const measureRegion = macro.buildRegionalArchipelago;
    const earlyEvidence = new Error('This observation cannot supply joint positive coverage.');
    let row;
    macro.buildRegionalArchipelago = input => {
        const bed = input.marineCarving.outputs.fields.finalRelativeElevationField;
        const crust = macro.publishContinentalCrust(input.continentalCrust, bed);
        if (!macro.evaluateContinentalCrust(crust, 0.5).hasTwoContinentalBodies) {
            row.probe = 'insufficient_continental_support';
            throw earlyEvidence;
        }
        const region = measureRegion(input);
        row.islandCapacity = region && macro.measureRegionalIslandEligibility(region.regionalGeography, [0.25])[0]
            .largestConnectedEligibleCount;
        if (!(row.islandCapacity >= 30)) {
            row.probe = 'insufficient_connected_islands';
            throw earlyEvidence;
        }
        return region;
    };
    for (const seed of seeds) {
        row = { i: locality.indexOf(seed), seed };
        try {
            const world = foundation.runWorldGenFoundation(seed);
            const geography = world.phase1.macroGeographyPackage;
            row.exported = true;
            row.mountains = geography.mountainSystems.length;
            row.chokepoints = geography.chokepoints.length;
            row.zones = geography.isolatedZones.filter(zone => zone.continentIds?.length && zone.reliefRegionIds?.length)
                .map(zone => [zone.zoneId, zone.continentIds, zone.reliefRegionIds]);
            if (row.zones.length) {
                try {
                    row.locality = verifyLocalRecovery(phase2, world);
                } catch (error) {
                    row.localityFailure = error.message;
                }
            }
        } catch (error) {
            if (error.cause !== earlyEvidence) row.generationFailure = error.message;
        }
        console.log(JSON.stringify(row));
    }
}

if (cohort === 'locality') {
    findLocalRecovery(assigned);
} else {
    const script = join(__dirname, 'measure-worldgen-v1-causal-reconciliation.cjs');
    const options = ['--candidate', 'joint', ...(cohort === 'fresh' ? ['--repeat'] : [])];
    for (let i = 0; i < assigned.length; i += 5) {
        const result = spawnSync(process.execPath, [script, ...options, ...assigned.slice(i, i + 5).map(String)], { stdio: 'inherit' });
        if (result.status !== 0) throw result.error || new Error(`Replay batch ${i} exited with status ${result.status}`);
    }
}
