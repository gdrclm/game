'use strict';
// Run from repository root with Node 22. Use an external directory for raw fields.
const assert = require('node:assert/strict');
const { writeFileSync } = require('node:fs');
const { join } = require('node:path');
const { createHash } = require('node:crypto');
const { worldgenMacro: macro, worldgenFoundation: foundation } =
    require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const [dir, ...seeds] = process.argv.slice(2);
const build = macro.buildMacroGeographyPackage;
let surface;
macro.buildMacroGeographyPackage = input => {
    surface = input.marineCarving.outputs.fields.finalRelativeElevationField;
    return build(input);
};
for (const seed of seeds.map(Number)) {
    const { attempt, world } = foundation.assessWorldSeed(seed);
    assert.equal(attempt.status, 'accepted');
    const g = world.phase1.macroGeographyPackage;
    const { grid, waterNetwork } = g.regionalArchipelago;
    const supported = macro.sampleContinentalCrust(g.continentalCrust);
    const land = surface.values.map(v => Number(v > 0));
    const major = macro.collectLandWaterComponents(land, surface.width, surface.height, 1)
        .filter(row => row.cellCount >= attempt.admission.minimumLandCells);
    const patches = macro.collectLandWaterComponents(land.map((v, i) => Number(v && supported[i] > 0.5)),
        surface.width, surface.height, 1);
    const cores = major.map(row => {
        const cells = new Set(row.cells);
        const patch = patches.filter(p => cells.has(p.cells[0])).sort((a,b) => b.cellCount - a.cellCount)[0];
        return patch?.cells ?? [];
    });
    assert.deepEqual(cores.map(row => row.length), attempt.admission.continents.map(row => row.largestContinentalPatchCells));
    const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
    const hashes = [hash(surface.values), hash(g.regionalArchipelago.elevationRaster)];
    const map = { seed, hashes, admission: attempt.admission, width: surface.width, height: surface.height,
        bed: surface.values, cores, grid, waterNetwork, regional: [...macro.decodeRegionalElevation(g.regionalArchipelago)] };
    writeFileSync(join(dir, seed + '.json'), JSON.stringify(map));
    console.log(seed, hashes, grid, attempt.admission.connected);
}
