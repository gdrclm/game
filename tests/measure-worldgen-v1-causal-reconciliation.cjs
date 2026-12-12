'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { mkdirSync, writeFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { capacity, compareInventories, installEarthInventory } = require('./submarine-earth-inventory.cjs');

const args = process.argv.slice(2);
function option(key) {
    const i = args.indexOf(key);
    return i < 0 ? undefined : args.splice(i, 2)[1];
}
const checkout = option('--checkout') ?? '.';
const inventory = option('--inventory');
const contact = option('--contact');
const candidate = option('--candidate');
const maps = option('--maps');
const intervention = option('--mainland-control');
const morphology = process.env.MAINLAND_OBSERVE === '1';
const detailed = args.includes('--detail');
const includeAdmission = args.includes('--admission');
const repeat = args.includes('--repeat');
const localRecovery = args.includes('--local-recovery');
const seeds = args.filter(arg => !['--admission', '--detail', '--repeat', '--local-recovery'].includes(arg)).map(s => {
    assert(/^\d+$/.test(s) && +s <= 0xffffffff);
    return Number(s);
});
const old = require('../docs/context/review/f8t/closure/prompt-05e1c-causal-closure-verification.json');
const missing = old.experiments.C2.stitchedWaterGraph.find(row => row.seed === 3073967311).evidence.stitchedReachability.missing;
const hash = object => createHash('sha256').update(JSON.stringify(object)).digest('hex');
const { worldgenMacro: macro, worldgenFoundation, worldgenPhase2: phase2 } =
    require(resolve(checkout, 'js/worldgen/foundation/node.cjs')).loadWorldGen();
assert(!contact || inventory, 'A fixed contact model is available only for the independent inventory experiment.');
assert(!candidate || (!inventory && ['contacts', 'water', 'joint', 'water-shared', 'versioned', 'default', 'mainland', 'transmission'].includes(candidate)));
if (intervention) {
    assert(morphology && candidate === 'mainland');
    require('./mainland-observer.cjs').intervene(macro, intervention);
}
const generationVersion = candidate === 'transmission' ? worldgenFoundation.generationVersions.transmissionExperiment
    : candidate === 'mainland' ? worldgenFoundation.generationVersions.mainlandExperiment
    : candidate === 'versioned' ? worldgenFoundation.generationVersions.independent
    : candidate === 'default' ? undefined : worldgenFoundation.generationVersions?.legacy;
if (candidate === 'default') assert.equal(worldgenFoundation.defaultGenerationVersion,
    worldgenFoundation.generationVersions.independent);
if (inventory) installEarthInventory(macro, inventory, contact);
if (candidate && !['versioned', 'default', 'mainland', 'transmission'].includes(candidate)) {
    const generate = macro.generateMacroGeographyEndToEnd;
    macro.generateMacroGeographyEndToEnd = input => {
        const study = { ...input, useObservedPlateContacts: candidate === 'contacts' || candidate === 'joint',
            independentSeaLevel: candidate !== 'contacts' };
        if (candidate === 'water-shared') {
            study.tectonicSkeleton = macro.generateSharedFaceTectonicSkeleton(input, macro.generateTectonicSkeleton(input));
        }
        return generate(study);
    };
}
if (maps) mkdirSync(maps, { recursive: true });
let observation, mapData, phase2Data, seed;
const build = macro.buildMacroGeographyPackage;
macro.buildMacroGeographyPackage = input => {
    const g = build(input);
    const relief = input.reliefElevation.outputs.fields.seaLevelAppliedElevationField;
    const { crustReliefTrace, seaLevelModel } = relief;
    const surface = input.marineCarving.outputs.fields.finalRelativeElevationField;
    const signed = surface.values;
    const climate = input.climateEnvelope.outputs.fields;
    const regional = input.regionalArchipelago;
    const graph = input.connectivityGraph.outputs.intermediateOutputs;
    const seaGraph = graph.seaConnectivityGraph;
    const laneNodes = new Map(seaGraph.nodes.map(row => [row.nodeId, row]));
    const storm = g.marineRouteSurvey?.weatherByRoute ?? [];
    const topology = graph.coastalAccessTopology;
    const passages = [...(topology?.islandPassages || []), ...(topology?.coastalInletPassages || [])];
    const lanes = seaGraph.edges.filter(row => row.measuredWaterPath);
    const exactGrid = (detailed || maps) && regional?.surface && macro.createStitchedWaterGrid
        ? macro.createStitchedWaterGrid({ ...surface, threshold: Number.MIN_VALUE }, regional.surface) : null;
    const verifiedWaterPairs = [];
    if (exactGrid) {
        for (const edge of lanes) {
            const { vertices, fromWaterCellIndex, toWaterCellIndex } = edge.measuredWaterPath;
            assert.equal(fromWaterCellIndex, laneNodes.get(edge.fromNodeId)?.waterCellIndex);
            assert.equal(toWaterCellIndex, laneNodes.get(edge.toNodeId)?.waterCellIndex);
            assert.equal(vertices[0], exactGrid.anchors[fromWaterCellIndex]);
            assert.equal(vertices.at(-1), exactGrid.anchors[toWaterCellIndex]);
            assert(vertices.every((cell, i) => exactGrid.wet[cell] && (!i || exactGrid.validEdge(vertices[i - 1], cell))));
            assert.equal(exactGrid.travel(vertices), edge.waterTravelCells);
        }
        if (seed === 3073967311) {
            for (const [from, to] of missing) {
                const path = exactGrid.readPath(exactGrid.trace(from, [to]), from, to);
                const lane = lanes.find(edge => [edge.measuredWaterPath.fromWaterCellIndex, edge.measuredWaterPath.toWaterCellIndex].includes(from)
                    && [edge.measuredWaterPath.fromWaterCellIndex, edge.measuredWaterPath.toWaterCellIndex].includes(to));
                verifiedWaterPairs.push({ from, to, selectedLane: lane?.edgeId, length: path && exactGrid.travel(path),
                    pointCount: path?.length, fineVertices: path?.filter(index => index >= exactGrid.offset).length,
                    ...(maps && path && { points: path.map(exactGrid.point) }) });
            }
        }
    }
    const analysis = candidate ? { bedHash: hash(crustReliefTrace.responded) }
        : compareInventories(macro, g.macroSeed, crustReliefTrace.responded);
    const drainage = input.finalDrainage;
    assert.equal(drainage.outlets.reduce((sum, row) => sum + row.contributingCells, 0), drainage.summary.landCellCount);
    for (const [cell, next] of drainage.downstreamCellIndices.entries()) {
        if (next >= 0) assert(signed[cell] > Math.max(0, signed[next]));
    }
    const targetLevel = seaLevelModel.seaLevelThreshold;
    observation = {
        hashes: { tectonics: hash(input.tectonicSkeleton.outputs.fields), preWaterBed: analysis.bedHash,
            final: hash(signed), regional: regional?.regionalGeography && hash(regional.regionalGeography.elevationRaster),
            drainage: hash(drainage), routes: hash(g.marineRouteGeometry), weather: hash(storm) },
        model: { contact: g.plateContactProvenance?.model, path: g.marineGeometryVersion,
            datum: targetLevel, continents: g.continents.length, islands: regional?.regionalGeography?.islandRecords.length,
            continentalSupport: macro.evaluateContinentalCrust(g.continentalCrust, 0.5).hasTwoContinentalBodies,
            islandCapacity: regional && macro.measureRegionalIslandEligibility(regional.regionalGeography, [0.25])[0].largestConnectedEligibleCount,
            mountains: g.mountainSystems.length, marineClimate: g.climateBands.filter(row => row.marineSource).length },
        routes: { total: g.macroRoutes.length, seaRoutes: g.marineRouteGeometry.length, seaLanes: seaGraph.edges.length,
            ports: topology?.ports.map(row => row.waterCellIndex), exact: lanes.length,
            mixedLanes: lanes.filter(row => row.measuredWaterPath.vertices.some(index => index < signed.length)
                && row.measuredWaterPath.vertices.some(index => index >= signed.length)).length,
            travelMacroCells: lanes.reduce((total, row) => total + row.waterTravelCells, 0),
            chokepoints: g.chokepoints.length, ...(detailed && { verifiedWaterPairs, weather: storm,
                closure: passages.map(row => ({ id: row.passageId, length: row.travelCells, bypass: row.bypassTravelCells,
                    terminals: row.terminalCellIndices, crossSection: row.restrictedCellIndices, routes: row.routeIds,
                    ...(row.restrictedVertices && { restrictedVertices: row.restrictedVertices, shoreVertices: row.shoreVertices,
                        bankIds: [...row.islandIds, row.shoreContinentId].filter(Boolean) }) })) }) },
        water: { ...analysis, preVolcanicAtSelectedDatum: capacity(crustReliefTrace.responded, targetLevel),
            afterVolcanism: capacity(relief.relativeElevationValues, 0), afterMarineCarving: capacity(signed, 0) }
    };
    if (candidate) {
        const { waterDatum, hotspotChain } = seaLevelModel;
        observation.phase1Scores = g.validationReport.scores;
        observation.contactEvidence = g.plateContactProvenance;
        observation.hashes.crust = hash(input.continentalCrust);
        observation.hashes.kinematics = hash([
            input.tectonicSkeleton.outputs.intermediateOutputs.plateSeedDistribution,
            input.tectonicSkeleton.outputs.intermediateOutputs.plateMotionVectors
        ]);
        observation.hashes.volcanic = hash(relief.hotspotUpliftValues);
        observation.water.inventory = waterDatum;
        observation.water.roundedAfterVolcanism = macro.measureWaterAccommodation(relief.relativeElevationValues, surface, 0);
        observation.water.final = macro.measureWaterAccommodation(signed, surface, 0);
        observation.water.hotspot = hotspotChain && {
            source: hotspotChain.hotspotSeedId, peaks: hotspotChain.peaks, emerged: hotspotChain.distinctEmergenceCount
        };
        const minimum = macro.getContinentMinimumSize(signed.length);
        observation.model.preMarineContinentAreas = input.continentalTopologyTransition?.inheritedAreas
            ?? input.reliefElevation.outputs.intermediateOutputs.continentBodies.continentBodies.map(row => row.cellCount);
        observation.model.finalContinentAreas = macro.collectLandWaterComponents(
            signed.map(z => Number(z > 0)), surface.width, surface.height, 1
        ).map(body => body.cellCount).filter(size => size >= minimum).sort((a, b) => b - a);
        observation.model.minimumContinentArea = minimum;
        observation.model.physicalIslandParents = input.physicalCoastalTopology?.islands.length ?? 0;
        observation.model.archipelagoRecords = g.archipelagoRegions.length;
        if (input.continentalTopologyTransition) observation.model.continentalTopologyTransition = input.continentalTopologyTransition;
        observation.model.continentalIsolationZones = g.isolatedZones
            .filter(zone => zone.continentIds?.length && zone.reliefRegionIds?.length).length;
        if (detailed) {
            observation.routes.chokeRecords = g.chokepoints.map(row => ({
                id: row.chokepointId, type: row.type, control: row.controlValue, trade: row.tradeDependency,
                bypass: row.bypassDifficulty, collapse: row.collapseSensitivity
            }));
        }
        if (waterDatum) assert(Math.abs(waterDatum.afterVolcanism.equivalentDepth - waterDatum.equivalentDepth) < 1e-12);
    }
    if (detailed && seed === 2026 && regional) {
        const removed = { ...input.connectivityGraph, outputs: { ...input.connectivityGraph.outputs, intermediateOutputs: {
            ...graph, seaConnectivityGraph: { ...seaGraph, edges: [] }
        } } };
        const after = macro.buildRegionalArchipelago({ ...input, connectivityGraph: removed });
        observation.routeOmissionKeepsRaster = hash(after.regionalGeography.elevationRaster) === observation.hashes.regional;
        if (exactGrid) assert(observation.routeOmissionKeepsRaster);
    }
    if (maps) {
        mapData = { width: surface.width, height: surface.height, signed, bed: crustReliefTrace.responded,
            ...(candidate && { volcanic: relief.relativeElevationValues, datum: targetLevel }),
            regional: regional?.surface && Array.from(regional.surface.signed), grid: regional?.surface?.grid,
            paths: lanes.map(row => row.measuredWaterPath.vertices.map(exactGrid.point)), verifiedWaterPairs,
            storm: climate.stormCorridorField.values, seasonality: climate.seasonalityField.values };
    }
    if (morphology) {
        const { record, fields } = require('./mainland-observer.cjs').observe(input, macro, maps);
        observation.morphology = record;
        if (maps) mapData.fields = fields;
    }
    return g;
};
const make = phase2.createPhase2Engine;
phase2.createPhase2Engine = (...args) => {
    const engine = make(...args);
    return { ...engine, run: (...input) => {
        const result = engine.run(...input);
        const { environmentalRhythmPackage: rhythm, pressureFieldPackage: pressure, validationReport } = result.output;
        const mean = row => row?.summary?.mean ?? row?.value;
        const checks = Object.values(validationReport || {}).flatMap(section => section?.checks || []);
        const select = id => checks.find(row => row.checkId === id);
        const rank = select('phase2.distribution.pressure_rhythm_differentiation');
        const causal = select('phase2.causal.pressure_rhythm_source_replay');
        phase2Data = { rank: rank?.details, previousRankPredicatePassed: rank?.meta?.previousPredicatePassed ?? (rank?.status === 'pass'),
            causalSourceReplay: causal?.status, causalDetails: causal?.details,
            relief: select('phase2.gameplay.relief_relevance')?.details,
            ...(detailed && { recovery: rhythm && Object.fromEntries(Object.entries(rhythm.domains.recovery).map(([id, row]) => [id, mean(row)])),
                navigationRhythm: mean(rhythm?.synthesized.navigationRhythm),
                pressure: pressure && Object.fromEntries(Object.entries(pressure.synthesized).map(([id, row]) => [id, mean(row)])),
                rhythm: rhythm && Object.fromEntries(Object.entries(rhythm.synthesized).map(([id, row]) => [id, mean(row)])) }) };
        return result;
    } };
};

function run() {
    observation = mapData = phase2Data = undefined;
    try {
        const result = worldgenFoundation.runWorldGenFoundation(seed, { generationVersion, includeAdmission });
        let locality;
        if (localRecovery) {
            try {
                const { verifyLocalRecovery } = require('./worldgen-v1-recovery.cjs');
                locality = { pass: true, detail: verifyLocalRecovery(phase2, result) };
            } catch (error) {
                locality = { pass: false, reason: error.message };
            }
        }
        return { seed, exported: true, generationVersion: result.generationVersion, observation, phase2Data,
            ...(includeAdmission && { admission: result.admission, status: result.admission.eligible ? 'accepted' : 'geographic' }),
            ...(locality && { locality }),
            packages: ['phase0', 'phase1', 'phase2'].map(key => hash(result[key])) };
    } catch (error) {
        if (!error.phase) throw error;
        const { phase1Report, phase2Report, geographyAdmission } = error.evidence || {};
        return { seed, exported: false, generationVersion: error.generationVersion, phase: error.phase, reason: error.message, observation, phase2Data,
            ...(includeAdmission && { admission: error.evidence?.admission, status: error.kind, decision: error.evidence?.decision }),
            checks: Object.values(phase2Report || {}).flatMap(section => section?.checks || [])
                .filter(row => row.status !== 'pass').map(({ checkId, details }) => [checkId, details]),
            ...(error.phase === 'phase1' && {
                phase1Scores: phase1Report?.scores, phase1Reasons: phase1Report?.failReasons, geographyAdmission
            }) };
    }
}
for (seed of seeds) {
    const result = run();
    if (repeat) {
        assert.deepEqual(run(), result);
        result.deterministic = true;
    }
    if (maps && mapData) writeFileSync(resolve(maps, `${seed}.json`), JSON.stringify(mapData));
    console.log(JSON.stringify(result));
}
