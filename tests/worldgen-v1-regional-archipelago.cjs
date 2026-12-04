'use strict';

const assert = require('node:assert/strict');

function inspectRegionalArchipelago(result, macro) {
    const geography = result.phase1.macroGeographyPackage;
    const regional = geography.regionalArchipelago;
    assert(regional?.islandRecords.length, 'A published macro archipelago needs inherited regional terrain');
    assert.deepEqual(macro.validateRegionalArchipelago(regional, geography), []);
    const debug = result.diagnostics.physicalWorldDebugBundle;
    const { payload } = debug.intermediateOutputs.find(row => row.artifactId === 'foundation_geometry_regionalArchipelagoSurface');
    const { payload: macroElevation } = debug.fieldSnapshots.find(row => row.artifactId === 'foundation_field_finalRelativeElevationField');
    const { payload: topology } = debug.intermediateOutputs.find(row => row.artifactId === 'foundation_geometry_coastalAccessTopology');
    const { payload: seaLevel } = debug.intermediateOutputs.find(row => row.artifactId === 'foundation_geometry_seaLevelModel');
    const { payload: uplift } = debug.fieldSnapshots.find(row => row.artifactId === 'foundation_field_offshoreHotspotUpliftField');
    assert.equal(payload.archipelagoId, regional.archipelagoId);
    assert.equal(payload.sourceHotspotSeedId, seaLevel.hotspotChain.hotspotSeedId);
    assert.deepEqual(payload.islandRecords, regional.islandRecords);
    assert.deepEqual(payload.waterNetwork, regional.waterNetwork);
    assert.deepEqual(payload.vents, regional.sourceVents);
    assert.deepEqual(macro.measureRegionalCarrierCapacity(regional.islandRecords, regional.waterNetwork), regional.summary.areaSensitivity);
    assert(Object.isFrozen(regional.islandRecords[0]), 'Regional geography must freeze with Phase 1');
    assert.deepEqual(regional.processAttempts.at(-1).unresolvedMacroIslandIds, []);
    const { signedRelativeElevation: bed, grid } = payload;
    const { width, height, originX, originY, subdivision } = grid;
    assert.equal(bed.length, width * height);
    const inheritedRaster = macro.decodeRegionalElevation(regional);
    assert.equal(inheritedRaster.length, bed.length);
    assert(inheritedRaster.every((elevation, cell) => elevation === bed[cell]), 'Canonical elevation differs from the measured surface');
    const islandById = new Map(regional.islandRecords.map(row => [row.islandId, row]));
    for (const evidence of regional.continuityEvidence) {
        const path = islandById.get(evidence.islandId).physicalOrigin.restoredSeparationPath;
        assert.deepEqual(Array.from(evidence.inheritedElevations), path.map(cell => payload.inheritedElevation[cell]));
        assert(evidence.elevationsWithoutCuttingProcess.every(height => height > 0));
    }
    const worldSeed = result.phase0.outputs.phase0Bundle.worldSeedProfile.worldSeed;
    if ([2220939230, 2546155002, 792866484].includes(worldSeed)) {
        assert(regional.continuityEvidence.length > 0, 'Measured fragment lost its physical continuity witness');
    }
    const expectedParents = new Map(topology.islands.map(row => [row.islandId, 0]));
    const vents = new Map(payload.vents.map(row => [row.ventId, row]));
    const availableUplift = uplift.values.reduce((sum, value) => sum + value, 0);
    const regionalUplift = payload.vents.reduce((sum, row) => sum + Math.PI * row.rise * row.radius ** 2 / 2, 0);
    assert(regionalUplift <= availableUplift + 1e-9);
    const macroGraph = debug.graphSnapshots.find(row => row.sourceLayerId === 'seaConnectivityGraph').payload;
    const projection = macro.measureRegionalWaterProjection({ grid, signed: bed }, macroElevation.width);
    assert.equal(regional.waterContinuityModel, 'refined_cardinal_water_v1');
    assert.deepEqual(regional.sourceGraphIds, []);
    for (const edge of macroGraph.edges) {
        const path = edge.waterPathCellIndices || [];
        assert(path.every((cell, index) => !index || macro.allowsRegionalWaterStep(projection, path[index - 1], cell)),
            `Regional shore blocks macro lane ${edge.edgeId}`);
    }
    for (let y = 0; y < height; y += subdivision) {
        for (let x = 0; x < width; x += subdivision) {
            const sourceCell = (originY + y / subdivision) * macroElevation.width + originX + x / subdivision;
            assert(Math.abs(bed[y * width + x] - macroElevation.values[sourceCell]) < 1e-7, 'Regional height drift at parent anchor');
        }
    }
    for (const island of regional.islandRecords) {
        for (const id of island.physicalOrigin.macroIslandIds) {
            assert(expectedParents.has(id));
            if (island.physicalOrigin.macroIslandIds.length === 1) {
                expectedParents.set(id, expectedParents.get(id) + 1);
            }
        }
        const cells = island.landRuns.flatMap(([cell, length]) => Array.from({ length }, (_, offset) => cell + offset));
        assert(cells.every(cell => bed[cell] > 0));
        const unexplored = new Set(cells.slice(1));
        const queue = [cells[0]];
        for (let cursor = 0; cursor < queue.length; cursor += 1) {
            macro.forEachCardinalNeighbor(queue[cursor], width, bed.length, neighbor => {
                if (unexplored.delete(neighbor)) queue.push(neighbor);
            });
        }
        assert.equal(queue.length, cells.length, island.islandId);
        assert(island.shoreEdges.every(([land, water]) => bed[land] > 0 && bed[water] <= 0));
        const meanDepth = island.shoreEdges.reduce((sum, [, water]) => sum - bed[water], 0) / island.shoreEdges.length;
        assert(Math.abs(meanDepth - island.nearshoreDepth.mean) < 1e-6);
        if (island.physicalOrigin.mechanism === 'volcanic_satellite') {
            assert(island.physicalOrigin.volcanicRaisedCells > 0);
            assert(island.physicalOrigin.regionalVentIds.length > 0);
            const dominantVent = vents.get(island.physicalOrigin.primaryRegionalVentId);
            assert.equal(dominantVent?.parentPeakCell, island.physicalOrigin.parentPeakCell);
            assert(island.physicalOrigin.regionalVentIds.includes(dominantVent.ventId));
        }
        if (['fault_fragment', 'erosional_fragment'].includes(island.physicalOrigin.mechanism)) {
            const mechanism = island.physicalOrigin.mechanism === 'fault_fragment' ? 2 : 3;
            const witness = island.physicalOrigin.restoredSeparationPath;
            assert(witness?.length >= 3);
            assert(witness.slice(1, -1).every(cell => payload.inheritedElevation[cell] > 0 && bed[cell] <= 0
                && payload.verticalChangeMechanism[cell] === mechanism));
        }
        assert(island.physicalOrigin.regionalVentIds.every(id => vents.has(id)));
    }
    for (const [id, count] of expectedParents) assert(count >= 1, `Inherited island ${id} was removed or merged`);
    for (const link of regional.waterNetwork.links) {
        assert(link.waterPathCellIndices.every(cell => bed[cell] <= 0));
        assert.equal(link.distanceMacroCellUnits, (link.waterPathCellIndices.length - 1) / subdivision);
    }
    const env=regional.islandEnvironment;
    assert(env?.records.length===regional.islandRecords.length);
    assert.deepEqual(macro.validateRegionalIslandEnvironment(regional,geography),[]);
    const projected=result.phase2.regionalIslandEnvironmentalProjection;
    assert.equal(projected.records.length,env.records.length);
    for(const [i,row] of env.records.entries()){
        const output=projected.records[i];
        assert.equal(output.islandId,row.islandId);
        assert.deepEqual(output.localClimate,row.climate);
        assert.equal(output.runoffPotential,row.runoffPotential);
        for(const signal of Object.values(output.inheritedSignals)){
            assert(signal.coveredLandCells<=row.landCellCount-row.unmatchedClimateCells);
            assert.equal(signal.value===null,signal.coveredLandCells===0);
        }
    }
    return {...regional.summary,environment:{recordCount:env.records.length,
        unmatchedClimateCells:env.records.reduce((sum,row)=>sum+row.unmatchedClimateCells,0),
        runoffRange:[Math.min(...env.records.map(row=>row.runoffPotential)),Math.max(...env.records.map(row=>row.runoffPotential))]}};
}

function verifyRegionalNetworkFixture(macro) {
    const width = 5;
    const height = 5;
    const signed = [
        -1, -1, -1, -1, -1,
        -1, 0.5, 0.5, 0.5, -1,
        -1, 0.5, -0.2, 0.5, -1,
        -1, 0.5, 0.5, 0.5, -1,
        -1, -1, -1, -1, -1
    ];
    const island = { islandId: 'region', shoreEdges: [[7, 12], [6, 5]] };
    const { landfalls } = macro.buildRegionalArchipelagoWaterNetwork([island], { grid: { width, height, subdivision: 1 }, signed });
    assert.deepEqual(landfalls, [{ islandId: 'region', landCell: 6, waterCell: 5 }], 'Landfall must reach outside water');
    return { enclosedWaterRejected: true };
}

function verifyRegionalProcessFixture(macro) {
    const width = 13;
    const cells = width * width;
    const source = {
        bed: { width, height: width, values: new Array(cells).fill(-0.003) },
        hotspotUplift: new Array(cells).fill(0),
        fracture: new Array(cells).fill(0),
        storm: new Array(cells).fill(0),
        topology: { islands: [{ cellIndices: [84] }] },
        chain: { trailVector: { x: 1, y: 0 }, peaks: [{ x: 6, y: 6, radius: 3, cellIndex: 84 }] },
        regionalSeed: 427
    };
    const control = macro.buildRegionalArchipelagoSurface(source);
    assert.equal(control.vents.length, 0);
    assert(control.signed.every(value => value <= 0), 'Submerged crust without uplift must stay submerged');
    const profile = [-0.07, -0.06, -0.042, -0.02, 0.02, 0.125, 0.21, 0.25, 0.26, 0.275, 0.25, 0.18, 0.13];
    const terrain = profile.flatMap((_, row) => profile.map((value, column) => value + row * column / 10000));
    const reconstruct = values => macro.buildRegionalArchipelagoSurface({
        ...source, bed: { ...source.bed, values }, processScale: 0
    });
    const refined = reconstruct(terrain);
    const transposed = reconstruct(terrain.map((_, cell) => terrain[cell % width * width + Math.floor(cell / width)]));
    const { width: fineWidth, subdivision } = refined.grid;
    for (const [cell, elevation] of refined.inherited.entries()) {
        const column = cell % fineWidth;
        const row = Math.floor(cell / fineWidth);
        const left = Math.floor(column / subdivision);
        const top = Math.floor(row / subdivision);
        const right = Math.min(width - 1, left + 1);
        const bottom = Math.min(width - 1, top + 1);
        const corners = [terrain[top * width + left], terrain[top * width + right],
            terrain[bottom * width + left], terrain[bottom * width + right]];
        assert(elevation >= Math.fround(Math.min(...corners)) && elevation <= Math.fround(Math.max(...corners)));
        assert.equal(elevation, transposed.inherited[column * fineWidth + row]);
        if (column % subdivision === 0 && row % subdivision === 0) assert.equal(elevation, Math.fround(corners[0]));
        if (Math.max(...corners) <= 0.05) {
            const dx = column / subdivision - left;
            const dy = row / subdivision - top;
            const [nw, ne, sw, se] = corners;
            assert.equal(elevation, Math.fround((nw * (1 - dx) + ne * dx) * (1 - dy) + (sw * (1 - dx) + se * dx) * dy));
        }
    }
    const seam = 6 * subdivision * (fineWidth + 1);
    const oldJump = Math.abs(terrain[84 - 1] - 2 * terrain[84] + terrain[84 + 1]) / subdivision;
    const newJump = Math.abs(refined.inherited[seam - 1] - 2 * refined.inherited[seam] + refined.inherited[seam + 1]);
    assert(newJump < oldJump, 'The reconstructed slope must turn across the cell, rather than at the parent sample');
    const volcanicSupport = [...source.hotspotUplift];
    volcanicSupport[84] = 0.24;
    const volcanic = macro.buildRegionalArchipelagoSurface({ ...source, hotspotUplift: volcanicSupport });
    assert(volcanic.vents.length > 0);
    assert(volcanic.signed.every((value, cell) => value >= control.signed[cell]), 'Volcanic lift cannot excavate the shelf');
    const fractured = macro.buildRegionalArchipelagoSurface({ ...source, fracture: new Array(cells).fill(1) });
    assert(fractured.mechanisms.some((value, index) => value === 2 && fractured.signed[index] > 0));
    const coastalBed = new Array(cells).fill(0.002).map((height, cell) => cell % width < 6 ? -height : height);
    const wetSource = { ...source, bed: { ...source.bed, values: coastalBed }, storm: new Array(cells).fill(1) };
    const eroded = macro.buildRegionalArchipelagoSurface(wetSource);
    assert(eroded.mechanisms.some((value, index) => value === 3 && eroded.signed[index] <= 0));
    const lake = macro.buildRegionalArchipelagoSurface({ ...wetSource,
        seafloor: { values: new Array(cells).fill(0), valueEncoding: ['inland_water'] } });
    assert.deepEqual(lake.inherited, eroded.inherited);
    assert(lake.waveLowering.every(value => value === 0) && eroded.waveLowering.some(value => value > 0));
    const strip = { originX: 0, originY: 0, width: 5, height: 5, subdivision: 4 };
    const water = new Float32Array(25).fill(-1);
    water[2] = 1;
    const detached = surface => macro.measureRegionalWaterProjection({ grid: strip, signed: surface }, 2);
    assert(macro.allowsRegionalWaterStep(detached(water), 0, 1));
    for (let y = 0; y < 5; y += 1) water[y * 5 + 2] = 1;
    assert(!macro.allowsRegionalWaterStep(detached(water), 0, 1));

    const grid = { originX: 0, originY: 0, width: 7, height: 5, subdivision: 1 };
    const inherited = new Array(35).fill(-0.02);
    inherited[15] = 0.3;
    inherited[19] = 0.3;
    const signed = [...inherited];
    signed[16] = 0.08;
    signed[17] = 0.01;
    signed[18] = 0.06;
    signed[29] = 0.05;
    const mechanisms = new Uint8Array(35);
    const separated = macro.preserveRegionalWaterSeparations({ grid, signed, inherited, mechanisms },
        [{ cellIndices: [15] }, { cellIndices: [19] }], 7);
    assert.equal(separated, 1);
    assert.equal(signed[17], inherited[17]);
    assert.equal(mechanisms[17], 4);
    assert.deepEqual([signed[16], signed[18], signed[29]], [0.08, 0.06, 0.05]);
    const cut = { grid, signed, inherited, mechanisms };
    inherited[17] = 0.01;
    signed[17] = -0.02;
    mechanisms[17] = 3;
    assert.deepEqual(macro.traceRestoredLandConnection(cut, [15, 16], [[16, 17]], 3), [16, 17, 18]);
    assert.equal(macro.traceRestoredLandConnection(cut, [15, 16], [[16, 17]], 2), null);
    signed[18] = -0.04;
    signed[10] = -0.04;
    signed[24] = -0.04;
    assert.equal(macro.traceRestoredLandConnection(cut, [15, 16], [[16, 17]], 3), null,
        'Erosion near a shoreline cannot count as fragmentation without a separate destination');
    return { noUnsupportedEmergence: true, sharedParentSamplesAndLocalRange: true, symmetricReconstruction: true,
        inheritedSlopeJump: { linear: oldJump, reconstructed: newJump }, faultUpliftExercised: true, erosionExercised: true,
        inheritedSaddlePreservesIndependentUplift: true, independentlyRestoredSeparation: true };
}

function verifyRegionalCarrierFixture(macro) {
    const islands = ['a','b','c','d','e'].map((islandId, i) => ({ islandId, areaMacroCellUnits: i === 1 ? 0.125 : 1 }));
    const network = { landfalls: islands.map(({islandId}) => ({ islandId })),
        links: [{fromIslandId:'a',toIslandId:'b'}, {fromIslandId:'b',toIslandId:'c'}, {fromIslandId:'d',toIslandId:'e'}] };
    const row = macro.measureRegionalCarrierCapacity(islands, network).find(row => row.minAreaMacroCellUnits === 0.25);
    assert.equal(row.openWaterLandfallCount, 4);
    assert.equal(row.largestConnectedEligibleCount, 2, 'Separate water networks must not be counted together');
    const width = 9, height = 7, grid = {originX:0,originY:0,width,height,subdivision:1};
    const signed = new Float32Array(width * height).fill(-0.2);
    const cells = [];
    for (let y=2; y<=4; y++) for (let x=1; x<=3; x++) { cells.push(y*width+x); signed[y*width+x]=0.1; }
    signed[3*width+2]=0.3;
    const surface = {grid,signed,inherited:signed.slice(),mechanisms:new Uint8Array(signed.length),ventByCell:new Int32Array(signed.length).fill(-1),vents:[]};
    const topology = {islands:[{islandId:'source',cellIndices:cells}]};
    const chain = {sourcePlateId:'plate',peaks:[{cellIndex:29,x:2,y:3,radius:2}]};
    const [island] = macro.extractRegionalArchipelagoIslands(surface,topology,chain,width).islandRecords;
    const land = new Set(cells);
    assert.deepEqual(macro.validateRegionalIslandSurface(island,land,grid,signed), []);
    assert(macro.validateRegionalIslandSurface(island,new Set(cells.slice(1)),grid,signed).length);
    assert(macro.validateRegionalIslandSurface({...island,shoreEdges:island.shoreEdges.slice(1)},land,grid,signed).length);
    assert(macro.validateRegionalIslandSurface({...island,elevation:{...island.elevation,mean:0.8}},land,grid,signed).length);
    const joined=signed.slice(); joined[3*width+4]=0.1;
    assert(macro.validateRegionalIslandSurface(island,land,grid,joined).length);
    return {distinctWaterNetworks:true,smallTransitIslandAllowed:true,completeLandComponent:true,completeShoreline:true,measuredElevation:true};
}


function verifyRegionalEnvironmentFixture(macro) {
    const grid={originX:0,originY:0,width:5,height:5,subdivision:1};
    const signed=new Float32Array(25).fill(-0.2);
    signed[11]=0.1; signed[12]=0.4; signed[13]=0.2;
    const open=new Uint8Array(25).fill(1);
    const cells=[11,12,13];
    const low=macro.measureIslandDrainage(cells,grid,signed,()=>0.2,open);
    const high=macro.measureIslandDrainage(cells,grid,signed,()=>0.8,open);
    assert.deepEqual(low.map(({outletCellIndex,contributingCells})=>({outletCellIndex,contributingCells})),
        high.map(({outletCellIndex,contributingCells})=>({outletCellIndex,contributingCells})));
    assert.equal(low.reduce((a,b)=>a+b.contributingCells,0),3);
    assert(Math.abs(high.reduce((a,b)=>a+b.runoffPotential,0)-2.4)<1e-6);
    const bowl=new Float32Array(25).fill(0.6);bowl[12]=0.1;
    const [sink]=macro.measureIslandDrainage([12],grid,bowl,()=>0.5,open);
    assert.equal(sink.receiver,'local_depression');
    return {drainageConservesArea:true,wetnessChangesRunoffNotGeometry:true,depressionNotAssumedWater:true};
}

module.exports = { inspectRegionalArchipelago, verifyRegionalNetworkFixture, verifyRegionalProcessFixture, verifyRegionalCarrierFixture, verifyRegionalEnvironmentFixture };
