'use strict';

const assert = require('node:assert/strict');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');

const { worldgenMacro: macro, worldgenFoundation: foundation } = loadWorldGen();
const { generateMacroGeographyEndToEnd, synthesizeStrategicRegions, buildMacroGeographyPackage } = macro;
const evidence = new Map();
let seed;

macro.generateMacroGeographyEndToEnd = input => generateMacroGeographyEndToEnd({
    ...input, useObservedPlateContacts: true, independentSeaLevel: true
});

macro.synthesizeStrategicRegions = input => {
    const assembled = synthesizeStrategicRegions(input);
    const bundle = input.connectivityGraph;
    const { coastalAccessTopology: topology, ...rest } = bundle.outputs.intermediateOutputs;
    const withGraphOutputs = intermediateOutputs => ({
        ...input, connectivityGraph: { ...bundle, outputs: { ...bundle.outputs, intermediateOutputs } }
    });
    const take = result => result.outputs.intermediateOutputs.strategicRegionCandidates;
    const measured = take(assembled);
    const legacyLookup = take(synthesizeStrategicRegions(withGraphOutputs(rest)));
    const ids = new Set(rest.macroCorridors.macroCorridors.flatMap(corridor => corridor.sourceCoastalNodeIds));
    const usedPorts = topology.ports.filter(port => ids.has(port.coastalNodeId));
    assert(usedPorts.length > 0 && usedPorts.length < topology.ports.length, 'Expected used and unused measured landfalls.');
    const usedOnly = take(synthesizeStrategicRegions(withGraphOutputs({
        ...rest, coastalAccessTopology: { ...topology, ports: usedPorts }
    })));
    assert.deepEqual(measured, usedOnly, 'Unused ports must not create strategic roles.');
    for (const family of ['imperialCoreCandidates', 'fragilePeripheryCandidates', 'disputedStrategicRegionCandidates']) {
        assert.deepEqual(measured[family], legacyLookup[family], family);
    }
    assert(measured.tradeBeltCandidates.length > legacyLookup.tradeBeltCandidates.length);
    assert(measured.tradeBeltCandidates.every(row =>
        row.sourceRouteIds.length && row.sourceCorridorIds.every(id =>
            rest.macroCorridors.macroCorridors.some(corridor => corridor.corridorId === id))));
    evidence.set(seed, {
        usedPorts: usedPorts.map(port => port.coastalNodeId),
        existingRouteCount: rest.macroRoutes.candidateRoutes.length,
        tradeBelts: [legacyLookup.tradeBeltCandidates.length, measured.tradeBeltCandidates.length]
    });
    return assembled;
};

macro.buildMacroGeographyPackage = input => {
    const result = buildMacroGeographyPackage(input);
    evidence.get(seed).chokeValue = result.validationReport.scores.chokeValue;
    return result;
};

seed = 3224355349;
assert.throws(() => foundation.runWorldGenFoundation(seed), error =>
    error.phase === 'phase1' && error.evidence?.phase1Report?.scores.chokeValue === 0.2881);
assert.deepEqual(evidence.get(seed).tradeBelts, [0, 4]);
assert.equal(evidence.get(seed).existingRouteCount, 6);
seed = 424999842;
foundation.runWorldGenFoundation(seed);
assert.deepEqual(evidence.get(seed).tradeBelts, [0, 7]);

console.log(JSON.stringify(Object.fromEntries(evidence), null, 2));
