'use strict';

const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const [checkout, ...seeds] = process.argv.slice(2);
const { worldgenFoundation, worldgenPhase2: phase2 } =
    require(resolve(checkout, 'js/worldgen/foundation/node.cjs')).loadWorldGen();
const pick = (field, collection, id) => field[collection].find(row => row.recordId === id);
const values = row => Object.fromEntries(Object.entries(row).map(([id, field]) =>
    [id, { physical: field.summary?.mean ?? field.value, display: field.readabilityValue }]));
const rankCheck = 'phase2.distribution.pressure_rhythm_differentiation';
const [distribution, structural] = ['distribution', 'structural'].map(family =>
    phase2.createPhase2ValidationOrchestrationStages().find(stage => stage.familyId === family));
const reportChecks = report => Object.values(report).flatMap(section => section?.checks || []);
const check = (report, id) => reportChecks(report).find(row => row.checkId === id);

function collect(output) {
    const { phase2InputBundle: bundle, phase2RecordBindingLayer: binding, validationReport, pressureFieldPackage: pressure,
        environmentalRhythmPackage: rhythm } = output;
    if (!pressure || !rhythm) return undefined;
    const args = { inputBundle: bundle, phase2RecordBindingLayer: binding };
    const travelFactory = phase2.createTravelExposureGenerator();
    const navigationFactory = phase2.createNavigationWindowGenerator();
    const recoveryFactory = phase2.createRecoveryReliefSynthesis();
    const scarcityFactory = phase2.createScarcityCadenceGenerator();
    const travel = input => travelFactory.run({ ...args, inputBundle: input }).domain;
    const navigation = input => navigationFactory.run({ ...args, inputBundle: input,
        stormCadenceOutput: { domain: rhythm.domains.storms } }).domain;
    const recovery = input => recoveryFactory.run({ ...args, inputBundle: input,
        pressureSynthesisOutput: { domainLayers: pressure.domains } }).domain;
    const seasonality = input => phase2.createSeasonalityInterpreter().run({ ...args, inputBundle: input });
    const scarcity = input => scarcityFactory.run({ ...args, inputBundle: input, seasonalityOutput: seasonality(input),
        pressureSynthesisOutput: { domainLayers: pressure.domains } }).domain;

    const routes = bundle.recordCollections.structural.macroRoutes;
    const pathWeather = bundle.rootSupport?.marinePathWeather || [];
    const target = pathWeather.find(row => row.referenceStormMean > 0);
    const routesById = new Map(routes.map(row => [row.routeId, row]));
    const observedRoutes = pathWeather.map(row => ({
        ...row,
        via: routesById.get(row.routeId)?.through,
        pressure: pick(pressure.domains.travel.travelExposure, 'perRouteScores', row.routeId)?.value,
        blocks: pick(rhythm.domains.navigation.blockedIntervalFrequency, 'perRouteScores', row.routeId)?.pathTiming?.value,
        window: pick(rhythm.domains.navigation.safeRouteIntervalStrength, 'perRouteScores', row.routeId)?.pathTiming?.value
    }));
    const observedRelief = rhythm.domains.recovery.recoveryTempo.perReliefScores.map(row => {
        const context = row.supportContextSnapshot;
        return { id: row.recordId, cells: context.landCellCount, scale: row.reliefType,
            routes: context.routeIds, waterBasins: context.riverBasinIds,
            terrainPressure: pick(pressure.domains.terrain.mobilityTerrainPenalty, 'perReliefScores', row.recordId)?.value,
            tempo: row.value,
            interval: pick(rhythm.domains.recovery.stabilizationInterval, 'perReliefScores', row.recordId)?.value,
            persistent: pick(rhythm.domains.recovery.reliefPersistence, 'perReliefScores', row.recordId)?.value,
            repeated: pick(rhythm.domains.recovery.environmentalForgiveness, 'perReliefScores', row.recordId)?.value,
            runoff: context.localWater && [context.localWater.ordinaryRunoffSupport, context.localWater.repeatedRunoffSupport] };
    });
    function withRouteCost(id, baseCost) {
        return { ...bundle, recordCollections: { ...bundle.recordCollections, structural: {
            ...bundle.recordCollections.structural,
            macroRoutes: routes.map(row => row.routeId === id ? { ...row, baseCost } : row)
        } } };
    }
    function withPathWeather(id, key, value) {
        return { ...bundle, rootSupport: { ...bundle.rootSupport, marinePathWeather: pathWeather
            .map(row => row.routeId === id ? { ...row, [key]: value } : row) } };
    }
    let pairedInterventions;
    if (target) {
        const id = target.routeId;
        const at = (domain, field) => pick(domain[field], 'perRouteScores', id);
        const course = [0.1, 0.9].map(cost => withRouteCost(id, cost));
        const weather = [0, 1].map(storm => withPathWeather(id, 'stormMean', storm));
        const annual = [0, 1].map(season => withPathWeather(id, 'seasonalityMean', season));
        const staticPressure = course.map(input => at(travel(input), 'travelExposure').value);
        const staticWindows = course.map(input => at(navigation(input), 'navigationWindowReliability').pathTiming.value);
        const staticBlocks = course.map(input => at(navigation(input), 'blockedIntervalFrequency').pathTiming.value);
        const stormRuns = weather.map(navigation);
        const stormBlocks = stormRuns.map(domain => at(domain, 'blockedIntervalFrequency').pathTiming.value);
        const annualBlocks = annual.map(input => at(navigation(input), 'blockedIntervalFrequency').pathTiming.value);
        assert(staticPressure[1] > staticPressure[0] && staticWindows[0] > staticWindows[1]);
        assert.equal(staticBlocks[0], staticBlocks[1]);
        assert(stormBlocks[1] >= stormBlocks[0]);
        assert.deepEqual(travel(weather[0]), travel(weather[1]));
        assert.deepEqual(recovery(weather[0]), recovery(weather[1]));
        assert.deepEqual(stormRuns[0].blockedIntervalFrequency.perRouteScores.filter(row => row.recordId !== id),
            stormRuns[1].blockedIntervalFrequency.perRouteScores.filter(row => row.recordId !== id));
        pairedInterventions = { id, staticPressure, staticWindows, staticBlocks, stormBlocks, annualBlocks,
            stormKeepsPressureAndRecovery: true, unchangedPeerRoutes: observedRoutes.length - 1 };
    }

    const band = bundle.recordCollections.physical.climateBands.find(row => row.reliefRegionIds.length);
    const withSeason = seasonalityBias => ({ ...bundle, recordCollections: { ...bundle.recordCollections,
        physical: { ...bundle.recordCollections.physical, climateBands: bundle.recordCollections.physical.climateBands
            .map(row => row.climateBandId === band.climateBandId ? { ...row, seasonalityBias } : row) } } });
    const seasonalReturn = [0.05, 0.95].map(value =>
        pick(scarcity(withSeason(value)).shortageRecurrence, 'perBandScores', band.climateBandId).value);
    assert(seasonalReturn[1] >= seasonalReturn[0]);

    const diagnosticReport = () => phase2.createPhase2ValidationReport({
        validationId: validationReport.validationId,
        sourcePressureFieldPackageId: validationReport.sourcePressureFieldPackageId,
        sourceEnvironmentalRhythmPackageId: validationReport.sourceEnvironmentalRhythmPackageId,
        sourceMacroGeographyPackageId: validationReport.sourceMacroGeographyPackageId
    });
    const testRank = altered => check(distribution.run(diagnosticReport(),
        { pressureFieldPackage: pressure, environmentalRhythmPackage: { ...rhythm, synthesized: altered } }).report, rankCheck);
    const rhythmEntries = Object.entries(rhythm.synthesized);
    const pressureRows = Object.values(pressure.synthesized);
    const actual = testRank(rhythm.synthesized);
    const rotated = testRank(Object.fromEntries(rhythmEntries.map(([id, field], index) => [id,
        { ...field, readabilityValue: rhythmEntries[(index + 1) % rhythmEntries.length][1].readabilityValue }])));
    assert.deepEqual(rotated.details, actual.details);
    const copied = Object.fromEntries(rhythmEntries.map(([id, field], i) =>
        [id, { ...field, summary: { ...field.summary, mean: pressureRows[i].summary.mean },
            value: pressureRows[i].summary.mean, readabilityValue: pressureRows[i].readabilityValue }]));
    const decorrelatedDisplay = Object.fromEntries(Object.entries(copied).map(([id, field]) =>
        [id, { ...field, readabilityValue: field.readabilityValue * 0.25 + 0.75 }]));
    assert.equal(testRank(copied).status, 'fail');
    assert.equal(testRank(decorrelatedDisplay).status, 'pass');
    const structuralAlias = reportChecks(structural.run(diagnosticReport(),
        { pressureFieldPackage: pressure, environmentalRhythmPackage: { ...rhythm, synthesized: decorrelatedDisplay } }).report);
    return { proposedDiagnosticOnly: {
        observedRank: actual.status, observedDetails: actual.details, permutedRank: rotated.status,
        copiedRank: testRank(copied).status, cosmeticOnlyRank: testRank(decorrelatedDisplay).status,
        otherObservedBlockers: reportChecks(validationReport).filter(row => row.status === 'fail' && row.checkId !== rankCheck)
            .map(row => row.checkId), structuralAliasChecks: structuralAlias.filter(row => row.status === 'fail').map(row => row.checkId)
    }, axes: { pressure: values(pressure.synthesized), rhythm: values(rhythm.synthesized) },
    observedRoutes, observedRelief, pairedInterventions, seasonalReturn: { band: band.climateBandId, scores: seasonalReturn } };
}

let output;
const createEngine = phase2.createPhase2Engine;
phase2.createPhase2Engine = (...args) => {
    const engine = createEngine(...args);
    return { ...engine, run: (...input) => {
        const result = engine.run(...input);
        output = result.output;
        return result;
    } };
};
for (const seed of seeds.map(Number)) {
    output = undefined;
    try {
        worldgenFoundation.runWorldGenFoundation(seed);
    } catch (error) {
        if (!output || error.phase !== 'phase2') throw error;
    }
    console.log(JSON.stringify({ seed, ...collect(output) }));
}
