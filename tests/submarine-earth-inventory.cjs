'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { solveWaterInventory } = require('./submarine-water-inventory.cjs');

// USGS surface reservoirs in km³, NASA volumetric mean radius and full
// topographic range in km, NOAA Challenger Deep in km. Each scale is a
// separate mapping hypothesis for the uncalibrated V1 vertical coordinate.
const oceanVolume = 1338000000;
const surfaceIceVolume = 24064000;
const referenceArea = 4 * Math.PI * 6371 ** 2;
const scaleKm = Object.freeze({ 'earth-range': 20.4, 'earth-ocean-column': 10.935 });
const namespace = 'macro.hydrosphere.surfaceLiquidInventoryEarthAnalogueV1';

function sourceInventory(macro, macroSeed, model) {
    assert(Object.hasOwn(scaleKm, model));
    const draw = macro.deriveMacroSubSeed(macroSeed, namespace);
    const liquidVolume = oceanVolume + surfaceIceVolume * (draw / 0xffffffff);
    const physicalColumnKm = liquidVolume / referenceArea;
    return { model, namespace, draw, physicalColumnKm, scaleKm: scaleKm[model],
        inventory: physicalColumnKm / scaleKm[model] };
}

function capacity(bed, level) {
    let wetCells = 0, deepest = 0, sum = 0;
    const wetDepths = [];
    for (const z of bed) {
        const depth = Math.max(0, level - z);
        if (depth > 0) wetDepths.push(depth);
        if (z <= level) wetCells += 1;
        sum += depth;
        deepest = Math.max(deepest, depth);
    }
    wetDepths.sort((a, b) => a - b);
    return { equivalentDepth: sum / bed.length, wetFraction: wetCells / bed.length,
        emergentFraction: 1 - wetCells / bed.length, meanDepth: wetCells ? sum / wetCells : 0,
        medianDepth: wetDepths[Math.floor(wetDepths.length / 2)] ?? 0, deepest };
}

function measureBasinCapacity(bed, width, level) {
    assert(bed.length % width === 0);
    const seen = new Uint8Array(bed.length);
    const queue = [];
    function visit(cell) {
        if (seen[cell] || bed[cell] > level) return;
        seen[cell] = 1;
        queue.push(cell);
    }
    for (let x = 0; x < width; x += 1) {
        visit(x);
        visit(bed.length - width + x);
    }
    for (let row = width; row < bed.length - width; row += width) {
        visit(row);
        visit(row + width - 1);
    }
    for (let i = 0; i < queue.length; i += 1) {
        const cell = queue[i];
        if (cell % width) visit(cell - 1);
        if (cell % width < width - 1) visit(cell + 1);
        if (cell >= width) visit(cell - width);
        if (cell + width < bed.length) visit(cell + width);
    }
    let open = 0, enclosed = 0, interiorWetCells = 0;
    for (const [cell, height] of bed.entries()) {
        if (height > level) continue;
        if (seen[cell]) open += level - height;
        else {
            enclosed += level - height;
            interiorWetCells += 1;
        }
    }
    const sum = (open + enclosed) / bed.length;
    assert(Math.abs(sum - capacity(bed, level).equivalentDepth) < 1e-12);
    return { open: open / bed.length, enclosed: enclosed / bed.length, interiorWetCells };
}

function compareInventories(macro, macroSeed, bed) {
    const sorted = bed.slice().sort((a, b) => a - b);
    const percentile = fraction => sorted[Math.floor((sorted.length - 1) * fraction)];
    const low = percentile(0.25);
    const high = percentile(0.75);
    // Move equal elevation-volume from the high quartile to the low one.
    // This controlled leveling uses neither geographic criteria nor a free
    // parameter from the observed export outcome.
    const shift = (high - low) / 10;
    const order = bed.map((_, i) => i).sort((a, b) => bed[a] - bed[b] || a - b);
    const moved = bed.slice();
    for (let i = 0; i < Math.floor(order.length / 4); i += 1) {
        moved[order[i]] += shift;
        moved[order[order.length - 1 - i]] -= shift;
    }
    assert(Math.abs(moved.reduce((sum, z, i) => sum + z - bed[i], 0) / bed.length) < 1e-12);
    const estimates = Object.keys(scaleKm).map(model => {
        const input = sourceInventory(macro, macroSeed, model);
        const level = solveWaterInventory(bed, input.inventory);
        const levelAfterLeveling = solveWaterInventory(moved, input.inventory);
        assert(levelAfterLeveling + 1e-12 >= level, 'Leveling should not create capacity at a fixed level.');
        return { ...input, level, ...capacity(bed, level), levelAfterLeveling,
            waterAfterLeveling: capacity(moved, levelAfterLeveling).equivalentDepth,
            wettedAreaAtOldLevel: capacity(moved, level).wetFraction };
    });
    return { bedHash: createHash('sha256').update(JSON.stringify(bed)).digest('hex'),
        hypsometry: Array.from({ length: 11 }, (_, i) => percentile(i / 10)), estimates, levelingShift: shift };
}

function installEarthInventory(macro, model, contact = 'nearest') {
    assert(['nearest', 'shared'].includes(contact), 'Use the same explicit contact model for each paired water scenario.');
    let current;
    const generate = macro.generateMacroGeographyEndToEnd;
    macro.generateMacroGeographyEndToEnd = input => {
        current = sourceInventory(macro, input.macroSeed, model);
        // Fix the contact interpretation for both study scenarios.
        // The released hybrid's switch currently consumes shoreline outcomes.
        const inheritedTectonics = macro.generateTectonicSkeleton(input);
        const tectonicSkeleton = contact === 'shared'
            ? macro.generateSharedFaceTectonicSkeleton(input, inheritedTectonics)
            : inheritedTectonics;
        return generate({ ...input, tectonicSkeleton });
    };
    macro.selectContinentalShoreline = (bed, bounds, _percentile, collect, raiseChain) => {
        const cutoff = solveWaterInventory(bed, current.inventory);
        const land = bed.map(z => Number(z > cutoff));
        const percentile = capacity(bed, cutoff).wetFraction;
        const offshore = raiseChain?.({ cutoff, percentile, land });
        const majorSizes = collect(land, bounds.width, bounds.height, 1).map(body => body.cellCount)
            .filter(count => count >= macro.getContinentMinimumSize(land.length)).sort((a, b) => b - a);
        return { cutoff, percentile, land, attempts: [{ cutoff, percentile, majorSizes,
            physicalEquivalentDepth: current.inventory }], offshore };
    };
}

module.exports = { capacity, measureBasinCapacity, compareInventories, installEarthInventory };
