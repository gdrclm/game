'use strict';
const assert = require('node:assert/strict');
const {worldgenFoundation:f} = require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const versions = Object.values(f.generationVersions);
const seed = 2027808484, signal = AbortSignal.abort();
(async()=>{
    const report = [];
    assert.equal(f.defaultGenerationVersion,'worldgen-v1-causal-streams');
    assert.equal((await f.selectWorld(seed,{signal})).generationVersion,f.defaultGenerationVersion);
    for(const generationVersion of versions) {
        const resume = JSON.parse(JSON.stringify(await f.selectWorld(seed,{generationVersion,signal})));
        assert.equal(resume.cursor,0);
        const rejected = [];
        for(const target of versions) {
            const task = f.selectWorld(seed,{generationVersion:target,resume,signal});
            if (target===generationVersion) assert.deepEqual(await task,resume);
            else {
                await assert.rejects(task,/checkpoint/);
                rejected.push(target);
            }
        }
        report.push({resume,rejected});
    }
    console.log(JSON.stringify(report,null,2));
})().catch(e=>{console.error(e);process.exitCode=1;});
