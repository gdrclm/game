'use strict';

const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const { join } = require('node:path');
const previous = require('../docs/context/review/f8t/closure/independent-datum/independent-geology-water-verification.json');
const { assertC3MandatoryOutcome } = require('./worldgen-v1-c3-dispositions.cjs');

const [cohort, shardArg, shardCountArg] = process.argv.slice(2);
const shard = Number(shardArg);
const shardCount = Number(shardCountArg);
assert(Number.isSafeInteger(shard) && Number.isSafeInteger(shardCount) && shard >= 0 && shard < shardCount);
const known = Object.keys(previous.cases).map(Number);
assert.equal(known.length, 301);
const initialFresh = previous.freshPlan.seeds.map(Number);
assert.deepEqual(initialFresh.slice().sort((a, b) => a - b), Object.keys(previous.freshCases).map(Number));
const history = new Set([...known, ...initialFresh]);
assert.equal(history.size, 317);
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
const serialHoldout = stratified('Paths/F8/C3/SerialPassageHoldout/v1', 16);
const mainlandStructure = stratified('Paths/F8/C3/MultipleMainlandSegments/v1', 1024);
assert(fresh.every(seed => !history.has(seed)));
assert(locality.every(seed => !history.has(seed) && !fresh.includes(seed)));
assert(serialHoldout.every(seed => !history.has(seed) && !fresh.includes(seed) && !locality.includes(seed)));
assert(mainlandStructure.every(seed => !history.has(seed) && !fresh.includes(seed)
    && !locality.includes(seed) && !serialHoldout.includes(seed)));
const strategicHoldout = stratified('Paths/F8/C3/MeasuredPortRolesHoldout/v1', 16);
const previouslyAttempted = new Set([...history, ...fresh, ...serialHoldout, ...locality, ...mainlandStructure]);
assert(strategicHoldout.every(seed => !previouslyAttempted.has(seed)));
const adoptionHoldout = stratified('Paths/F8/C3/VersionedAdoptionHoldout/v1', 16);
const replayHistory = new Set([...history, ...fresh, ...serialHoldout, ...strategicHoldout]);
assert.equal(replayHistory.size, 365);
assert(adoptionHoldout.every(seed => !replayHistory.has(seed) && !previouslyAttempted.has(seed)));
const admissionHoldout = stratified('Paths/F8/WorldSelection/AdmissionHoldout/v1', 16);
assert(admissionHoldout.every(seed => !previouslyAttempted.has(seed) && !replayHistory.has(seed) && !adoptionHoldout.includes(seed)));
const pinned = require('../docs/context/review/f8t/closure/independent-datum/c3-adoption-verification.json');
const previousHoldout = require('../docs/context/review/retry/previous-holdout.json');
const priorSelection = require('../docs/context/review/selection/attempts.json');
const retryControls = [1205520015, 1013904284, 4083170950, 2638811423];
const retryHoldout = stratified('Paths/WorldSelection/GameplayRetryHoldout/v1', 16);
const observed = new Set([...previouslyAttempted, ...replayHistory, ...admissionHoldout, ...adoptionHoldout,
    ...retryControls, ...Object.values(priorSelection).flat().flatMap(log => log.attempts.map(row => row.seed))]);
assert(retryHoldout.every(seed => !observed.has(seed)));
const transportControls = [3224355349, 1007421140, 3289041870, 424999842, 4267626835];
const seeds = { known, initialFresh, fresh, serialHoldout, strategicHoldout, adoptionHoldout, transportControls,
    admissionHoldout, retryHoldout, retryControls, locality, mainlandStructure }[cohort];
assert(seeds, 'Unknown C3 replay cohort.');
const assigned = seeds.filter((_, index) => index % shardCount === shard);

function countSegments(rows) {
    const counts = {};
    for (const { continentId } of rows) {
        counts[continentId] = (counts[continentId] || 0) + 1;
    }
    return counts;
}

function findLocalRecovery(seeds, requireMultipleSegments) {
    const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');
    const { verifyLocalRecovery } = require('./worldgen-v1-recovery.cjs');
    const { worldgenMacro: macro, worldgenFoundation: foundation, worldgenPhase2: phase2 } = loadWorldGen();
    const generate = macro.generateMacroGeographyEndToEnd;
    macro.generateMacroGeographyEndToEnd = input => generate({ ...input,
        useObservedPlateContacts: true, independentSeaLevel: true });
    const measureRegion = macro.buildRegionalArchipelago;
    const assembleGeography = macro.buildMacroGeographyPackage;
    const earlyEvidence = new Error('This observation cannot supply joint positive coverage.');
    let row;
    macro.buildRegionalArchipelago = input => {
        const bed = input.marineCarving.outputs.fields.finalRelativeElevationField;
        const crust = macro.publishContinentalCrust(input.continentalCrust, bed);
        if (!macro.evaluateContinentalCrust(crust, 0.5).hasTwoContinentalBodies) {
            row.probe = 'insufficient_continental_support';
            throw earlyEvidence;
        }
        if (requireMultipleSegments) {
            const { regionalSegments } = input.continentalCohesion.outputs.intermediateOutputs.regionalSegmentationAnalysis;
            if (Object.values(countSegments(regionalSegments)).every(count => count < 2)) {
                row.probe = 'no_continent_with_multiple_inland_segments';
                throw earlyEvidence;
            }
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
    macro.buildMacroGeographyPackage = input => {
        const { nodes } = input.connectivityGraph.outputs.intermediateOutputs.landConnectivityGraph;
        const { isolationAnalysis, isolatedZones } = input.isolationPeriphery.outputs.intermediateOutputs;
        const coastal = nodes.filter(node => node.continentId && node.nodeType === 'coastal_terminal');
        const mainland = nodes.filter(node => node.continentId && node.nodeType === 'inland_region');
        const core = new Set(isolationAnalysis.coreAnchorNodeIds);
        row.landCarrier = {
            segmentsPerContinent: countSegments(mainland),
            inlandNodesOutsideCores: mainland.filter(node => !core.has(node.nodeId)).length,
            mainlandLandfallsWithRelief: coastal.filter(node => node.reliefRegionId).length,
            fallbackUsed: isolatedZones.summary.fallbackUsed
        };
        return assembleGeography(input);
    };
    for (const seed of seeds) {
        row = { i: (requireMultipleSegments ? mainlandStructure : locality).indexOf(seed), seed };
        try {
            const world = foundation.runWorldGenFoundation(seed, { generationVersion: foundation.generationVersions.independent });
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

if (cohort === 'locality' || cohort === 'mainlandStructure') {
    findLocalRecovery(assigned, cohort === 'mainlandStructure');
} else {
    const script = join(__dirname, 'measure-worldgen-v1-causal-reconciliation.cjs');
    const mode = process.env.C3_REPLAY_MODE || 'versioned';
    assert.equal(mode, 'versioned', 'C3 regressions require an explicit historical version.');
    const options = ['--candidate', mode, '--repeat', '--admission', ...(cohort === 'transportControls' ? ['--detail'] : [])];
    for (let i = 0; i < assigned.length; i += 5) {
        const result = spawnSync(process.execPath, [script, ...options, ...assigned.slice(i, i + 5).map(String)], {
            stdio: ['ignore', 'pipe', 'inherit'], encoding: 'utf8', maxBuffer: 8 * 1024 * 1024
        });
        if (result.stdout) process.stdout.write(result.stdout);
        if (result.status !== 0) throw result.error || new Error(`Replay batch ${i} exited with status ${result.status}`);
        for (const line of result.stdout.trim().split('\n')) {
            const row = JSON.parse(line);
            assert.equal(row.generationVersion, 'worldgen-v1-c3');
            assertC3MandatoryOutcome(row);
            assert(row.admission && ['accepted', 'geographic', 'retryable_gameplay'].includes(row.status), row.seed + ': ' + row.reason);
            assert.equal(row.status === 'accepted', row.exported && row.admission.eligible);
            assert.equal(row.admission.connected, row.observation.model.islandCapacity ?? 0);
            assert.deepEqual(row.admission.continents.map(body => body.landCells).sort((a,b) => b-a),
                row.observation.model.finalContinentAreas);
            if (row.status === 'retryable_gameplay') assert(row.decision.verified && row.decision.predicates.length);
            if (!['retryHoldout', 'retryControls'].includes(cohort)) {
                const earlier = (cohort === 'admissionHoldout' ? previousHoldout : pinned.cases[cohort])[row.seed];
                assert.equal(row.exported, earlier.strictExport);
                assert.equal(row.reason, earlier.reason);
                assert.deepEqual(row.observation.hashes, earlier.sourceHashes);
                assert.deepEqual(row.packages, earlier.packageHashes);
            }
        }
    }
}

// Finite CI observation window only. Exercise the real public API; if the
// observer withdraws, record the cancellation, never count it as exhaustion.
async function observeSelection() {
    const { worldgenFoundation: foundation, worldgenRetry: policy } = require('../js/worldgen/foundation/node.cjs').loadWorldGen();
    for (const seed of assigned) {
        const observer = new AbortController();
        const result = await foundation.selectWorld(seed, { generationVersion: foundation.generationVersions.independent, signal: observer.signal,
            onAttempt: (_, count) => { if (count === 64) observer.abort(); } });
        const { world, history, ...selection } = result;
        const attempts = history.flat();
        console.log(JSON.stringify({ selection, attempts }));
        assert.equal(attempts[0].seed, seed);
        assert.equal(new Set(attempts.map(row => row.seed)).size, result.cursor);
        assert.equal(selection.retryPolicy, policy.version);
        assert(attempts.slice(0, -1).every(policy.canRetry));
        const old = priorSelection[cohort]?.find(log => log.requestedSeed === seed);
        if (old) {
            assert.deepEqual(attempts.slice(0, old.cursor).map(row => [row.seed, row.strictExport]),
                old.attempts.map(row => [row.seed, row.strict]));
            if (old.status === 'accepted') assert.equal(selection.effectiveSeed, old.effectiveSeed);
        }
        if (result.status === 'accepted') {
            assert(world.admission.eligible && attempts.at(-1).strictExport);
            assert.equal(attempts.at(-1).seed, result.effectiveSeed);
        } else {
            assert(!world && (result.status === 'cancelled' ||
                (result.status === 'stopped' && !policy.canRetry(attempts.at(-1)))));
            assert(!['execution', 'integrity'].includes(attempts.at(-1).status));
        }
    }
}
if (['admissionHoldout', 'transportControls', 'retryHoldout'].includes(cohort)) {
    observeSelection().catch(error => { console.error(error); process.exitCode = 1; });
}
