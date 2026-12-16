'use strict';
// Narrow the historical harness to one input and two versions, including import.
const fs=require('node:fs'),Module=require('node:module');
const assert=require('node:assert/strict');
const filename=require.resolve('../streams-adoption/transition.cjs');
const source=fs.readFileSync(filename,'utf8');
const job=new Module(filename,module);
job.filename=filename;
const stop=source.indexOf('for (const seed of [2027808484');
assert(stop>0);
job._compile(source.slice(0,stop)+`
const pins=fsPins();
function fsPins(){
    return require('node:fs').readFileSync(__dirname+'/transition.jsonl','utf8').trim().split('\\n').map(l=>JSON.parse(l));
}
assert.equal(f.defaultGenerationVersion,v.causal);
for(const version of [v.independent,v.causal]){
    const a=run(2027808484,version);
    assert(a.saved);
    assert.deepEqual(run(2027808484,version,a.saved),a);
    assert.deepEqual(JSON.parse(JSON.stringify(a.trace)),pins.find(x=>x.seed===2027808484&&x.generationVersion===version));
    console.log(JSON.stringify(a.trace));
}
`,filename);
