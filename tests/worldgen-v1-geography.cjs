'use strict';

const assert = require('node:assert/strict');

function verifyPlateContacts(macro) {
    const worldBounds = { width: 15, height: 7 };
    const plateSeeds = [2, 7, 12].map((x, index) => ({
        plateId: `p${index + 1}`, plateClass: 'continental', seedPoint: { x, y: 3 }
    }));
    const motion = [1, 0, -1].map((x, index) => ({ plateId: plateSeeds[index].plateId, motionVector: { x, y: 0 } }));
    const input = {
        macroSeed: 42, worldBounds,
        plateSeedDistribution: { worldBounds, plateSeeds },
        plateMotionVectors: { plateMotionVectors: motion }
    };
    const inherited = macro.generatePlateBoundaryClassification(input);
    const shared = macro.generatePlateBoundaryClassification(input, { useSharedFaces: true });
    const pairs = rows => rows.boundaryClassifications.map(boundary => boundary.plateIds);
    assert.deepEqual(pairs(inherited), [['p1', 'p2'], ['p1', 'p3'], ['p2', 'p3']]);
    assert.deepEqual(pairs(shared), [['p1', 'p2'], ['p2', 'p3']]);
    assert(shared.boundaryClassifications.every(row => row.boundaryType === 'collision' && row.futureSignals.upliftPotential > 0));
    const movingApart = macro.generatePlateBoundaryClassification({ ...input,
        plateMotionVectors: { plateMotionVectors: motion.map(row => ({ ...row, motionVector: { x: -row.motionVector.x, y: 0 } })) }
    }, { useSharedFaces: true });
    assert.deepEqual(pairs(movingApart), pairs(shared));
    assert(movingApart.boundaryClassifications.every(row => row.boundaryType === 'divergence' && row.futureSignals.subsidencePotential > 0));
    const reversed = macro.generatePlateBoundaryClassification({ ...input,
        plateSeedDistribution: { worldBounds, plateSeeds: plateSeeds.slice().reverse() }
    }, { useSharedFaces: true });
    assert.deepEqual(reversed, shared);
    return { inheritedPairs: 3, sharedFaces: 2, motionReversesDeformation: true, stableOrder: true };
}

function verifyContactDeformation(macro) {
    const worldBounds = { width: 33, height: 33 };
    const plateSeeds = [6, 16, 26].map((x, index) => ({
        plateId: `p${index + 1}`, plateClass: 'continental', seedPoint: { x, y: 16 }
    }));
    const generate = (normal, shear) => {
        const input = { macroSeed: 42, worldBounds, plateSeedDistribution: { worldBounds, plateSeeds },
            plateMotionVectors: { plateMotionVectors: plateSeeds.map(({ plateId }, index) => ({
                plateId, motionVector: { x: (1 - index) * normal, y: (1 - index) * shear }
            })) } };
        const plateBoundaryClassification = macro.generatePlateBoundaryClassification(input, { useContactCarrier: true });
        const sources = { ...input, plateBoundaryClassification };
        const upliftField = macro.generateUpliftField(sources);
        const subsidenceField = macro.generateSubsidenceField({ ...sources, upliftField });
        const fractureMaskField = macro.generateFractureField({ ...sources, upliftField, subsidenceField });
        const ridge = macro.generateRidgeDirectionField({ ...sources, upliftField, subsidenceField, fractureMaskField });
        return { plateBoundaryClassification, uplift: upliftField.values, subsidence: subsidenceField.values,
            fracture: fractureMaskField.values, ridge };
    };
    const convergence = generate(1, 0);
    const divergence = generate(-1, 0);
    const transform = generate(0, 1);
    const at = (x, y) => y * worldBounds.width + x;
    const observed = convergence.plateBoundaryClassification.boundaryClassifications;
    assert.deepEqual(observed.map(row => row.plateIds), [['p1', 'p2'], ['p2', 'p3']]);
    assert.deepEqual(observed[0].contactCarrier, [{ x: 11, y: -0.5 }, { x: 11, y: 32.5 }]);
    for (const y of [4, 16, 28]) {
        assert(convergence.uplift[at(11, y)] > 0 && convergence.uplift[at(6, y)] === 0);
        assert(divergence.subsidence[at(11, y)] > 0 && divergence.subsidence[at(6, y)] === 0);
        assert(transform.fracture[at(11, y)] > transform.fracture[at(6, y)]);
        assert(convergence.ridge.yValues[at(11, y)] > 0 && convergence.ridge.xValues[at(11, y)] === 0);
    }
    assert(convergence.subsidence.every(value => value === 0));
    assert(divergence.uplift.every(value => value === 0));
    assert(transform.uplift.every(value => value === 0) && transform.subsidence.every(value => value === 0));
    assert.equal(transform.ridge.ridgeLineCount, 0);
    assert.deepEqual(generate(1, 0), convergence);
    return { sharedGeometry: true, normalMotionReversesVerticalDeformation: true,
        shearProducesFractureWithoutVerticalBias: true, ridgeFollowsContactTangent: true };
}

function verifyMarineRouteSurvey(macro) {
    const worldBounds = { width: 4, height: 3 };
    const surface = { ...worldBounds, values: Array(12).fill(-1) };
    surface.values[4] = surface.values[7] = 1;
    const graph = { nodes: [
        { nodeId: 'a', anchorCellIndex: 4, waterCellIndex: 5 },
        { nodeId: 'b', anchorCellIndex: 7, waterCellIndex: 6 }
    ], edges: [{ edgeId: 'sea', edgeType: 'navigable_sea_lane', fromNodeId: 'a', toNodeId: 'b', waterPathCellIndices: [5, 6] },
        { edgeId: 'land', edgeType: 'land_edge', fromNodeId: 'a', toNodeId: 'b' }] };
    const routes = [
        { routeId: 'maritime', nodePathIds: ['b', 'a', 'b'], edgePathIds: ['sea', 'sea'] },
        { routeId: 'inland', nodePathIds: ['a', 'b'], edgePathIds: ['land'] }
    ];
    const macroRoutes = routes.map(({ routeId }) => ({ routeId }));
    const marineRouteGeometry = macro.buildMarineRouteGeometry(routes, graph, macroRoutes);
    const geography = { macroSeed: 17, worldBounds, macroRoutes, marineRouteGeometry };
    const certify = (candidate, terrain = surface) => macro.surveyMarineRouteGeometry(candidate, terrain, routes, graph);
    const marineRouteSurvey = certify(geography);
    assert.deepEqual(marineRouteGeometry[0].legs[0].waterPathCellIndices, [6, 5]);
    assert.equal(marineRouteGeometry.length, 1);
    assert.deepEqual(macro.validateMarineRouteGeometry({ ...geography, marineGeometryVersion: 1, marineRouteSurvey }), []);

    for (const cell of [4, 5]) {
        const tampered = structuredClone(surface);
        tampered.values[cell] *= -1;
        assert.deepEqual(macro.validateMarineRouteGeometry(geography), []);
        assert.throws(() => certify(geography, tampered), /crosses land or ends at a false landfall/);
    }
    const reversed = structuredClone(marineRouteGeometry);
    reversed[0].legs.reverse();
    const omittedLeg = [{ ...marineRouteGeometry[0], legs: marineRouteGeometry[0].legs.slice(0, 1) }];
    const wrongRoute = [{ ...marineRouteGeometry[0], routeId: 'inland' }];
    for (const malformed of [[], reversed, omittedLeg, wrongRoute]) {
        assert.throws(() => certify({ ...geography, marineRouteGeometry: malformed }), /every source graph leg/);
        assert(macro.validateMarineRouteGeometry({ ...geography, marineGeometryVersion: 1,
            marineRouteSurvey, marineRouteGeometry: malformed }).length);
    }
    assert(macro.validateMarineRouteGeometry({ ...geography, marineGeometryVersion: 1 }).length);
    const missingPath = structuredClone(graph);
    delete missingPath.edges[0].waterPathCellIndices;
    assert.throws(() => macro.buildMarineRouteGeometry(routes, missingPath, macroRoutes), /Missing source edge or water path/);
    assert.equal(certify(structuredClone(geography)).checksum, marineRouteSurvey.checksum);
    return { landCrossingBlocked: true, falseLandfallBlocked: true, sourceRowsAndLegsRequired: true,
        reversedAndMisattributedRoutesRejected: true, legacyModeAccepted: true };
}

function inspectMarineRouteGeometry(result, macro, land) {
    const geography = result.phase1.macroGeographyPackage;
    const bundle = result.diagnostics.physicalWorldDebugBundle;
    const graph = bundle.graphSnapshots.find(row => row.sourceLayerId === 'hybridConnectivityGraph').payload;
    const routes = bundle.intermediateOutputs.find(row => row.artifactId === 'foundation_geometry_macroRoutes').payload;
    const geometry = geography.marineRouteGeometry;
    const regional = geography.regionalArchipelago;
    const width = geography.worldBounds.width;
    const height = geography.worldBounds.height;
    const mask = { width, height, threshold: 1, values: Array.from({ length: width * height }, (_, cell) => Number(land(cell))) };
    const stitched = geography.marineGeometryVersion === 2
        ? macro.createStitchedWaterGrid(mask, { grid: regional.grid, signed: macro.decodeRegionalElevation(regional) }) : null;
    assert(geometry?.length > 0 && Object.isFrozen(geometry[0].legs[0].vertices || geometry[0].legs[0].waterPathCellIndices));
    assert.deepEqual(macro.validateMarineRouteGeometry(geography), []);
    const { marineRouteGeometry, marineRouteSurvey, marineGeometryVersion, ...legacy } = geography;
    assert.deepEqual(macro.validateMarineRouteGeometry(legacy), []);
    const malformed = structuredClone(marineRouteGeometry);
    const bad = malformed[0].legs[0];
    bad.fromLandCellIndex = bad.fromWaterCellIndex ?? bad.waterPathCellIndices[0];
    assert(!macro.validateMacroGeographyPackage({ ...geography, marineRouteGeometry: malformed }).isValid);

    const nodes = new Map(graph.nodes.map(node => [node.nodeId, node]));
    const edges = new Map(graph.edges.map(edge => [edge.edgeId, edge]));
    const published = new Map(geometry.map(row => [row.routeId, row.legs]));
    const storm = bundle.fieldSnapshots.find(row => row.payload.fieldId === 'stormCorridorField').payload.values;
    const surveyed = new Map(geography.marineRouteSurvey.weatherByRoute.map(row => [row.routeId, row]));
    const phase2Timing = result.phase2.environmentalRhythmPackage.domains.navigation.blockedIntervalFrequency.perRouteScores;
    const waterCellsByRoute = new Map();
    for (const { routeId, edgePathIds, nodePathIds } of routes.candidateRoutes) {
        const seaLegs = edgePathIds.map((edgeId, index) => ({ edge: edges.get(edgeId), index }))
            .filter(({ edge }) => edge.measuredWaterPath || edge.waterPathCellIndices?.length);
        assert.equal(published.get(routeId)?.length ?? 0, seaLegs.length, routeId);
        if (!seaLegs.length) continue;
        const water = new Set();
        let weatherTotal = 0, visits = 0, totalLength = 0;
        const hasTravel = published.get(routeId).some(leg => leg.vertices?.length > 1);
        for (const [legIndex, { edge, index }] of seaLegs.entries()) {
            const leg = published.get(routeId)[legIndex];
            const { fromLandCellIndex, toLandCellIndex, waterPathCellIndices, vertices } = leg;
            assert.equal(fromLandCellIndex, nodes.get(nodePathIds[index]).anchorCellIndex);
            assert.equal(toLandCellIndex, nodes.get(nodePathIds[index + 1]).anchorCellIndex);
            assert(land(fromLandCellIndex) && land(toLandCellIndex));
            const source = edge.measuredWaterPath?.vertices || edge.waterPathCellIndices;
            const oriented = edge.fromNodeId === nodePathIds[index] ? source : source.slice().reverse();
            if (stitched) {
                assert.deepEqual(vertices, oriented);
                assert.equal(leg.travelMacroCells, stitched.travel(vertices));
                for (const cell of vertices) water.add(cell);
                const sample = (x, y) => {
                    const u = Math.floor(x), v = Math.floor(y);
                    let value = 0;
                    for (const [cx, wx] of [[u, 1 - (x - u)], [u + 1, x - u]]) {
                        for (const [cy, wy] of [[v, 1 - (y - v)], [v + 1, y - v]]) {
                            if (wx && wy) value += storm[cy * width + cx] * wx * wy;
                        }
                    }
                    return value;
                };
                if (vertices.length === 1) {
                    visits += 1;
                    if (!hasTravel) {
                        weatherTotal += sample(...stitched.point(vertices[0]));
                        totalLength += 1;
                    }
                }
                for (let i = 1; i < vertices.length; i += 1) {
                    const [x, y] = stitched.point(vertices[i - 1]);
                    const [u, v] = stitched.point(vertices[i]);
                    const step = Math.abs(x - u) + Math.abs(y - v);
                    weatherTotal += sample((x + u) / 2, (y + v) / 2) * step;
                    totalLength += step;
                    visits += 1;
                }
                continue;
            }
            assert.deepEqual(waterPathCellIndices, oriented);
            for (const cell of waterPathCellIndices) {
                assert(!land(cell));
                water.add(cell);
                weatherTotal += storm[cell];
                visits += 1;
            }
        }
        const weather = surveyed.get(routeId);
        assert.equal(weather.cellVisits, visits);
        assert.equal(weather.stormMean, Math.round((weatherTotal / (stitched ? totalLength : visits)) * 1e6) / 1e6);
        assert.equal(phase2Timing.find(row => row.recordId === routeId).pathTiming.stormMean, weather.stormMean);
        waterCellsByRoute.set(routeId, water);
    }
    // A cell outage affects every registered path using it, independently of route cost.
    const usesByCell = new Map();
    for (const cells of waterCellsByRoute.values()) {
        for (const cell of cells) usesByCell.set(cell, (usesByCell.get(cell) || 0) + 1);
    }
    const partial = [...usesByCell].find(([, count]) => count > 1 && count < waterCellsByRoute.size);
    return { routeCount: geometry.length, stormRange: [Math.min(...[...surveyed.values()].map(row => row.stormMean)),
        Math.max(...[...surveyed.values()].map(row => row.stormMean))], ...(partial && {
        sharedWaterCell: partial[0], usesThatCell: partial[1], otherPaths: waterCellsByRoute.size - partial[1]
    }) };
}

function verifyContinentalCrust(macro) {
    const width = 64, height = 32;
    const point = (plateId, plateClass, x) => ({ plateId, plateClass, seedPoint: { x, y: 15 } });
    const plates = [point('left', 'continental', 7), point('middle', 'mixed', 32), point('right', 'oceanic', 56)];
    const values = Array.from({ length: width * height }, (_, cell) => {
        const x = cell % width, y = Math.floor(cell / width);
        return y >= 10 && y < 22 && (x >= 3 && x < 13 || x >= 51 && x < 61) ? 1 : -1;
    });
    const surface = { width, height, values };
    const evaluate = (plates, surface = { width, height, values }) => macro.publishContinentalCrust(
        macro.buildContinentalCrust(plates, surface), surface);
    const mixed = evaluate(plates);
    assert.deepEqual([...mixed.bodies.map(row => row.landCells)], [120, 120]);
    assert.deepEqual([...mixed.bodies.map(row => row.continentalCells)], [120, 0]);
    assert(!macro.evaluateContinentalCrust(mixed, 0.5).hasTwoContinentalBodies);
    const support = macro.sampleContinentalCrust(mixed);
    assert(support[15 * width + 29] > 0.5 && support[15 * width + 35] < 0.5);
    const both = [plates[0], plates[1], point('right', 'continental', 56), point('offshore', 'oceanic', 63)];
    const supported = evaluate(both);
    assert.equal(JSON.stringify(supported.landRuns), JSON.stringify(mixed.landRuns));
    assert(macro.evaluateContinentalCrust(supported, 0.5).hasTwoContinentalBodies);
    const bridged = values.map((value, cell) => Math.floor(cell / width) === 15 ? 1 : value);
    assert(!macro.evaluateContinentalCrust(evaluate(both, { ...surface, values: bridged }), 0.5).hasTwoContinentalBodies);
    return { fixedLandBodies: 2, oceanicBodyExcluded: true, mixedPlateResolvedSpatially: true,
        sameLandWithTwoContinentalSupportsAccepted: true, joinedLandCountsOnce: true };
}

function verifyCrustReliefResponse(macro) {
    const width = 7, height = 7;
    const crust = material => ({ width, height, sources: material ? [{ x: 3, y: 3, material }] : [] });
    const deformed = Array(width * height).fill(0.25);
    const at = 3 * width + 3;
    deformed[at] = 0.5;
    const inherited = deformed.map((value, i) => i === at ? 0.42 : value + 0.01);
    const run = (carrier, surface = deformed, base = inherited) =>
        macro.applyCrustReliefResponse(base, surface, carrier, 0.26);
    const continental = run(crust('continental'));
    const oceanic = run(crust('oceanic'));
    assert(continental[at] > inherited[at] && oceanic[at] < inherited[at]);
    assert.deepEqual(run(crust()), inherited);
    const flat = deformed.map(() => 0.25);
    assert.deepEqual(run(crust('oceanic'), flat, flat), flat);
    const total = array => array.reduce((sum, value) => sum + value, 0);
    assert(Math.abs(total(continental) - total(inherited)) < 1e-12);
    assert(Math.abs(total(oceanic) - total(inherited)) < 1e-12);
    const mixed = crust();
    mixed.sources.push({ x: 0, y: 3, material: 'continental' }, { x: 6, y: 3, material: 'oceanic' });
    const response = run(mixed);
    assert(Math.abs(total(response) - total(inherited)) < 1e-12);
    assert(response.some((value, index) => value !== inherited[index]));
    return { flatBedUnchanged: true, tectonicPrecursorFixed: true, netColumnDisplacementZero: true,
        mixedMaterialUsesSharedFlux: true };
}

module.exports = { verifyPlateContacts, verifyContactDeformation, verifyMarineRouteSurvey, inspectMarineRouteGeometry,
    verifyContinentalCrust, verifyCrustReliefResponse };
