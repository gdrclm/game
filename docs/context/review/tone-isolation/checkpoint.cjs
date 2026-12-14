'use strict';
// Demonstrate why a future derivation cannot share the current checkpoint identity.
// A single real assessment, then cancellation. Neither resume evaluates a seed.
const assert = require('node:assert/strict');
const { historical, experiment, cases, hash } = require('./derivation.cjs');
async function prove() {
    const [seed] = cases.original;
    const controller = new AbortController();
    const snapshot = await experiment.worldgenFoundation.selectWorld(seed, { generationVersion: 'worldgen-v1-c3',
        signal: controller.signal,
        onAttempt(row, cursor) {
            controller.abort();
            assert.equal(cursor, 1);
            assert.equal(row.seed, seed);
            assert.equal(row.status, 'retryable_gameplay');
            assert.equal(row.phase, 'phase1');
            assert.equal(row.decision.macroSeed, 1934650470);
        }
    });
    const resume = JSON.parse(JSON.stringify(snapshot));
    assert.equal(resume.cursor, 1);
    assert.equal(resume.status, 'cancelled');
    const attempt = resume.history[0][0];
    assert.equal(attempt.admission.version, 'geography-admission-v2');
    assert.equal(attempt.decision.predicates[0].id, 'chokeValue');
    assert.equal(attempt.decision.predicates[0].minimum, .30);
    assert.equal(historical.worldgenPhase0.createPhase0World(seed).worldSubSeedMap.macroGeographySeed, 4087583415);
    for (const sys of [experiment, historical]) {
        const again = await sys.worldgenFoundation.selectWorld(seed, { generationVersion: 'worldgen-v1-c3',
            signal: AbortSignal.abort(), resume, onAttempt: () => assert.fail('Unexpected next seed')
        });
        assert.deepEqual(again, resume);
    }
    const incompatible = structuredClone(resume);
    incompatible.history[0][0].generationVersion = 'worldgen-v1-legacy';
    await assert.rejects(historical.worldgenFoundation.selectWorld(seed, { generationVersion: 'worldgen-v1-c3',
        signal: AbortSignal.abort(), resume: incompatible
    }), /incompatible/);
    console.log(JSON.stringify({ seed, cursor: resume.cursor, checkpoint: hash(resume),
        generationVersion: resume.generationVersion, admissionVersion: resume.admissionVersion,
        retryPolicy: resume.retryPolicy, algorithm: resume.algorithm,
        predicate: attempt.decision.predicates[0] }, null, 2));
}
prove().catch(error => { console.error(error); process.exitCode = 1; });
