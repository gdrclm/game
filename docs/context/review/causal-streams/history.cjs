'use strict';
// Run twice, once against the base archive and once against HEAD.
const assert = require('node:assert/strict');
const {resolve} = require('node:path');
const {createHash} = require('node:crypto');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const {worldgenFoundation:f, worldgenMacro:m} =
    require(resolve(process.argv[2] || '.', 'js/worldgen/foundation/node.cjs')).loadWorldGen();
const build = m.buildMacroGeographyPackage, generate = m.generateMacroGeographyEndToEnd;
let row;
m.buildMacroGeographyPackage = input=>{
    row.signed = hash(input.marineCarving.outputs.fields.finalRelativeElevationField.values);
    row.fracture = hash(input.tectonicSkeleton.outputs.fields.fractureMaskField.values);
    return build(input);
};
m.generateMacroGeographyEndToEnd = input=>{
    const out = generate(input);
    const g = out.macroGeographyPackage;
    row.regional = g.regionalArchipelago ? hash(g.regionalArchipelago.elevationRaster) : null;
    row.geography = hash(g);
    return out;
};
(async()=>{
    for (const seed of [2027808484,1168653571,42,3224355349]) {
        row = {seed};
        const stop = new AbortController();
        const result = await f.selectWorld(seed,{ generationVersion:f.generationVersions.independent,signal:stop.signal,onAttempt:()=>stop.abort()});
        assert.equal(result.cursor,1);
        assert.equal(result.generationVersion,'worldgen-v1-c3');
        const {world,...checkpoint} = result;
        const a = result.history[0][0];
        if (!world) assert.deepEqual(JSON.parse(JSON.stringify(await f.selectWorld(seed,{ generationVersion:f.generationVersions.independent,
            signal:stop.signal,resume:JSON.parse(JSON.stringify(result))
        }))),JSON.parse(JSON.stringify(result)));
        console.log(JSON.stringify({...row,status:result.status,history:hash(checkpoint),
            candidate:a.status,macroSeed:a.admission.macroSeed,reasons:a.admission.reasons,connected:a.admission.connected}));
    }
})().catch(e=>{ console.error(e); process.exitCode=1; });
