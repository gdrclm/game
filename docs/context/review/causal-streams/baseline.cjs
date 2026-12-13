'use strict';
// Run with a clean archive of b4dcda4 or against this checkout.
const { resolve } = require('node:path');
const { createHash } = require('node:crypto');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const { worldgenFoundation: f, worldgenPhase0: p } =
    require(resolve(process.argv[2] || '.', 'js/worldgen/foundation/node.cjs')).loadWorldGen();
for (const seed of [2027808484,1168653571,42,3224355349]) {
    const frozen = p.createPhase0OrchestrationAdapter().run(seed);
    const { worldSubSeedMap } = frozen.outputs.phase0Bundle;
    for (const generationVersion of ['worldgen-v1-c3','worldgen-v1-legacy']) {
        const row = { seed, generationVersion, worldSubSeedMap, phase0: hash(frozen) };
        try {
            const { admission, ...world } = f.runWorldGenFoundation(seed, { generationVersion, includeAdmission: true });
            Object.assign(row, { strict: hash(world), phase1: hash(world.phase1), phase2: hash(world.phase2),
                admission: hash(admission), eligible: admission.eligible });
        } catch (e) {
            if (!['retryable_gameplay','geographic'].includes(e.kind)) throw e;
            Object.assign(row, { strict: false, phase: e.phase, kind: e.kind, evidence: hash(e.evidence),
                decision: e.evidence.decision?.predicates, eligible: e.evidence.admission?.eligible });
        }
        console.log(JSON.stringify(row));
    }
}
