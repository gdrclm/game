'use strict';

const { createHash } = require('node:crypto');
const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const [checkout, ...seeds] = process.argv.slice(2);
const { worldgenMacro: macro, worldgenFoundation, worldgenPhase2 } =
    require(resolve(checkout, 'js/worldgen/foundation/node.cjs')).loadWorldGen();
const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');

function measureSteps(surface, macroWidth) {
    const { grid, signed } = surface;
    const { width, height, originX, originY, subdivision } = grid;
    const point = cell => [(cell % macroWidth - originX) * subdivision,
        (Math.floor(cell / macroWidth) - originY) * subdivision];
    const inside = ([x, y]) => x >= 0 && y >= 0 && x < width && y < height;
    const cache = new Map();

    function inspect(a, b) {
        if (b < a) return inspect(b, a);
        const key = a * 2 + Number(b - a === macroWidth);
        if (cache.has(key)) return cache.get(key);
        const start = point(a), end = point(b);
        if (!inside(start) || !inside(end)) return undefined;
        const [x, y] = start;
        const [endX, endY] = end;
        const first = y * width + x, last = endY * width + endX;
        if (signed[first] > 0 || signed[last] > 0) return null;
        const horizontal = y === endY;
        const left = Math.max(0, x - (horizontal ? 0 : subdivision));
        const right = Math.min(width - 1, endX + (horizontal ? 0 : subdivision));
        const top = Math.max(0, y - (horizontal ? subdivision : 0));
        const bottom = Math.min(height - 1, endY + (horizontal ? subdivision : 0));
        const distance = new Map([[first, 0]]);
        for (const [cell, steps] of distance) {
            if (cell === last) {
                const length = steps / subdivision;
                cache.set(key, length);
                return length;
            }
            macro.forEachCardinalNeighbor(cell, width, signed.length, next => {
                const nx = next % width, ny = Math.floor(next / width);
                if (!distance.has(next) && signed[next] <= 0 && nx >= left && nx <= right && ny >= top && ny <= bottom) {
                    distance.set(next, steps + 1);
                }
            });
        }
        cache.set(key, null);
        return null;
    }
    return inspect;
}

// Join wet fine cells inside the window and wet macro cells outside it.
// The seam uses shared wet samples. This checks reachability of the already
// selected terminals without imposing a two-cell search radius on wet detours.
function measureTerminalReachability(surface, macroField, graph) {
    const { grid, signed } = surface;
    const { width, height, subdivision, originX, originY } = grid;
    const coarseWidth = macroField.width;
    const coarse = macroField.values;
    const offset = signed.length;
    const parent = new Int32Array(offset + coarse.length).fill(-1);
    function root(cell) {
        while (parent[cell] !== cell) {
            parent[cell] = parent[parent[cell]];
            cell = parent[cell];
        }
        return cell;
    }
    function join(a, b) {
        if (parent[a] >= 0 && parent[b] >= 0) parent[root(a)] = root(b);
    }
    function fineAnchor(cell) {
        const x = (cell % coarseWidth - originX) * subdivision;
        const y = (Math.floor(cell / coarseWidth) - originY) * subdivision;
        return x >= 0 && x < width && y >= 0 && y < height ? y * width + x : -1;
    }
    function carrierCell(cell) {
        const anchor = fineAnchor(cell);
        return anchor < 0 ? offset + cell : anchor;
    }
    for (let cell = 0; cell < signed.length; cell += 1) {
        if (signed[cell] > 0) continue;
        parent[cell] = cell;
        if (cell % width) join(cell, cell - 1);
        if (cell >= width) join(cell, cell - width);
    }
    for (let cell = 0; cell < coarse.length; cell += 1) {
        if (coarse[cell] <= 0 && fineAnchor(cell) < 0) parent[offset + cell] = offset + cell;
    }
    for (let cell = 0; cell < coarse.length; cell += 1) {
        if (parent[offset + cell] < 0) continue;
        macro.forEachCardinalNeighbor(cell, coarseWidth, coarse.length, next => {
            const anchor = fineAnchor(next);
            if (coarse[next] <= 0) join(offset + cell, anchor < 0 ? offset + next : anchor);
        });
    }
    const pairs = new Set(graph.edges.map(e => [e.fromNodeId, e.toNodeId].sort().join('|')));
    const terminals = graph.nodes.filter(n => Number.isSafeInteger(n.waterCellIndex));
    const accessible = terminals.map(({ waterCellIndex }) => {
        const cell = carrierCell(waterCellIndex);
        return parent[cell] >= 0 ? root(cell) : null;
    });
    const missing = [], unsupported = [];
    for (let i = 0; i < terminals.length; i += 1) {
        for (let j = i + 1; j < terminals.length; j += 1) {
            const measured = accessible[i] !== null && accessible[i] === accessible[j];
            const published = pairs.has([terminals[i].nodeId, terminals[j].nodeId].sort().join('|'));
            const cells = [terminals[i].waterCellIndex, terminals[j].waterCellIndex];
            if (measured && !published) missing.push(cells);
            if (published && !measured) unsupported.push(cells);
        }
    }
    function traceMissedPair([from, to]) {
        const source = carrierCell(from), target = carrierCell(to);
        const previous = new Int32Array(parent.length).fill(-1);
        const queue = [source];
        previous[source] = source;
        function visit(next, cell) {
            if (parent[next] < 0 || previous[next] >= 0) return;
            previous[next] = cell;
            queue.push(next);
        }
        for (let i = 0; i < queue.length && previous[target] < 0; i += 1) {
            const cell = queue[i];
            if (cell >= offset) {
                macro.forEachCardinalNeighbor(cell - offset, coarseWidth, coarse.length, next => {
                    if (coarse[next] <= 0) visit(carrierCell(next), cell);
                });
            } else {
                macro.forEachCardinalNeighbor(cell, width, offset, next => visit(next, cell));
                const x = cell % width, y = Math.floor(cell / width);
                if (x % subdivision || y % subdivision) continue;
                const anchor = (originY + y / subdivision) * coarseWidth + originX + x / subdivision;
                if (coarse[anchor] > 0) continue;
                macro.forEachCardinalNeighbor(anchor, coarseWidth, coarse.length, next => {
                    if (fineAnchor(next) < 0) visit(offset + next, cell);
                });
            }
        }
        assert(previous[target] >= 0);
        const path = [];
        for (let cell = target;; cell = previous[cell]) {
            if (cell < offset) path.push([originX + cell % width / subdivision,
                originY + Math.floor(cell / width) / subdivision]);
            else path.push([(cell - offset) % coarseWidth, Math.floor((cell - offset) / coarseWidth)]);
            if (cell === source) break;
        }
        return { from, to, path: path.reverse() };
    }
    return { terminals: terminals.length, wetTerminalComponents: new Set(accessible.filter(n => n !== null)).size,
        missing, unsupported, witness: missing.length ? traceMissedPair(missing[0]) : undefined };
}

let evidence;
let synthesis;
const engine = worldgenPhase2.createPhase2Engine;
worldgenPhase2.createPhase2Engine = (...params) => {
    const active = engine(...params);
    return { ...active, run: (...args) => {
        const result = active.run(...args);
        const means = fields => Object.fromEntries(Object.entries(fields || {}).map(([id, row]) =>
            [id, { mean: row.summary?.mean, readability: row.readabilityValue }]));
        const { pressureFieldPackage, environmentalRhythmPackage } = result.output;
        synthesis = { pressure: means(pressureFieldPackage?.synthesized), rhythm: means(environmentalRhythmPackage?.synthesized) };
        return result;
    } };
};
const build = macro.buildMacroGeographyPackage;
macro.buildMacroGeographyPackage = input => {
    const geography = build(input);
    const graph = input.connectivityGraph.outputs.intermediateOutputs;
    const surface = input.regionalArchipelago?.surface;
    const routes = geography.marineRouteGeometry;
    if (!surface) return geography;
    const step = measureSteps(surface, geography.worldBounds.width);
    let nominal = 0, measured = 0, detours = 0, unsupported = 0, outside = 0;
    for (const { legs } of routes) for (const { waterPathCellIndices: path } of legs) {
        for (let i = 1; i < path.length; i += 1) {
            const length = step(path[i - 1], path[i]);
            if (length === undefined) outside += 1;
            else if (length === null) unsupported += 1;
            else {
                nominal += 1;
                measured += length;
                if (length > 1) detours += 1;
            }
        }
    }
    const carrier = input.regionalArchipelago.regionalGeography;
    if (carrier.waterContinuityModel) assert.equal(unsupported, 0, 'One-way candidate has an unverified leg');
    const ablated = { ...input, connectivityGraph: { ...input.connectivityGraph,
        outputs: { ...input.connectivityGraph.outputs, intermediateOutputs: { ...graph,
            seaConnectivityGraph: { ...graph.seaConnectivityGraph, edges: [] } } } } };
    const rebuilt = macro.buildRegionalArchipelago(ablated);
    const raster = hash(carrier.elevationRaster);
    evidence = { raster, withRoutesOmitted: hash(rebuilt.regionalGeography.elevationRaster),
        routeCount: routes.length, ports: graph.coastalAccessTopology.ports.map(row => row.waterCellIndex),
        laneCount: graph.seaConnectivityGraph.edges.length, nominal, measured, detours, unsupported, outside,
        pathWeather: geography.marineRouteSurvey.weatherByRoute, pressureInputs: geography.macroRoutes.map(row =>
            [row.routeId, row.baseCost, row.fragility, row.redundancy]),
        geometry: hash(routes) };
    if (carrier.waterContinuityModel) {
        evidence.stitchedReachability = measureTerminalReachability(surface,
            input.marineCarving.outputs.fields.finalRelativeElevationField, graph.seaConnectivityGraph);
    }
    return geography;
};
for (const seed of seeds.map(Number)) {
    evidence = synthesis = undefined;
    try {
        worldgenFoundation.runWorldGenFoundation(seed);
        console.log(JSON.stringify({ seed, exported: true, evidence, synthesis }));
    } catch (error) {
        if (!evidence) throw error;
        console.log(JSON.stringify({ seed, exported: false, reason: error.message, evidence, synthesis,
            ...(error.phase === 'phase1' && { phase1Validation: error.evidence?.phase1Report }), checks:
            Object.values(error.evidence?.phase2Report || {}).flatMap(x => x?.checks || [])
                .filter(x => x.status !== 'pass').map(x => [x.checkId, x.details]) }));
    }
}
