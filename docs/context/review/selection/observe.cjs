'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const { join } = require('node:path');
const { createHash } = require('node:crypto');
const { worldgenFoundation: f } = require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const pin = require('../f8t/closure/independent-datum/c3-adoption-verification.json');
const dir = process.argv[2];
const clone = value => JSON.parse(JSON.stringify(value));
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');

async function observe(seed, expectedCount, pauseAt, expectedSeed) {
    const boundary = (_, count) => assert(count <= expectedCount);
    const { world, history, ...selection } = await f.selectWorld(seed, { generationVersion: 'worldgen-v1-c3', onAttempt: boundary });
    assert.equal(selection.cursor, expectedCount);
    assert.equal(selection.effectiveSeed, expectedSeed);
    assert.equal(selection.status, expectedSeed === null ? 'stopped' : 'accepted');
    if (pauseAt) {
        const control = new AbortController();
        const checkpoint = await f.selectWorld(seed, { generationVersion: 'worldgen-v1-c3', signal: control.signal,
            onAttempt: (_, count) => { if (count === pauseAt) control.abort(); } });
        assert.equal(checkpoint.status, 'cancelled');
        assert.equal(checkpoint.cursor, pauseAt);
        const resumed = await f.selectWorld(seed, { generationVersion: 'worldgen-v1-c3', resume: clone(checkpoint), onAttempt: boundary });
        assert.equal(resumed.effectiveSeed, selection.effectiveSeed);
        assert.deepEqual(clone(resumed.history), clone(history));
        assert.deepEqual(resumed.world.phase2, world.phase2);
    }
    fs.writeFileSync(join(dir, 'real-' + seed + '.json'), JSON.stringify({ selection, attempts: history.flat() }));
    console.log(seed, selection.status, expectedCount, pauseAt);
}

async function legacy() {
    const logs = [];
    const generationVersion = f.generationVersions.legacy;
    for (const seed of [3224355349, 42, 16908799]) {
        const world = f.runWorldGenFoundation(seed, { generationVersion, includeAdmission: true });
        const keys = ['phase0', 'phase1', 'phase2'];
        const reference = seed === 3224355349 ? [
            '7e11f6c5d0e4fe525eb462dfb7ff314af2705740aaa11116cc33104e56fee55b',
            'e2bcad15cb8c0e5903a16239a652b135cb3d6deadd99f4b239bbc915c10e0df6',
            'fd1d11f9c1e99b6995ab089ab5cf18b893326a99db160f099e6376e79a55abd3'
        ] : keys.map(key => pin.legacyMandatoryPackageHashes[seed][key]);
        assert.deepEqual(keys.map(key => hash(world[key])), reference);
        const control = new AbortController();
        const { world: result, history, ...selection } = await f.selectWorld(seed, {
            generationVersion, signal: control.signal, onAttempt: () => control.abort()
        });
        assert.equal(selection.cursor, 1);
        assert.equal(Boolean(result), world.admission.eligible);
        assert.deepEqual(history[0][0].admission, world.admission);
        logs.push(JSON.stringify({ selection, attempts: history.flat() }));
    }
    fs.writeFileSync(join(dir, 'legacy.jsonl'), logs.join('\n') + '\n');
}

(async () => {
    await observe(424999842, 9, 5, 185649514);
    if (!process.argv.includes('--long-only')) {
        await observe(0, 5, 3, 2027808484);
        await observe(42, 3, null, null);
        await legacy();
    }
})();
