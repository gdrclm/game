(() => {
    const macro = window.Game.systems.worldgenMacro;
    const NAMESPACE = 'macro.hydrosphere.referenceBasinInventoryV1';

    function referenceBasinWaterInventory(macroSeed, referenceDepth) {
        if (!Number.isFinite(referenceDepth) || referenceDepth <= 0) throw new Error('Missing reference basin scale.');
        const draw = macro.deriveMacroSubSeed(macroSeed, NAMESPACE);
        const curvature = 1 + draw / 0xffffffff;
        // Unit-area reference basin with depth d(r) = H(1 - r^p).
        // Integrating with respect to area gives H p / (p + 2).
        return { model: 'referenceBasinInventoryV1', namespace: NAMESPACE, draw, curvature, referenceDepth,
            equivalentDepth: referenceDepth * curvature / (curvature + 2) };
    }

    function solveIndependentWaterDatum(bed, equivalentDepth) {
        if (!bed.length || !bed.every(Number.isFinite) || !Number.isFinite(equivalentDepth) || equivalentDepth <= 0) {
            throw new Error('Finite elevations and a positive water inventory are required.');
        }
        const ordered = bed.slice().sort((a, b) => a - b);
        const targetVolume = equivalentDepth * bed.length;
        let summedElevation = 0;
        let level;
        for (let i = 0; i < ordered.length; i += 1) {
            summedElevation += ordered[i];
            level = (targetVolume + summedElevation) / (i + 1);
            if (i === ordered.length - 1 || level <= ordered[i + 1]) break;
        }
        return level;
    }

    function measureWaterAccommodation(bed, { width, height }, level) {
        if (bed.length !== width * height || width <= 0 || height <= 0) throw new Error('Water bed bounds mismatch.');
        const connected = new Uint8Array(bed.length);
        const openCells = [];
        function visit(cell) {
            if (!connected[cell] && bed[cell] <= level) {
                openCells.push(cell);
                connected[cell] = 1;
            }
        }
        for (let x = 0; x < width; x += 1) {
            visit(x);
            visit((height - 1) * width + x);
        }
        for (let y = 1; y < height - 1; y += 1) {
            visit(y * width);
            visit(y * width + width - 1);
        }
        for (let i = 0; i < openCells.length; i += 1) {
            macro.forEachCardinalNeighbor(openCells[i], width, bed.length, visit);
        }
        let openVolume = 0;
        let enclosedVolume = 0;
        let enclosedWetCells = 0;
        for (const [cell, elevation] of bed.entries()) {
            if (connected[cell]) openVolume += level - elevation;
            else if (elevation <= level) {
                enclosedVolume += level - elevation;
                enclosedWetCells += 1;
            }
        }
        return {
            openEquivalentDepth: openVolume / bed.length,
            enclosedEquivalentDepth: enclosedVolume / bed.length,
            equivalentDepth: (openVolume + enclosedVolume) / bed.length,
            openWetCells: openCells.length,
            enclosedWetCells
        };
    }

    function buildIndependentShoreline(bed, bounds, hotspotSeeds, inventory, collectComponents) {
        const volcanic = macro.depositInheritedHotspotChain(bed, bounds, hotspotSeeds);
        const cutoff = solveIndependentWaterDatum(volcanic.elevation, inventory.equivalentDepth);
        const preVolcanicLevel = solveIndependentWaterDatum(bed, inventory.equivalentDepth);
        const beforeVolcanism = measureWaterAccommodation(bed, bounds, preVolcanicLevel);
        const afterVolcanism = measureWaterAccommodation(volcanic.elevation, bounds, cutoff);
        const land = volcanic.elevation.map(z => Number(z > cutoff));
        if (volcanic.hotspotChain) {
            const peaks = new Set(volcanic.hotspotChain.peaks.map(row => row.cellIndex));
            volcanic.hotspotChain.distinctEmergenceCount = collectComponents(land, bounds.width, bounds.height, 1)
                .filter(body => body.cellCount >= 7 && body.cells.some(cell => peaks.has(cell))
                    && body.cells.every(cell => bed[cell] <= cutoff)).length;
        }
        return { cutoff, land, percentile: (afterVolcanism.openWetCells + afterVolcanism.enclosedWetCells) / bed.length,
            attempts: [], offshore: volcanic, waterDatum: { ...inventory, cutoff, preVolcanicLevel, beforeVolcanism, afterVolcanism } };
    }

    Object.assign(macro, { referenceBasinWaterInventory, solveIndependentWaterDatum, measureWaterAccommodation,
        buildIndependentShoreline });
})();
