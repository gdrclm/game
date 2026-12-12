'use strict';
// Run after review/selection/maps.cjs with the same raw directory.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {join} = require('node:path');
const {createHash} = require('node:crypto');
const {worldgenMacro: macro, worldgenFoundation: foundation} =
    require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const dir = process.argv[2];
const build = macro.buildMacroGeographyPackage;
let input;
macro.buildMacroGeographyPackage = x => { input = x; return build(x); };
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
for (const seed of [1168653571,1541067307,2027808484,2027109451]) {
    const {attempt,world} = foundation.assessWorldSeed(seed);
    assert.equal(attempt.status,'accepted');
    const g = world.phase1.macroGeographyPackage;
    const r = g.regionalArchipelago;
    const prior = JSON.parse(fs.readFileSync(join(dir,seed+'.json')));
    const fields = input.marineCarving.outputs.fields;
    assert.deepEqual(prior.hashes,[hash(fields.finalRelativeElevationField.values),hash(r.elevationRaster)]);
    assert.deepEqual(attempt.admission,prior.admission);
    const grid = macro.createStitchedWaterGrid(fields.coastJaggednessControlledLandWaterMaskField,
        input.regionalArchipelago.surface);
    const graph = input.connectivityGraph.outputs.intermediateOutputs;
    const topology = graph.coastalAccessTopology;
    const passages = [...topology.islandPassages,...topology.coastalInletPassages || []]
        .map(({passageId,cellIndex,restrictedCellIndices,restrictedVertices}) =>
            ({passageId,cellIndex,restrictedCellIndices,restrictedVertices}));
    const routes = graph.macroRoutes.candidateRoutes;
    const lanes = graph.hybridConnectivityGraph.edges.flatMap(e => {
        if (!e.measuredWaterPath) return [];
        const ids = routes.filter(row => row.edgePathIds.includes(e.edgeId)).map(row => row.routeId);
        return ids.length ? [{edge:e.edgeId,ids,points:e.measuredWaterPath.vertices.map(grid.point)}] : [];
    });
    const set = input.tectonicSkeleton.outputs.intermediateOutputs.mountainBeltCandidates;
    const mountains = g.mountainSystems.map(m => {
        const c = (set.mountainBeltCandidates || set.candidates).find(row =>
            row.recordDraft?.mountainSystemId === m.mountainSystemId);
        return {id:m.mountainSystemId,start:c.spineStartPoint,end:c.spineEndPoint};
    });
    const records = world.phase2.regionalIslandEnvironmentalProjection.records;
    const islands = r.islandRecords.map(({islandId,physicalOrigin,landRuns,anchor,areaCells}) => {
        const p = records.find(item => item.islandId === islandId);
        assert.equal(p.landCellCount,areaCells);
        const {localClimate,localPressure,localRecovery,runoffPotential,inheritedSignals,waterAccess} = p;
        return {islandId,physicalOrigin,landRuns,anchor,areaCells,localClimate,localPressure,localRecovery,
            runoffPotential,inheritedSignals,waterAccess};
    });
    fs.writeFileSync(join(dir,seed+'-projection.json'),JSON.stringify({seed,lanes,mountains,passages,islands}));
    console.log(seed,lanes.length,mountains.length,islands.length);
}
