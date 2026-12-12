'use strict';
// Assert an actual nonempty 06-A checkpoint cannot change physics or policy.
// Compare its complete resumed history with the uninterrupted CI run.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {worldgenFoundation:f}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const generationVersion=f.generationVersions.mainlandExperiment;
const seed=2669819080;
const json=value=>JSON.parse(JSON.stringify(value));
async function compare() {
    const controller=new AbortController();
    const result=await f.selectWorld(seed,{generationVersion,signal:controller.signal,
        onAttempt:()=>controller.abort()});
    const resume=json(result);
    assert.equal(resume.cursor,1);
    assert.equal(resume.status,'cancelled');
    for (const other of [f.generationVersions.independent,f.generationVersions.legacy]) {
        await assert.rejects(f.selectWorld(seed,{generationVersion:other,resume}),/checkpoint/);
    }
    await assert.rejects(f.selectWorld(seed,{generationVersion,resume:{...resume,retryPolicy:'old'}}),/checkpoint/);
    const dir=join(process.argv[2],'ci');
    const original=fs.readdirSync(dir).filter(name=>name.startsWith('mainland-'))
        .map(name=>JSON.parse(fs.readFileSync(join(dir,name),'utf8').split('\n')[0]))
        .find(row=>row.selection.requestedSeed===seed);
    const {world,history,...selection}=await f.selectWorld(seed,{generationVersion,resume,
        onAttempt:(_,count)=>assert(count<=32)});
    assert(world.admission.eligible);
    assert.deepEqual(json({selection,attempts:history.flat()}),original);
    console.log(JSON.stringify({selection,paused:resume.cursor,historyMatches:true}));
}
compare().catch(error=>{console.error(error);process.exitCode=1;});
