'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { worldgenMacro: macro, worldgenFoundation } = require('../js/worldgen/foundation/node.cjs').loadWorldGen();
const digest = values => createHash('sha256').update(Buffer.from(values.buffer, values.byteOffset, values.byteLength)).digest('hex');

const build = macro.buildRegionalArchipelago;
let evidence;
macro.buildRegionalArchipelago = input => {
    const base = build(input);
    if (!base) return base;

    const volcanoes = region => {
        const vents = new Map(region.sourceVents.map(vent => [vent.ventId, vent]));
        return region.islandRecords.flatMap(row => {
            const { mechanism, parentPeakCell, primaryRegionalVentId } = row.physicalOrigin;
            if (mechanism !== 'volcanic_satellite') return [];
            const vent = vents.get(primaryRegionalVentId);
            assert(vent && vent.parentPeakCell === parentPeakCell);
            const area = row.areaMacroCellUnits;
            return [{ id: row.islandId, parent: parentPeakCell, area, x: row.anchor.x, y: row.anchor.y,
                compactness: 4 * Math.PI * area / row.shoreLengthMacroCellUnits ** 2,
                nearshoreDepth: row.nearshoreDepth.mean, rise: vent.rise }];
        });
    };
    const groups = rows => {
        const byParent = new Map();
        for (const row of rows) {
            if (!byParent.has(row.parent)) byParent.set(row.parent, []);
            byParent.get(row.parent).push(row);
        }
        return byParent;
    };
    const initial = volcanoes(base.regionalGeography);
    const grouped = groups(initial);
    const [parent] = [...grouped].sort((a, b) => b[1].length - a[1].length)[0] ?? [];
    const restoredCuts = base.regionalGeography.continuityEvidence.map(witness => {
        const island = base.regionalGeography.islandRecords.find(row => row.islandId === witness.islandId);
        const path = island.physicalOrigin.restoredSeparationPath;
        assert(path.every(cell => base.surface.inherited[cell] > 0));
        assert(path.slice(1, -1).every(cell => base.surface.signed[cell] <= 0
            && base.surface.bedWithoutCuttingProcess.get(cell) > 0));
        return { ...witness, area: island.areaMacroCellUnits, path, finalElevation: path.map(cell => base.surface.signed[cell]) };
    });
    evidence = { restoredCuts, initial };
    if (parent === undefined || grouped.size < 2) return base;

    const sourceMarine = input.marineCarving;
    const sourceUplift = sourceMarine.outputs.fields.offshoreHotspotUpliftField;
    const changedUplift = { ...sourceUplift, values: sourceUplift.values.slice() };
    const originalFeed = changedUplift.values[parent];
    changedUplift.values[parent] = 0;
    const withholdFeed = build({ ...input, marineCarving: { ...sourceMarine, outputs: { ...sourceMarine.outputs,
        fields: { ...sourceMarine.outputs.fields, offshoreHotspotUpliftField: changedUplift } } } });
    assert(withholdFeed && digest(base.surface.inherited) === digest(withholdFeed.surface.inherited));
    const withheld = volcanoes(withholdFeed.regionalGeography);
    const summaries = rows => [...groups(rows)].map(([source, islands]) => ({ source, count: islands.length,
        area: islands.reduce((total, row) => total + row.area, 0), islands: islands.map(row => row.id).sort() }));
    assert(!withheld.some(row => row.parent === parent));
    evidence.ablation = { parent, originalFeed, inheritedBed: digest(base.surface.inherited), baseline: summaries(initial),
        withheld: summaries(withheld), selectedVentCount: base.surface.vents.filter(vent => vent.parentPeakCell === parent).length,
        remainingFixedVents: withholdFeed.surface.vents.filter(vent => {
            const before = base.surface.vents.find(row => row.ventId === vent.ventId);
            return before?.rise === vent.rise && before.parentPeakCell === vent.parentPeakCell;
        }).length, totalVentsAfter: withholdFeed.surface.vents.length };
    return base;
};

for (const value of process.argv.slice(2)) {
    const seed = Number(value);
    assert(Number.isInteger(seed) && seed >= 0 && seed <= 0xffffffff);
    evidence = undefined;
    try {
        worldgenFoundation.runWorldGenFoundation(seed);
    } catch (error) {
        if (!error.phase) throw error;
    }
    assert(evidence, 'No regional causal evidence was produced');
    console.log(JSON.stringify({ seed, ...evidence }));
}
