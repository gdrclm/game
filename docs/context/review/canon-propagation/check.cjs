'use strict';
// Read-only causal probes. Never serialize a counterfactual as a canonical world.
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { loadWorldGen } = require('../../../../js/worldgen/foundation/node.cjs');
const {worldgenPhase0: p, worldgenMacro: m} = loadWorldGen();
const prior = require('../tone-isolation/results.json');
const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const changes = (a,b) => {
    assert.equal(a.length, b.length);
    return Array.from(a.keys()).filter(i => a[i] !== b[i]);
};

// Reuse the frozen stream map. Move a single normalized circumstance at its consumer,
// without manufacturing a new valid Phase 0 export or re-keying the other namespaces.
function observe(frozen, delta = 0) {
    const { phase0Bundle, phase1SafeSummaryBundle } = frozen;
    const profile = m.intakeMasterConstraints(phase1SafeSummaryBundle);
    const constraints = m.normalizePhase1SeedConstraints(profile);
    const macroSeed = phase0Bundle.worldSubSeedMap.macroGeographySeed;
    assert.equal(profile.macroSeed, macroSeed);
    const environmentalVolatility = constraints.environmentalVolatility + delta;
    assert(environmentalVolatility <= 1);
    let coverage, terrain, climate, fracture;
    const build = m.buildMacroGeographyPackage, assemble = m.buildEnvironmentalCoverage;
    m.buildMacroGeographyPackage = input => {
        terrain = input.marineCarving.outputs.fields;
        climate = input.climateEnvelope.outputs.fields;
        fracture = input.tectonicSkeleton.outputs.fields.fractureMaskField.values;
        return build(input);
    };
    m.buildEnvironmentalCoverage = input => { coverage = input; return assemble(input); };
    try {
        const {macroGeographyPackage: g} = m.generateMacroGeographyEndToEnd({
            macroSeed, macroSeedProfile: {...profile, environmentalVolatility},
            phase1Constraints: {...constraints, environmentalVolatility},
            useObservedPlateContacts: true, independentSeaLevel: true,
            includeDebugArtifacts: false, attachDebugToPackage: false
        });
        return { g, coverage, terrain, climate, fracture, environmentalVolatility };
    } finally {
        m.buildMacroGeographyPackage = build;
        m.buildEnvironmentalCoverage = assemble;
    }
}

function climateProbe(frozen, start) {
    const changed = observe(frozen, .10);
    const original = observe(frozen);
    for (const q of [changed,original]) {
        assert.deepEqual(q.g.plates, start.g.plates);
        assert.deepEqual(q.fracture,start.fracture);
        assert.deepEqual(q.terrain.finalRelativeElevationField.values,start.terrain.finalRelativeElevationField.values);
        assert.deepEqual(q.g.continentalCrust,start.g.continentalCrust);
    }
    assert.equal(digest(original.g),digest(start.g));
    const state = q => ({
        volatility: q.environmentalVolatility, storm: digest(q.climate.stormCorridorField.values),
        regional: digest(q.g.regionalArchipelago.elevationRaster),
        routeWeather: digest(q.g.marineRouteSurvey.weatherByRoute), geography: digest(q.g)
    });
    const before = state(start), after = state(changed);
    assert.deepEqual(state(original), before);
    for (const key of ['storm','regional','routeWeather']) assert.notEqual(before[key],after[key]);
    return { before, after };
}

// Choose by upstream conditions only. No ranking by the resulting changes or by admission.
function crossing(z, width, drainage) {
    const candidates = [];
    const units = h => Math.round(h * 1e6);
    const toSea = new Set(drainage.outlets.filter(o => o.receiver === 'ocean').map(o => o.outletCellIndex));
    for (let i = width; i < z.length-width; i++) {
        const next = drainage.downstreamCellIndices[i], area = drainage.contributingCells[i];
        if (area < 2 || !toSea.has(drainage.terminalLandCellIndices[i]) ||
            i % width === 0 || i % width === width-1 || ![1,width].includes(Math.abs(i-next))) continue;
        const low = Math.min(...[1,-1,width,-width,width+1,width-1,1-width,-1-width].map(d => z[i+d]));
        const gap = units(z[i])-units(low);
        if (low <= 1e-6 || low !== z[next] || gap < 2) continue;
        candidates.push({ cell: i, next, gap, area, sill: units(low) });
    }
    assert(candidates.length);
    candidates.sort((a,b) => a.gap-b.gap || b.area-a.area || a.cell-b.cell);
    return { count: candidates.length, ...candidates[0] };
}

function terrainProbe({g, coverage, terrain, climate}) {
    const surface = terrain.finalRelativeElevationField, {values: z,width} = surface;
    const wetness = climate.wetnessField.values, seasonality = climate.seasonalityField.values;
    const stateHash = () => digest([z,wetness,seasonality,coverage.wind,coverage.mask]);
    const initialHash = stateHash();
    function route(signed) {
        const d = m.buildFinalDrainage({...surface, values:signed},terrain.macroSeafloorFormField,wetness);
        const water = m.measureLocalWater({signed,width,drainage:d,wetness,seasonality});
        const e = m.buildEnvironmentalCoverage({...coverage,localWater:water});
        assert.deepEqual(m.validateEnvironmentalCoverage({...g,environmentalCoverage:e}), []);
        assert.equal(d.outlets.reduce((sum,o) => sum + o.contributingCells,0),d.summary.landCellCount);
        for (const key of ['climateBands','riverBasins','reliefRegions']) assert.deepEqual(e[key],g.environmentalCoverage[key]);
        return { d, water, e };
    }
    const base = route(z);
    assert.deepEqual(base.e,g.environmentalCoverage);
    const choice = crossing(z,width,base.d);
    const {cell,sill} = choice;
    function vary(units) {
        const signed = z.slice();
        signed[cell] = units / 1e6;
        assert(signed[cell] > 0);
        assert.deepEqual(changes(z,signed),[cell]);
        return route(signed);
    }
    const above = vary(sill+1), below = vary(sill-1);
    const terminal = s => s.water.terminal[cell];
    assert.equal(above.d.downstreamCellIndices[cell],choice.next);
    assert.equal(below.d.downstreamCellIndices[cell],-1);
    assert.equal(above.water.branches.get(terminal(above)).receiver,'ocean');
    assert.equal(below.water.branches.get(terminal(below)).receiver,'local_depression');
    const diffRows = (a,b) => Object.keys(a).flatMap(id => {
        const fields = Object.keys(a[id]).filter(k => a[id][k] !== b[id][k]);
        return fields.length ? [{id, fields:Object.fromEntries(fields.map(k => [k,[a[id][k],b[id][k]]]))}] : [];
    });
    function compare(a,b) {
        const edges = changes(a.d.downstreamCellIndices,b.d.downstreamCellIndices);
        const rerouted = changes(a.water.terminal,b.water.terminal);
        const edgeSet = new Set(edges);
        // Any changed terminal must have encountered a changed edge on its old path.
        for (const i of rerouted) {
            let at = i;
            while (at >= 0 && !edgeSet.has(at)) at = a.d.downstreamCellIndices[at];
            assert(edgeSet.has(at));
        }
        const receiver = (s,i) => s.water.branches.get(s.water.terminal[i]).receiver;
        const differentReceiver = rerouted.filter(i => receiver(a,i) !== receiver(b,i));
        assert.deepEqual(a.water.input,b.water.input);
        assert.deepEqual(a.water.lowInput,b.water.lowInput);
        return { edges, rerouted, differentReceiver, flowChanges:changes(a.water.flow,b.water.flow),
            sourceChanges:changes(a.water.hasSource,b.water.hasSource),
            accessChanges:changes(a.water.sourceCell,b.water.sourceCell),
            waterByRegion:diffRows(a.e.localWater.reliefRegions,b.e.localWater.reliefRegions),
            refugeByRegion:diffRows(a.e.reliefRefuges.regions,b.e.reliefRefuges.regions) };
    }
    const across = compare(above,below);
    // On these controls a single edge switches. Reconstruct the affected area
    // and downstream transfer independently of the aggregate region statistics.
    assert.deepEqual(across.edges,[cell]);
    const inputCells = below.d.terminalLandCellIndices.flatMap((end,i) => end === cell ? [i] : []);
    assert.deepEqual(across.differentReceiver,inputCells);
    assert.equal(inputCells.length,above.d.contributingCells[cell]);
    const path = [];
    for (let at=choice.next; at>=0 && z[at]>0; at=above.d.downstreamCellIndices[at]) {
        assert(path.length < z.length);
        path.push(at);
    }
    const input = inputCells.reduce((sum,i) => sum + wetness[i],0);
    const pathSet = new Set(path);
    for (let i=0; i<z.length; i++) {
        const loss = above.water.flow[i] - below.water.flow[i];
        assert(Math.abs(loss - (pathSet.has(i) ? input : 0)) < 1e-12);
    }
    const tributaries = state => state.d.downstreamCellIndices.flatMap((target,i) =>
        target === choice.next && state.water.flow[i] > 0 ? [i] : []);
    const sources = [above,below].map(state => ({ tributaries:tributaries(state),
        nextIsSource:state.water.hasSource[choice.next], served:state.water.areaServed[choice.next] }));
    if (input === 0) {
        assert.deepEqual(across.flowChanges,[]);
        assert.deepEqual(across.sourceChanges,[]);
        assert.deepEqual(across.accessChanges,[]);
    } else {
        assert.deepEqual(across.sourceChanges,[choice.next]);
        assert.equal(sources[0].tributaries.length,2);
        assert.equal(sources[1].tributaries.length,1);
        assert(across.accessChanges.length > 0);
        assert(across.accessChanges.every(i => above.water.sourceCell[i] === choice.next));
    }
    assert(across.differentReceiver.length > across.edges.length);
    assert(across.differentReceiver.length < base.d.summary.landCellCount);
    const branch = s => s.e.localWater.branches.find(b => b.outletCellIndex === terminal(s));
    assert.deepEqual(route(z),base);
    assert.equal(stateHash(),initialHash);
    return { choice, input, path, sources, original:z[cell], land:base.d.summary.landCellCount,
        above:branch(above),below:branch(below), fromOriginalToAbove:compare(base,above), across };
}

const log = {};
for (const [seed, label] of [[2027808484,'original'],[1168653571,'control']]) {
    const frozen = p.createPhase0OrchestrationAdapter().run(seed).outputs;
    const anchor = digest(frozen), streams = frozen.phase0Bundle.worldSubSeedMap;
    assert(Object.isFrozen(streams));
    assert.deepEqual(streams,prior.derivation.results[label].historical.map);
    const start = observe(frozen);
    const geography = digest(start.g);
    assert.equal(geography,prior.historical[label].package);
    const terrain = terrainProbe(start);
    const climate = label === 'original' ? climateProbe(frozen,start) : undefined;
    assert.equal(digest(start.g),geography);
    assert.equal(digest(frozen),anchor);
    log[seed] = { streams:digest(streams), geography, terrain, climate };
}
if (process.argv[2] === '--check') {
    assert.deepEqual(JSON.parse(JSON.stringify(log)), JSON.parse(require('node:fs').readFileSync(__dirname + '/results.json','utf8')));
    console.log('Phase 0–1 propagation replay matched.');
} else console.log(JSON.stringify(log,null,2));
