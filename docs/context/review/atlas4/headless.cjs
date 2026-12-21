'use strict';
// A known admissible export can exercise the existing contract. It cannot
// certify a different spherical model. The real importer replays the producer.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join,resolve}=require('node:path');
const core=require('./core.cjs');
const files=require('./modules.json');
const root=resolve(__dirname,'../../../..');
const {loadWorldGen,foundationBrowserScripts}=require(join(root,'js/worldgen/foundation/node.cjs'));
const fromBrowser=[...fs.readFileSync(join(root,'index.html'),'utf8').matchAll(/<script\b[^>]*\bsrc=["']([^"']+)["']/g)]
    .map(v=>v[1]).filter(v=>/^js\/worldgen\/(phase0|macro)\//.test(v));
assert.deepEqual(files,[...fromBrowser,...foundationBrowserScripts].map(v=>v.slice('js/worldgen/'.length)));
assert.equal(typeof globalThis.document,'undefined');
assert.equal(typeof globalThis.window,'undefined');
const detached=core.load();
const stock=loadWorldGen();
const f=detached.worldgenFoundation;
assert.equal(f.defaultGenerationVersion,'worldgen-v1-causal-streams');
assert.equal(f.retryPolicy,'measured-suitability-v1');
const out=process.argv[2];
fs.mkdirSync(out,{recursive:true});
const save=(name,data)=>fs.writeFileSync(join(out,name),JSON.stringify(data,null,1)+'\n');
function control(seed,version,key) {
    const generationVersion=f.generationVersions[version];
    const start=performance.now();
    const settings={generationVersion,includeAdmission:true};
    let world;
    try {
        world=f.runWorldGenFoundation(seed,settings);
    } catch (error) {
        if(error.name!=='FoundationGenerationError'||!error.evidence?.decision)throw error;
        const row={seed,generationVersion,exported:false,phase:error.phase,kind:error.kind,
            decision:error.evidence.decision,reason:error.message};
        assert.throws(()=>stock.worldgenFoundation.runWorldGenFoundation(seed,settings),alt=>{
            assert.equal(alt.phase,row.phase);
            assert.equal(alt.kind,row.kind);
            assert.equal(alt.message,error.message);
            assert.deepEqual(alt.evidence.decision,row.decision);
            return true;
        });
        save(key+'.json',row);
        return row;
    }
    const seconds=(performance.now()-start)/1000;
    const wire=JSON.stringify(world);
    const replay=stock.worldgenFoundation.importWorldGenFoundation(wire,{generationVersion});
    assert.equal(JSON.stringify(replay)===wire,true,'headless export differs from independent loader replay');
    assert.throws(()=>f.importWorldGenFoundation(wire,{generationVersion:core.version}),RangeError);
    const phase0=world.phase0.outputs.phase0Bundle;
    if(version==='causal'){
        assert.equal(phase0.streamVersion,'phase0-streams-v1');
        assert.deepEqual(core.input(detached,seed).streams,phase0.worldSubSeedMap);
    }
    assert.equal(phase0.worldSeedProfile.worldSeed,seed);
    assert.equal(world.phase1.macroGeographyPackage.validationReport.isValid,true);
    assert.equal(world.phase2.validationReport.finalStatus,'pass');
    const macro=world.phase1.macroGeographyPackage;
    assert.equal(detached.worldgenMacro.validateMacroGeographyPackage(macro,{requireSemanticCompleteness:true}).isValid,true);
    detached.worldgenMacro.assertFoundationRecordReferences(macro);
    const engine=detached.worldgenPhase2.createPhase2Engine();
    const {pressureSeed,rhythmSeed}=phase0.worldSubSeedMap;
    const input={...world.phase1,pressureSeed,rhythmSeed};
    assert.equal(core.hash(engine.run(input).output.exportResult.bundle),core.hash(world.phase2));
    const broken=structuredClone(macro);
    broken.climateBands[0].primaryReliefRegionId='unresolved';
    broken.climateBands[0].reliefRegionIds=['unresolved'];
    assert.throws(()=>detached.worldgenMacro.assertFoundationRecordReferences(broken));
    assert.throws(()=>engine.run({...input,macroGeographyPackage:{...macro,climateBands:[]}}));
    if(seed===2027808484&&version==='causal'){
        const tampered=JSON.parse(wire);
        tampered.phase2.pressureFieldPackage.version='foreign';
        assert.throws(()=>f.importWorldGenFoundation(JSON.stringify(tampered),{generationVersion}),/strict replay/);
    }
    const row={seed,generationVersion,exported:true,admissionVersion:world.admission.version,
        admitted:world.admission.eligible,streamHash:core.hash(phase0.worldSubSeedMap),
        phases:[world.phase0,world.phase1,world.phase2].map(core.hash),
        hash:core.hash(world),bytes:Buffer.byteLength(wire),imported:true,phase2Replay:true,
        wrongVersionRejected:true,brokenLinkRejected:true,emptyClimateRejected:true,
        collections:Object.fromEntries(Object.entries(macro).filter(([,v])=>Array.isArray(v)).map(([k,v])=>[k,v.length])),
        passages:world.admission.measuredMaritimeChokepointIds?.length};
    save(key+'.json',row);
    fs.writeFileSync(join(out,key+'.wire'),wire);
    console.error(seed,version,seconds.toFixed(2),process.resourceUsage().maxRSS);
    return row;
}
const fixtures=[...[2027808484,1168653571,1541067307,2027109451].map(s=>[s,'causal']),
                [3224355349,'legacy'],[3224355349,'independent']];
const rows=fixtures.map(([s,v])=>control(s,v,v+'-'+s));
assert(rows[0].exported && rows[4].exported && !rows[5].exported && rows[5].phase==='phase1');
assert.equal(typeof globalThis.window,'undefined');
save('runtime.json',{canonical:f.defaultGenerationVersion,loadersEqual:true,modules:files.length,
    moduleSources:core.hash(files.map(v=>fs.readFileSync(join(root,'js/worldgen',v),'utf8'))),
    policy:f.retryPolicy,fixtures:rows});
