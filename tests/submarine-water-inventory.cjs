'use strict';

const assert = require('node:assert/strict');

// Dimensionless full-grid equivalent depth, supplied before observing bed
// geometry. No topology, eligibility or validation input enters this solver.
function solveWaterInventory(bed, equivalentDepth) {
    assert(bed.length && Number.isFinite(equivalentDepth) && equivalentDepth > 0);
    assert(bed.every(Number.isFinite));
    const sorted = bed.slice().sort((a, b) => a - b);
    const target = equivalentDepth * sorted.length;
    let sum = 0, cutoff = sorted[0];
    for (let i = 0; i < sorted.length; i += 1) {
        sum += sorted[i];
        cutoff = (target + sum) / (i + 1);
        if (cutoff <= sorted[i + 1]) break;
    }
    const recovered = bed.reduce((total, z) => total + Math.max(0, cutoff - z), 0) / bed.length;
    assert(Math.abs(recovered - equivalentDepth) < 1e-12);
    return cutoff;
}

function installInventoryIntervention(macro, referenceInventory) {
    assert.equal(solveWaterInventory([0, 0.25, 0.5, 0.75], 0.125), 0.375);
    let inventory;
    const build = macro.generateMacroGeographyEndToEnd;
    macro.generateMacroGeographyEndToEnd = input => {
        const seed = macro.deriveMacroSubSeed(input.macroSeed, 'macro.hydrosphere.inventoryExperiment');
        // Same independent source draw for both declared inventory scenarios.
        inventory = referenceInventory * (0.75 + (seed / 0xffffffff) * 0.5);
        let tectonicSkeleton = macro.generateTectonicSkeleton(input);
        if (process.env.PATHS_WATER_CONTACT === 'shared') {
            tectonicSkeleton = macro.generateSharedFaceTectonicSkeleton(input, tectonicSkeleton);
        }
        // Supplying the same physical tectonic bundle prevents legacy
        // eligibility feedback from switching contacts during the experiment.
        return build({ ...input, tectonicSkeleton });
    };
    macro.selectContinentalShoreline = (bed, bounds, ignoredPercentile, collect, raiseChain) => {
        const cutoff = solveWaterInventory(bed, inventory);
        const land = bed.map(z => Number(z > cutoff));
        const percentile = 1 - land.reduce((sum, cell) => sum + cell, 0) / land.length;
        const majorSizes = collect(land, bounds.width, bounds.height, 1).map(body => body.cellCount)
            .filter(count => count >= macro.getContinentMinimumSize(land.length)).sort((a, b) => b - a);
        // Existing diagnostics are measured after the solve. Provide the
        // direct volcanic response so legacy eligibility cannot refine it.
        return { cutoff, percentile, land, attempts: [{ cutoff, percentile, majorSizes,
            physicalEquivalentDepth: inventory }], offshore: raiseChain?.({ cutoff, percentile, land }) };
    };
}

module.exports = { solveWaterInventory, installInventoryIntervention };
