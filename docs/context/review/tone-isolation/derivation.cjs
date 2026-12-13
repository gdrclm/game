'use strict';
// The change is confined to a private second loader instance. Never register a runtime version.
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { compileFunction } = require('node:vm');
const { loadWorldGen } = require('../../../../js/worldgen/foundation/node.cjs');
const source = readFileSync(require.resolve('../../../../js/worldgen/phase0/subseed-deriver.js'), 'utf8');
const digest = value => createHash('sha256').update(value).digest('hex');
const hash = value => digest(JSON.stringify(value));
const owner = digest(source);
assert.equal(owner, 'fa161bb8ef31f4e315d25e2c05db1a815cda244e3fd363eba2d4af1bfb53519d');
const line = '            `worldTone:${resolvedProfile.worldTone}`,\n';
assert.equal(source.split(line).length, 2);
const historical = loadWorldGen();
const experiment = loadWorldGen();
const p = experiment.worldgenPhase0;
// Compile only the original deriver with one line removed. Suppress duplicate registry writes.
const local = { ...p, registerModule: undefined };
compileFunction(source.replace(line, ''), ['window'])({ Game: { systems: { worldgenPhase0: local } } });
p.deriveWorldSubSeedMap = local.deriveWorldSubSeedMap;
p.deriveCollisionSafeNamespaceSeed = local.deriveCollisionSafeNamespaceSeed;
const registry = historical.worldgenPhase0.getPhaseSubSeedNamespaceRegistry();
assert.deepEqual(local.getPhaseSubSeedNamespaceRegistry(), registry);
assert.equal(new Set(registry.map(x => x.namespaceId)).size, 14);
assert.equal(new Set(registry.map(x => x.contractKey)).size, 14);
assert.equal(registry.length, 14);
const keys = registry.map(x => x.contractKey);
const delta = (a, b) => keys.filter(k => a[k] !== b[k]).length;
const axes = historical.worldgenPhase0.getWorldSeedProfileAxisFieldIds();
assert.equal(axes.length, 13);
const numeric = profile => axes.map(k => k + ':' + profile[k].toFixed(6)).join('|');

// Independent byte-level expectation for these valid, normalized profiles (ASCII only).
function expected(profile, entry, withTone, index) {
    const parts = ['root:' + profile.worldSeed, 'worldSeed:' + profile.worldSeed];
    if (withTone) parts.push('worldTone:' + profile.worldTone);
    parts.push(numeric(profile), 'namespace:' + entry.namespaceId, 'contractKey:' + entry.contractKey);
    if (index) parts.push('collisionIndex:' + index);
    let value = 2166136261n;
    for (const byte of Buffer.from(parts.join('|'))) value = ((value ^ BigInt(byte)) * 16777619n) & 0xffffffffn;
    return Number(value);
}

function inspect(sys, profile) {
    const api = sys.worldgenPhase0;
    const seed = profile.worldSeed;
    const map = api.deriveWorldSubSeedMap(seed, profile);
    assert.deepEqual(Object.keys(map), keys);
    assert.equal(new Set(Object.values(map)).size, 14);
    assert(Object.isFrozen(map));
    const first = {}, second = {};
    for (const entry of registry) {
        const k = entry.contractKey;
        const want = index => expected(profile, entry, sys === historical, index);
        const reserve = new Set();
        const choose = () => api.deriveCollisionSafeNamespaceSeed(seed, profile, entry, reserve);
        assert.equal(choose(), want(0));
        assert.equal(map[k], want(0)); // No natural collision for this input.
        reserve.add(map[k]);
        first[k] = choose();
        assert.equal(first[k], want(1));
        reserve.add(first[k]);
        second[k] = choose();
        assert.equal(second[k], want(2));
        for (let i = 2; i <= registry.length; i++) reserve.add(want(i));
        assert.throws(choose, /Unable to derive a distinct downstream seed/);
    }
    for (const row of [first, second]) assert.equal(new Set(Object.values(row)).size, 14);
    return { map, first, second };
}

function get(sys, seed, options) {
    const api = sys.worldgenPhase0;
    const frozen = api.createPhase0OrchestrationAdapter().run(seed, options);
    const b = frozen.outputs.phase0Bundle;
    assert(Object.isFrozen(b) && Object.isFrozen(b.worldSeedProfile));
    assert.equal(api.validatePhase0Export(b).isValid, true);
    assert.equal(b.worldSeedProfile.worldSeed, seed);
    return frozen;
}

const seed = 2027808484, control = 1168653571;
const base = get(historical, seed).outputs.phase0Bundle.worldSeedProfile;
const options = dynastyPressure => ({ hardConstraintsProfile: {
    ...Object.fromEntries(axes.map(k => [k, base[k]])), dynastyPressure
} });
const cases = {
    original: [seed], A: [seed, options(.32173427)], B: [seed, options(.32173428)],
    C: [seed, options(.32173429)], numeric: [seed, options(.32173528)], control: [control]
};
function rejection(api, bundle, warning) {
    const report = api.validatePhase0Export(bundle);
    assert.equal(report.isValid, false);
    assert(report.warnings.includes(warning));
}
const mismatch = 'Sub-seeds differ from canonical namespace derivation.';
const wrongTone = 'World tone differs from canonical synthesis.';
function check() {
    const results = {};
    for (const [name, args] of Object.entries(cases)) {
        const [old, lab] = [historical, experiment].map(sys => get(sys, ...args).outputs.phase0Bundle);
        const profile = old.worldSeedProfile;
        assert.deepEqual(profile, lab.worldSeedProfile);
        if (args[1]) {
            for (const axis of axes) assert.equal(profile[axis], args[1].hardConstraintsProfile[axis]);
        }
        // Serialized exports must still validate under their own derivation.
        for (const [sys, bundle] of [[historical,old],[experiment,lab]]) {
            const api = sys.worldgenPhase0;
            const decoded = JSON.parse(JSON.stringify(bundle));
            assert.equal(api.validatePhase0Export(decoded).isValid, true);
            decoded.worldSubSeedMap.pressureSeed ^= 1;
            decoded.worldSubSeedMap.pressureSeed >>>= 0;
            rejection(api, decoded, mismatch);
        }
        assert.deepEqual(old.derivedWorldTendencies, lab.derivedWorldTendencies);
        rejection(p, old, mismatch);
        rejection(historical.worldgenPhase0, lab, mismatch);
        const row = results[name] = { seed: args[0], dynastyPressure: profile.dynastyPressure,
            tone: profile.worldTone, numericSignature: digest(numeric(profile)) };
        for (const [label, sys, bundle] of [['historical', historical, old], ['lab', experiment, lab]]) {
            const r = row[label] = inspect(sys, profile);
            assert.deepEqual(r.map, bundle.worldSubSeedMap);
            // The second input stays unmodified, even in the rename test.
            if (name === 'control') continue;
            const alias = { ...profile, worldTone: profile.worldTone + '_alias' };
            const probe = inspect(sys, alias);
            if (name === 'original') {
                assert.equal(probe.map.macroGeographySeed, sys === historical ? 471694636 : 1934650470);
            }
            for (const key of ['map','first','second'])
                assert.equal(delta(r[key], probe[key]), sys === experiment ? 0 : 14);
            rejection(sys.worldgenPhase0, { ...bundle, worldSeedProfile: alias, worldSubSeedMap: probe.map }, wrongTone);
            assert.deepEqual(inspect(sys, profile), r);
        }
        assert.equal(delta(row.historical.map, row.lab.map), 14);
    }
    const { A, B, C, original, numeric: changed, control: untouched } = results;
    assert.equal(original.historical.map.macroGeographySeed, 4087583415);
    assert.equal(untouched.historical.map.macroGeographySeed, 1202866059);
    assert.deepEqual([A, B, C].map(r => r.historical.map.macroGeographySeed), [3461332962,3515140338,3515140338]);
    assert.deepEqual([A.tone,B.tone,C.tone], ['ritual_basin_civilization','continental_iron_order','continental_iron_order']);
    assert.equal(A.numericSignature, B.numericSignature);
    assert.equal(B.numericSignature, C.numericSignature);
    assert.equal(changed.tone, B.tone);
    assert.notEqual(changed.numericSignature, B.numericSignature);
    assert.deepEqual(B.historical, C.historical);
    assert.deepEqual(A.lab, B.lab);
    assert.deepEqual(B.lab, C.lab);
    for (const k of ['map','first','second']) {
        assert.equal(delta(A.historical[k], B.historical[k]), 14);
        for (const label of ['historical','lab']) assert.equal(delta(B[label][k], changed[label][k]), 14);
    }
    // Same exact numbers, swap the descriptive token inside the deriver only.
    for (const [label, sys] of [['historical',historical],['lab',experiment]]) {
        const b = get(sys, ...cases.B).outputs.phase0Bundle.worldSeedProfile;
        assert.deepEqual(inspect(sys, { ...b, worldTone: A.tone }), A[label]);
        for (const id of ['B','numeric','B']) {
            const v = get(sys, ...cases[id]).outputs.phase0Bundle.worldSeedProfile;
            assert.deepEqual(inspect(sys, v), results[id][label]);
        }
    }
    return { owner, registry, results };
}
if (require.main === module) console.log(JSON.stringify(check(), null, 2));
module.exports = { historical, experiment, hash, check, get, cases };
