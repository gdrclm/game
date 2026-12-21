'use strict';
// Expose the private owner functions in a disposable process. No change to
// browser scripts, registry, candidate thresholds or validator branches.
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { compileFunction } = require('node:vm');
const assert = require('node:assert/strict');
const root = resolve(__dirname, '../../../../js/worldgen');
const systems = require(root + '/foundation/node.cjs').loadWorldGen();
const window = { Game: { systems } };
function owner(name, names) {
    const filename = resolve(root, 'macro', name + '.js');
    const source = readFileSync(filename, 'utf8');
    assert.match(source, /\}\)\(\);\s*$/);
    const exposed = source.replace(/\}\)\(\);\s*$/, 'window.methods = {' + names + '};})();');
    compileFunction(exposed, ['window'], { filename })(window);
    return window.methods;
}
const net = owner('connectivity-graph-builder',
    'computeHybridEdgeRouteCost,analyzeCorridorDependence,buildHybridAdjacency,sampleRouteBetweenEndpoints');
const analyzer = owner('chokepoint-analyzer', 'buildMeasuredPassageCandidates,materializeChokepointRecordOutput');
const validation = owner('macro-validation-and-rebalance', 'evaluateChokeValue,FAIL_THRESHOLD');
const { legs, closures, dxKm, sea } = JSON.parse(readFileSync(0, 'utf8'));
const diagonalKm = dxKm * Math.hypot(256, 128);
const edges = legs.map(({ id, terminals }) => ({
    edgeId: id, fromNodeId: String(terminals[0]), toNodeId: String(terminals[1]),
    seaGraphEdge: true, edgeType: 'navigable_sea_lane'
}));
function cost(edge, km) {
    assert(km > 0 && Number.isFinite(km));
    const distanceRatio = km / diagonalKm;
    return net.computeHybridEdgeRouteCost({ ...edge, distanceRatio,
        coarseConnectivityStrength: Math.max(0, 1 - distanceRatio) });
}
const edgeCosts = edges.map((edge, index) => cost(edge, legs[index].km));
const adjacency = net.buildHybridAdjacency({ edges }, { edgeCosts });
const majorRouteEndpoints = [...adjacency.keys()].map(nodeId => ({ nodeId, endpointId: nodeId }));
const endpoints = new Map(majorRouteEndpoints.map(row => [row.nodeId, row]));
const candidateRoutes = edges.map(edge => {
    const route = net.sampleRouteBetweenEndpoints(endpoints.get(edge.fromNodeId), endpoints.get(edge.toNodeId), adjacency);
    assert.deepEqual(route.edgePathIds, [edge.edgeId]);
    return { ...route, routeId: edge.edgeId };
});
const macroCorridors = [];
const surveys = { island_chain_lock: [], coastal_inlet: [] };
for (const row of closures) {
    const blockedEdgeIds = new Set(), affectedEdgeIds = new Set(), detourCosts = new Map();
    for (const change of row.changes) {
        const edge = edges.find(e => e.edgeId === change.id);
        assert(edge && !affectedEdgeIds.has(change.id));
        affectedEdgeIds.add(change.id);
        if (change.km === null) blockedEdgeIds.add(change.id);
        else detourCosts.set(change.id, cost(edge, change.km));
    }
    const edge = edges.find(e => e.edgeId === row.routeId);
    const corridorId = 'corridor_' + row.id;
    const nodes = [edge.fromNodeId, edge.toNodeId];
    const corridor = { corridorId, corridorEdgeIds: [edge.edgeId], edgeCount: 1,
        corridorNodeIds: nodes, anchorNodeIds: nodes, routeMode: 'sea_only',
        peakEdgeRouteCost: edgeCosts.find(e => e.edgeId === edge.edgeId).coarseRouteCost };
    const dep = net.analyzeCorridorDependence(corridor, { candidateRoutes, majorRouteEndpoints },
        { edges }, { edgeCosts }, { blockedEdgeIds, affectedEdgeIds, detourCosts });
    assert.equal(dep.affectedRouteCount, affectedEdgeIds.size);
    macroCorridors.push({ corridorId, sourcePassageId: row.id, ...dep });
    surveys[row.type].push({
        passageId: row.id, surveyMode: 'active_route_transect',
        cellIndex: row.cell, widthCells: row.widthKm / dxKm, travelCells: row.km / dxKm,
        bypassTravelCells: row.blockedKm === null ? null : row.blockedKm / dxKm,
        routeIds: [...affectedEdgeIds], corridorIds: [corridorId], seaEdgeId: row.routeId,
        seaRegionIds: ['sea_' + sea]
    });
}
function candidates(type) {
    return { candidates: analyzer.buildMeasuredPassageCandidates(surveys[type],
        { macroCorridors }, { width: 256, height: 128 }, type) };
}
const { chokepointRecordOutput: out } = analyzer.materializeChokepointRecordOutput({},
    candidates('coastal_inlet'), candidates('island_chain_lock'));
assert.deepEqual(out.deferredChokepointDrafts, []);
assert.deepEqual(out.recordLinks.map(x => x.sourceReferenceId).sort(), closures.map(x => x.id).sort());
const result = validation.evaluateChokeValue({ chokepointRows: out.chokepoints });
const minimum = validation.FAIL_THRESHOLD;
assert.equal(minimum, 0.30);
process.stdout.write(JSON.stringify({
    costs: candidateRoutes.map(({ routeId, totalRouteCost }) => [routeId, totalRouteCost]),
    corridors: macroCorridors, chokepoints: out.chokepoints,
    links: out.recordLinks.map(({ sourceReferenceId, chokepointId }) => ({ sourceReferenceId, chokepointId })),
    usefulness: { ...result, minimum, passes: result.score >= minimum,
        scope: 'isolated marine lanes, neutral non-geometric drivers, no disputed-region input',
        strictPhase1: null }
}));
