'use strict';
// Recover compact physical sources from the original observations, without
// a second pass through geography, admission or selection.
const { worldgenMacro:m } = require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const fs = require('node:fs');
const {join} = require('node:path');
const assert = require('node:assert/strict');
const digest = data=>require('node:crypto').createHash('sha256').update(JSON.stringify(data)).digest('hex');
const dir=process.argv[2];
const seen=new Set();
for (const name of fs.readdirSync(dir).sort()) {
    if (!name.endsWith('.jsonl')) continue;
    for (const line of fs.readFileSync(join(dir,name),'utf8').trim().split('\n')) {
        const r=JSON.parse(line);
        if (!r.observation || seen.has(r.seed)) continue;
        seen.add(r.seed);
        const input={macroSeed:r.admission.macroSeed,worldBounds:{width:256,height:128}};
        const {fields,intermediateOutputs:k}=m.generateObservedContactTectonicSkeleton({...input,finiteContact:true}).outputs;
        const rows=k.plateBoundaryClassification.boundaryClassifications;
        const source=r.observation.morphology.sourceHashes;
        assert.equal(digest(rows.map(({loadSpan,...rest})=>rest)),source.contacts);
        assert.equal(digest(k.plateSeedDistribution.plateSeeds),source.plates);
        const control=m.generateUpliftField({...input,plateSeedDistribution:k.plateSeedDistribution,
            plateMotionVectors:k.plateMotionVectors,plateBoundaryClassification:{
                ...k.plateBoundaryClassification,boundaryClassifications:rows.map(({loadSpan,...rest})=>rest)
            }});
        const hashes=[digest(control.values),digest(fields.upliftField.values)];
        const points=p=>[p.x,p.y];
        const contacts=rows.map(b=>({id:b.boundaryId,centre:Object.values(b.seedPoints).map(points),
            face:b.loadSpan.map(points),potential:b.futureSignals.upliftPotential}));
        console.log(JSON.stringify({seed:r.seed,hashes,contacts,radius:control.influenceModel.influenceRadius}));
    }
}
