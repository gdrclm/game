'use strict';

const assert = require('node:assert/strict');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');
const { worldgenFoundation: f, worldgenMacro: macro, worldgenPhase2: phase2,
    worldgenRetry: policy, worldgenSelection: selection } = loadWorldGen();
const clone = data => JSON.parse(JSON.stringify(data));
const { independent: generationVersion } = f.generationVersions;

async function main() {
    // Capture one actual rejected world, then isolate the decision boundary.
    const generate = macro.generateMacroGeographyEndToEnd;
    let original;
    macro.generateMacroGeographyEndToEnd = input => (original = generate(input));
    const controller = new AbortController();
    const paused = await f.selectWorld(3224355349, { generationVersion, signal: controller.signal, onAttempt: () => controller.abort() });
    const first = paused.history[0][0];
    assert.equal(paused.status, 'cancelled');
    assert.equal(first.status, 'retryable_gameplay');
    assert.equal(first.strictExport, false);
    assert.equal(first.decision.predicates[0].actual, 0.28812853676745054);
    assert.equal(first.decision.predicates[0].minimum, 0.30);
    assert(policy.canRetry(first));
    const negative = async (edit, expected = 'integrity') => {
        macro.generateMacroGeographyEndToEnd = () => {
            const data = structuredClone(original);
            edit(data);
            return data;
        };
        const result = await f.selectWorld(3224355349, { generationVersion, onAttempt: (_, i) => assert.equal(i, 1) });
        assert.equal(result.status, 'stopped');
        assert.equal(result.history[0][0].status, expected);
    };
    await negative(data => { delete data.rejection; });
    await negative(data => { data.macroGeographyPackage.macroRoutes[0].fromRegion = 'unknown-source'; });
    await negative(data => { data.macroGeographyPackage.validationReport.failReasons.push('unclassified'); });
    await negative(data => { data.macroGeographyPackage.validationReport.failReasons[0] = 'different'; });
    await negative(() => { throw new Error('transaction failed'); }, 'execution');
    macro.generateMacroGeographyEndToEnd = generate;
    const checkpoint = clone(paused);
    for (const change of [data => { delete data.retryPolicy; }, data => { data.retryPolicy = 'future'; },
        data => { delete data.history[0][0].decision; }, data => { data.history[0][0].decision.predicates[0].actual = 1; }]) {
        const bad = clone(checkpoint);
        change(bad);
        await assert.rejects(f.selectWorld(first.seed, { generationVersion, resume: bad }), /checkpoint/);
    }
    await assert.rejects(f.selectWorld(first.seed, { retryPolicy: 'unregistered' }), RangeError);
    const simulate = (status, size) => selection.createSelector(seed => {
        if (seed === 3 && status !== 'retryable_gameplay') return { attempt: { ...first, seed, status } };
        return { attempt: { ...first, seed } };
    }, f.generationVersions, size, (seed, i) => (seed + i) % size);
    const select = simulate('retryable_gameplay', 7);
    const run = (seed, opts) => select(seed, { generationVersion, ...opts });
    const exhausted = await run(0);
    assert.equal(exhausted.status, 'exhausted');
    const signal = new AbortController();
    const pause = await run(0, { signal: signal.signal, onAttempt: (_, i) => { if (i === 2) signal.abort(); } });
    assert.deepEqual(clone(await run(0, { resume: clone(pause) })), clone(exhausted));
    for (const status of ['unknown', 'integrity', 'execution', 'gameplay']) {
        const result = await simulate(status, 7)(0, { generationVersion });
        assert.equal(result.cursor, 4);
        assert.equal(result.status, 'stopped');
    }

    const create = phase2.createPhase2Engine;
    let pipeline, source;
    phase2.createPhase2Engine = () => ({ run(input) {
        source = input;
        return (pipeline = create().run(input));
    } });
    const rejected = f.assessWorldSeed(854949540, { generationVersion }).attempt;
    assert(policy.canRetry(rejected));
    assert.equal(rejected.decision.predicates[0].id, 'phase2.design.tension_vs_relief');
    for (const mutate of [
        out => { out.validationReport.causalChecks.checks.at(-1).status = 'fail'; },
        out => { out.validationReport.designChecks.checks.push({ checkId: 'phase2.design.unclassified', status: 'fail' }); },
        out => { delete out.environmentalRhythmPackage.synthesized.recoveryProfile; },
        out => { out.pressureFieldPackage.synthesized.survivabilityPressure.readabilityValue += 0.01; },
        out => { out.rebalancePlan.triggerResponses[0].revalidatedReport.causalChecks.checks.length = 0; },
        out => { out.exportResult.reason = 'unknown'; }
    ]) {
        const changed = structuredClone(pipeline);
        mutate(changed.output);
        assert.equal(policy.classifyPhase2(source, changed).verified, false);
    }
    console.log('Mixed failure, strict negative, causal, policy and resume checks passed.');
}
main().catch(error => { console.error(error); process.exitCode = 1; });
