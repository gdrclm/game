'use strict';
// Run with Node 22 and a writable evidence directory as the first argument.
const assert = require('node:assert/strict');
const { writeFileSync } = require('node:fs');
const { join } = require('node:path');
const { worldgenFoundation: foundation } =
    require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();

const roundTrip = data => JSON.parse(JSON.stringify(data));
const observer = (_, count) => assert(count <= 64, 'Test observation budget exceeded');

async function observe(seed, after) {
    const controller = new AbortController();
    const paused = await foundation.selectWorld(seed, { generationVersion: 'worldgen-v1-c3',
        signal: controller.signal,
        onAttempt: (_, count) => { if (count === after) controller.abort(); }
    });
    assert.equal(paused.status, 'cancelled');
    assert.equal(paused.cursor, after);
    assert.equal(paused.history.flat().at(-1).status, 'retryable_gameplay');
    const { world, history, ...selection } = await foundation.selectWorld(seed, { generationVersion: 'worldgen-v1-c3',
        resume: roundTrip(paused), onAttempt: observer
    });
    assert.equal(selection.status, 'accepted');
    const log = { selection, attempts: history.flat() };
    writeFileSync(join(process.argv[2], 'resume-' + seed + '.json'), JSON.stringify(log));
    // The full 3224355349 journal is independently compared with CI by ledger.py.
    if (seed === 42) {
        const continuous = await foundation.selectWorld(seed, { generationVersion: 'worldgen-v1-c3', onAttempt: observer });
        assert.equal(continuous.effectiveSeed, selection.effectiveSeed);
        assert.deepEqual(roundTrip(continuous.history), roundTrip(history));
        assert.deepEqual(continuous.world.phase2, world.phase2);
    }
    console.log(selection);
}

(async () => {
    await observe(3224355349, 1);
    await observe(42, 3);
})();
