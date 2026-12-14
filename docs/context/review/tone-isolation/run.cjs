'use strict';
// Run sequentially. The observers are local to the two systems from derivation.cjs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { historical, experiment, check, cases } = require('./derivation.cjs');
const { measure } = require('./measure.cjs');
const author = require('../author/sources.json');
const archived = require('../inheritance/historical.json').find(r => r.seed === cases.control[0]);
const physical = ['centres','plates','fracture','water','signed','regional','package','handoff'];
function same(a, b) {
    for (const k of [...physical,'macroSeed','constraints','report']) assert.deepEqual(a[k], b[k], k);
}
function changed(a, b) {
    assert.equal(a.constraints, b.constraints);
    for (const k of ['macroSeed','centres','plates','fracture','signed','package']) assert.notDeepEqual(a[k], b[k], k);
    assert.notEqual(a.water.draw, b.water.draw);
    assert.notEqual(a.water.equivalentDepth, b.water.equivalentDepth);
}

// Never advance the uint32 iterator. Test only the serialized boundary.
async function checkpoint() {
    const stop = AbortSignal.abort();
    const [seed] = cases.original;
    const run = (sys, resume) => sys.worldgenFoundation.selectWorld(seed, { generationVersion: 'worldgen-v1-c3', signal: stop, resume });
    const serialized = JSON.parse(JSON.stringify(await run(historical)));
    assert.equal(serialized.status, 'cancelled');
    assert.equal(serialized.cursor, 0);
    assert.deepEqual(await run(historical, serialized), serialized);
    assert.deepEqual(await run(experiment, serialized), serialized); // Existing header cannot tell these apart.
    await assert.rejects(run(historical, { ...serialized, generationVersion: 'unregistered-lab' }), /incompatible/);
    const tagged = { ...serialized, derivationVersion: 'unregistered-lab' };
    assert.deepEqual(await run(historical, tagged), serialized); // Unknown extra keys are ignored.
    return serialized;
}

async function run() {
    const derivation = check();
    const results = { base: 'f5cfa3a7c152fa1ed2b7c3f083da0f3c0c5175b3', node: process.version,
        derivation, emptyCheckpoint: await checkpoint(), historical: {}, lab: {} };
    for (const [label, sys] of [['historical',historical], ['lab',experiment]]) {
        const rows = results[label];
        const take = (key,id,edit,replay=false) => {
            const row = measure(sys,id,edit,replay);
            assert.equal(row.macroSeed, derivation.results[id][label].map.macroGeographySeed);
            rows[key] = row;
            console.error(label,key,row.macroSeed,row.package.slice(0,12),row.report.valid,row.strict?.exported ?? 'Phase 1 only');
            return row;
        };
        for (const id of ['original','control']) {
            const r = take(id,id,null,true);
            if (sys === historical) {
                assert.equal(r.strict.exported,true);
                assert.deepEqual([r.signed,r.regional], author[cases[id][0]].hashes);
            } else changed(results.historical[id],r);
        }
        const original = rows.original;
        const rename = take('fixedAlias','original',x => { x.worldSeedProfile.worldTone += '_alias'; });
        assert.notEqual(rename.input,original.input);
        same(original,rename);
        const a = take('A','A'), b = take('B','B'), c = take('C','C');
        for (const r of [a,b,c]) assert.equal(r.constraints,original.constraints);
        assert.notEqual(a.phase0,b.phase0);
        assert.notEqual(a.input,b.input);
        assert.notEqual(b.input,c.input);
        same(b,c);
        if (sys === historical) changed(a,b);
        else same(a,b);
        const n = take('numeric','numeric');
        changed(b,n);
        // Keep the entire stream and all other properties of B, move only the numeric axis.
        const pinned = take('fixedNumeric','B',x => { x.worldSeedProfile.dynastyPressure = cases.numeric[1].hardConstraintsProfile.dynastyPressure; });
        assert.notEqual(pinned.input,b.input);
        same(b,pinned);
        const back = measure(sys,'B');
        assert.deepEqual(back,b);
        if (sys === experiment) {
            for (const id of ['A','B','C','numeric']) changed(results.historical[id],rows[id]);
        }
    }
    const { original,control,A,B } = results.historical;
    assert.equal(original.package,'4cc3f3fac400e0211939f02de2470d02c6179e6864f09fa2fbd4e560de46a6b4');
    assert.equal(control.strict.world,archived.strict);
    assert.equal(control.strict.historicalAdmission,archived.original);
    for (const [r,p,f,w] of [[A,'c550d35d','8a2917bd',3196723991],[B,'32d486d2','9025759d',690918967]]) {
        assert.equal(r.plates.slice(0,8),p);
        assert.equal(r.fracture.slice(0,8),f);
        assert.equal(r.water.draw,w);
    }
    // Return to the ordinary instance after all laboratory calls.
    assert.deepEqual(measure(historical,'original',null,true), original);
    assert.deepEqual(check(),derivation);
    return results;
}
run().then(result => {
    const output = JSON.stringify(result,null,1) + '\n';
    if (process.argv[2] === '--check') {
        const expected = JSON.parse(fs.readFileSync(__dirname + '/results.json','utf8'));
        assert.equal(result.node, expected.node, 'Use the Node version pinned in results.json');
        assert.deepEqual(result, expected);
        console.log('Phase 0 isolation replay matched.');
    } else process.stdout.write(output);
}).catch(error => { console.error(error); process.exitCode = 1; });
