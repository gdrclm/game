'use strict';
const assert = require('node:assert/strict');
const { historical, hash, cases } = require('../tone-isolation/derivation.cjs');
const {worldgenFoundation:f,worldgenPhase0:p,worldgenPhase2:t,worldgenSelection:s,worldgenMacro:m}=historical;
const versions=f.generationVersions, generationVersion=versions.causal;
const streamVersion=p.causalStreams.version;
const clone=x=>JSON.parse(JSON.stringify(x));
const seed=2027808484;
const report={generationVersion,streamVersion};
assert.equal(versions.independent,'worldgen-v1-c3');
assert.equal(generationVersion,'worldgen-v1-causal-streams');
assert.throws(()=>p.createPhase0World(seed,{},'unknown'),RangeError);
assert.throws(()=>f.runWorldGenFoundation(seed,{generationVersion:'unknown'}),RangeError);

function phase0(){
    const rng=p.createPhase0Rng;
    let draws=[];
    p.createPhase0Rng=(k,o)=>{
        const r=rng(k,o);
        return {...r,nextFloat(){
            const n=r.nextFloat();
            draws.push([o.scopeId,r.getDrawCount(),n]);
            return n;
        }};
    };
    const saved=[];
    for(const args of Object.values(cases)){
        const old=p.createPhase0World(...args);
        draws=[];
        const b=p.createPhase0World(args[0],args[1],streamVersion);
        const snap=JSON.parse(p.serializePhase0JsonSnapshot(b));
        assert.equal(snap.streamVersion,streamVersion);
        assert.deepEqual(snap.bundle,b);
        assert.deepEqual(p.validatePhase0Export(snap.bundle,streamVersion),b.validationReport);
        assert.deepEqual(p.validatePhase0Export(clone(old)),old.validationReport);
        assert.deepEqual(old.worldSeedProfile,b.worldSeedProfile);
        assert.deepEqual(old.derivedWorldTendencies,b.derivedWorldTendencies);
        assert.throws(()=>p.validatePhase0Export(b),/version/);
        assert.throws(()=>p.validatePhase0Export(old,streamVersion),/version/);
        assert.throws(()=>p.validatePhase0Export({...b,streamVersion:'unknown'},streamVersion));
        assert.equal(p.validatePhase0Export({...old,worldSubSeedMap:b.worldSubSeedMap}).isValid,false);
        for(const corrupt of [
            x=>x.worldSubSeedMap=old.worldSubSeedMap,
            x=>x.worldSubSeedMap.pressureSeed=(x.worldSubSeedMap.pressureSeed^1)>>>0,
            x=>x.worldSeedProfile.worldTone+='_alias'
        ]){
            const copy=clone(b);
            corrupt(copy);
            assert.equal(p.validatePhase0Export(copy,streamVersion).isValid,false);
        }
        assert.deepEqual(p.deriveStreamsForProfile({...b.worldSeedProfile,worldTone:'alias'},streamVersion),b.worldSubSeedMap);
        for(const axis of p.getWorldSeedProfileAxisFieldIds()){
            const v=b.worldSeedProfile[axis];
            const trial=p.createPhase0World(args[0],{hardConstraintsProfile:{...args[1]?.hardConstraintsProfile,
                [axis]:v+(v>.9?-.1:.1)}},streamVersion);
            assert.deepEqual(trial.worldSubSeedMap,b.worldSubSeedMap);
        }
        saved.push([args[0],hash(draws),draws.length]);
    }
    p.createPhase0Rng=rng;
    assert.equal(new Set(saved.filter(([k])=>k===seed).map(x=>x[1])).size,1);
    assert(saved.every(x=>x[2]>0));
    report.profileDraws=saved;
}

function downstream(world){
    const map=world.phase0.outputs.phase0Bundle.worldSubSeedMap;
    const input={...world.phase1,pressureSeed:map.pressureSeed,rhythmSeed:map.rhythmSeed};
    const log={};
    for (const key of ['pressureSeed','rhythmSeed']){
        const changed={...input,[key]:(input[key]^1)>>>0};
        const out=t.createPhase2Engine().run(changed).output;
        assert(out.exportResult.exported);
        log[key]={original:input[key],changed:changed[key],phase2:hash(out.exportResult.bundle)};
    }
    report.phase2Probe={original:hash(world.phase2),...log};
}

async function check(){
    phase0();
    const opts={generationVersion};
    const abort=AbortSignal.abort();
    const a=await f.selectWorld(seed,{...opts, signal:abort});
    assert.equal(a.cursor,0);
    await assert.rejects(f.selectWorld(seed,{resume:a,signal:abort}),/checkpoint/);
    const accepted=await f.selectWorld(seed,{...opts,resume:clone(a)});
    assert.equal(accepted.status,'accepted');
    assert.equal(accepted.effectiveSeed,seed);
    const world=accepted.world;
    const {admission,...strict}=world;
    assert.equal(admission.version,'geography-admission-v2');
    assert.equal(hash(strict),require('node:fs').readFileSync(__dirname+'/interventions.jsonl','utf8')
        .split('\n').map(l=>l&&JSON.parse(l))[0].strict);
    downstream(world);
    const json=JSON.stringify(world);
    assert.equal(hash(f.importWorldGenFoundation(json,opts)),hash(world));
    assert.throws(()=>f.importWorldGenFoundation(json),/incompatible/);
    assert.throws(()=>f.importWorldGenFoundation(JSON.stringify({...world,generationVersion:versions.independent}),{generationVersion:versions.independent}),/incompatible/);
    assert.throws(()=>f.importWorldGenFoundation(JSON.stringify({...world,phase2:{}}),opts),/strict replay/);
    report.accepted={hash:hash(strict),admission:hash(admission),connected:admission.connected,history:hash(accepted.history)};
    const control=new AbortController();
    const resume=clone(await f.selectWorld(42,{...opts,signal:control.signal,onAttempt:()=>control.abort()}));
    assert.equal(resume.cursor,1);
    assert.equal(resume.status,'cancelled');
    assert.equal(resume.history[0][0].status,'retryable_gameplay');
    assert.equal(resume.history[0][0].streamVersion,streamVersion);
    assert.deepEqual(clone(await f.selectWorld(42,{...opts,resume,signal:abort})),resume);
    for(const change of [
        h=>delete h.streamVersion,h=>h.streamVersion='unknown',h=>h.generationVersion=versions.independent,
        h=>h.history[0][0].generationVersion=versions.legacy,h=>delete h.history[0][0].streamVersion,
        h=>h.history[0][0].admission.macroSeed++,h=>h.history[0][0].decision.verified=false,
        h=>h.history[0][0].seed++,h=>h.retryPolicy='unknown',h=>h.cursor++
    ]){
        const copy=clone(resume);
        change(copy);
        await assert.rejects(f.selectWorld(42,{...opts,resume:copy,signal:abort}),/checkpoint/);
    }
    // Finite harness, real recorded rows. No production search for another seed.
    const finite=s.createSelector(k=>k===42?{attempt:resume.history[0][0]}:{attempt:accepted.history[0][0],world},
        versions,2**32,(_,i)=>[42,seed][i]);
    const full=await finite(42,opts),continued=await finite(42,{...opts,resume});
    assert.equal(continued.effectiveSeed,seed);
    assert.deepEqual(continued.history,full.history);
    report.cancelled={hash:hash(resume),cursor:resume.cursor,history:hash(resume.history),continuedFixture:hash(continued.history),
        retry:resume.retryPolicy,algorithm:resume.algorithm};
    const generate=m.generateMacroGeographyEndToEnd;
    for(const [status,exception] of [['unknown','unclassified'],['execution',new Error('unexpected')]]){
        m.generateMacroGeographyEndToEnd=()=>{throw exception;};
        const stop=await f.selectWorld(seed,opts);
        assert.equal(stop.cursor,1);
        assert.equal(stop.status,'stopped');
        assert.equal(stop.history[0][0].status,status);
    }
    m.generateMacroGeographyEndToEnd=generate;
    for(const generationVersion of [versions.legacy,versions.independent]){
        const original=f.runWorldGenFoundation(seed,{generationVersion});
        assert.equal(hash(f.importWorldGenFoundation(JSON.stringify(original),{generationVersion})),hash(original));
        report[generationVersion]=hash(original);
    }
    console.log(JSON.stringify(report,null,2));
}
check().catch(e=>{console.error(e);process.exitCode=1;});
