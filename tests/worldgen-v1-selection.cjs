'use strict';

const assert = require('node:assert/strict');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');
const { worldgenMacro: m, worldgenAdmission: a, worldgenSelection: s, worldgenFoundation: f } = loadWorldGen();
const versions = f.generationVersions;
const width = 24, height = 8;
const land = Array.from({ length: width * height }, (_, i) =>
    Number(i % width < 10 || i % width >= 14));
const affinity = land.map((_, i) => i % width % 14 < 5 ? 0.6 : 0.5);
const bodies = m.measureContinentalBodies(land, affinity, width, height);
assert.equal(m.getContinentMinimumSize(256 * 128), 819);
assert.deepEqual(bodies.map(row => [row.landCells, row.largestContinentalPatchCells]), [[80, 40], [80, 40]]);
const fragmented = m.measureContinentalBodies(land, land.map((_, i) => i % 2 ? 0.6 : 0.5), width, height);
assert(fragmented.every(row => row.continentalCells === 40 && row.largestContinentalPatchCells === 8));

function fixture({ count = 30, split = false, missingCell = false, small = false, blocked = false, narrow = false } = {}) {
    const grid = { width: 201, height: 17, subdivision: 8, originX: 0, originY: 0 };
    const signed = new Float32Array(grid.width * grid.height).fill(-1);
    const coastalBoundary = new Uint8Array(signed.length).fill(blocked ? 0 : 1);
    for (let i = 0; i < count; i++) {
        const smallBody = small && i === 15;
        for (let y = 0; y < (smallBody || (narrow && !i) ? 2 : 4); y++) {
            for (let x = 0; x < (narrow && !i ? 8 : 4); x++) {
                if (!i && missingCell && !x && !y) continue;
                signed[(y + 6) * grid.width + 3 + x + 6 * i + (i >= 15 ? 6 : 0)] = 1;
            }
        }
    }
    if (split) for (let y = 0; y < grid.height; y++) signed[y * grid.width + 94] = 1;
    const surface = { grid, signed, coastalBoundary, inherited: signed, mechanisms: new Uint8Array(signed.length) };
    const { islandRecords } = m.extractRegionalArchipelagoIslands(surface, { islands: [] },
        { peaks: [{ x: 10, y: 1, radius: 25 }], sourcePlateId: 'p' }, 25);
    const waterNetwork = m.buildRegionalArchipelagoWaterNetwork(islandRecords, surface);
    const region = { grid, islandRecords, waterNetwork, elevationRaster: m.encodeRegionalElevation(signed) };
    return { region, surface };
}
function evaluate({ region, surface }, continents = bodies) {
    return a.evaluate({ macroSeed: 1, minimumLandCells: 12, continents, physicalParents: ['p', 'q'],
        islands: a.measureIslands(region, surface), mountains: ['m'], passages: ['c'], archipelagos: ['a'] }, a.historical);
}
for (const count of [1, 29, 30, 31]) {
    const { region, surface } = fixture({ count });
    const islands = { ...a.measureIslands(region, surface), extent: a.surveyExtent(surface) };
    const dynamic = a.evaluate({ macroSeed: 1, minimumLandCells: 12, continents: bodies, physicalParents: ['p', 'q'],
        islands, mountains: ['m'], passages: ['c'], archipelagos: ['a'] });
    assert.equal(dynamic.extent.emergent, count);
    assert.equal(dynamic.connected, count);
    assert(dynamic.eligible && a.consistent(dynamic));
}
const empty = { macroSeed: 1, minimumLandCells: 12, continents: bodies, physicalParents: [],
    islands: { bodies: [], seas: [] }, mountains: ['m'], passages: ['c'], archipelagos: [] };
const absent = a.evaluate(empty);
assert.equal(absent.reasons[0].code, 'archipelago');
assert(a.consistent(absent));
assert.throws(() => a.evaluate({ ...empty, physicalParents: ['p', 'q'], archipelagos: ['a'] }), /measurement/);
const valid = fixture();
const ok = evaluate(valid);
assert.equal(ok.eligible, true);
assert.equal(ok.connected, 30);
assert.equal(ok.bodies[0].areaCells, 16);
const partial = evaluate(fixture({ missingCell: true }));
assert.equal(partial.connected, 29);
assert(partial.bodies.some(row => row.areaCells === 15 && row.square && row.interior));
assert.equal(partial.reasons[0].code, 'island_capacity');
assert.equal(evaluate(valid, fragmented).reasons[0].code, 'connected_continental_support');
assert.equal(evaluate(valid, bodies.slice(1)).reasons[0].code, 'continent_count');
const separate = fixture({ split: true });
const split = evaluate(separate);
const divided = a.evaluate({ ...split, islands: { bodies: split.bodies, seas: split.seas, extent: a.surveyExtent(separate.surface) } });
assert(divided.eligible && a.consistent(divided));
assert.equal(split.landed, 30);
assert.equal(split.connected, 15);
assert.equal(split.reasons[0].code, 'marine_connectivity');
const blocked = fixture({ blocked: true });
assert.equal(evaluate(blocked).reasons[0].code, 'open_water_landfall');
blocked.region.waterNetwork = valid.region.waterNetwork;
assert.throws(() => evaluate(blocked), /non-marine landfall/);
const falsePort = fixture();
falsePort.region.waterNetwork.landfalls[0].landCell++;
assert.throws(() => evaluate(falsePort), /non-marine landfall/);
const transit = fixture({ small: true });
const measured = evaluate(transit);
assert.equal(measured.connected, 29);
assert.equal(measured.seas[0].transitIds.length, 1);
const [step] = measured.seas[0].transitIds;
assert(transit.region.waterNetwork.links.filter(link => [link.fromIslandId, link.toIslandId].includes(step)).length >= 2);
transit.region.waterNetwork.links = transit.region.waterNetwork.links.filter(link => ![link.fromIslandId, link.toIslandId].includes(step));
assert.throws(() => evaluate(transit), /omits/);

async function verifySearch() {
    const initial = 0xffffffff;
    const seeds = Array.from({ length: 100000 }, (_, i) => s.candidate(initial, i));
    assert.equal(new Set(seeds).size, seeds.length);
    assert.equal(seeds[0], initial);
    assert.equal(s.candidate(initial, 2 ** 32), initial);
    function fixtureSearch(outcome, size = 8) {
        return s.createSelector((seed, { generationVersion }) => {
            const status = outcome(seed);
            return { attempt: { seed, generationVersion, status, strictExport: true, retryPolicy: f.retryPolicy, admission: status === 'accepted' ? ok : partial },
                world: status === 'accepted' ? { seed } : null };
        }, versions, size, (seed, i) => (seed + i) % size);
    }
    const historicalSearch = fixtureSearch(seed => seed === 4 ? 'accepted' : 'geographic');
    const search = (seed, options) => historicalSearch(seed, { generationVersion: versions.independent, ...options, admissionVersion: a.historical });
    const complete = await search(6);
    assert.equal(complete.effectiveSeed, 4);
    assert.deepEqual(complete.history.flat().map(row => row.seed), [6, 7, 0, 1, 2, 3, 4]);
    const control = new AbortController();
    const cancelled = await search(6, { signal: control.signal, onAttempt: (_, i) => { if (i === 5) control.abort(); } });
    assert.equal(cancelled.status, 'cancelled');
    const resume = JSON.parse(JSON.stringify(cancelled));
    assert.deepEqual(await search(6, { resume }), complete);
    await assert.rejects(search(6, { resume, generationVersion: versions.legacy }), /checkpoint/);
    await assert.rejects(search(6, { resume: { ...resume, algorithm: 'other' } }), /checkpoint/);
    resume.history[0][1].seed = 6;
    await assert.rejects(search(6, { resume }), /checkpoint/);
    const exhausted = await fixtureSearch(() => 'geographic', 257)(1, { admissionVersion: a.historical });
    assert.equal(exhausted.status, 'exhausted');
    assert.equal(exhausted.cursor, 257);
    assert.equal(exhausted.history.length, 2);
    for (const kind of ['integrity', 'gameplay', 'execution', 'unknown']) {
        const result = await fixtureSearch(seed => seed === 0 ? kind : 'geographic')(6, { admissionVersion: a.historical });
        assert.equal(result.status, 'stopped');
        assert.equal(result.cursor, 3);
        assert.equal(result.world, null);
    }
    for (const invalid of [-1, 2 ** 32, null, NaN, 1.2, '0']) await assert.rejects(f.selectWorld(invalid), RangeError);
    assert.equal((await f.selectWorld(0, { signal: control.signal })).cursor, 0);
    if (process.argv.includes('--real')) {
        // Seed 0 already fails a semantic minimum. A second, invalid reference
        // must still stop the real selector before any replacement is attempted.
        const generate = m.generateMacroGeographyEndToEnd;
        m.generateMacroGeographyEndToEnd = input => {
            const result = structuredClone(generate(input));
            result.macroGeographyPackage.macroRoutes[0].fromRegion = 'missing-source';
            return result;
        };
        const stopped = await f.selectWorld(0, { generationVersion: versions.independent });
        assert.equal(stopped.cursor, 1);
        assert.equal(stopped.history[0][0].status, 'integrity');
        assert.equal(stopped.history[0][0].admission.continents.length, 1);
        m.generateMacroGeographyEndToEnd = generate;
        for (const seed of [1168653571, 1541067307]) {
            const selected = await f.selectWorld(seed, { generationVersion: versions.independent, onAttempt: row => assert.equal(row.status, 'accepted') });
            assert.equal(selected.effectiveSeed, seed);
            assert.equal(selected.cursor, 1);
        }
    }
    for (const [failure, kind] of [[new Error('I/O'), 'execution'], ['untyped', 'unknown']]) {
        m.generateMacroGeographyEndToEnd = () => { throw failure; };
        const result = await f.selectWorld(42);
        assert.equal(result.history[0][0].status, kind);
        assert.equal(result.cursor, 1);
    }
}
verifySearch().then(() => console.log('Admission and finite-domain selection checks passed.'));
