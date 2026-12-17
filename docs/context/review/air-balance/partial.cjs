'use strict';
// Reuse D's isolated binding with a separate version, receipt and treatment mask.
// This module is an entry point for one process only.
const Module=require('node:module');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const file=require.resolve('../water-cycle/integrate.cjs');
const job=new Module(file,module);
job.filename=file;
job.paths=Module._nodeModulePaths(require('node:path').dirname(file));
let code=fs.readFileSync(file,'utf8');
function replace(needle,value,n=1){
    assert.equal(code.split(needle).length,n+1);
    code=code.replaceAll(needle,()=>value);
}
replace('06a2l-water-d-','06a2l-air-wall-partial-',2);
replace("require('./evidence/'","require('../air-balance/evidence/wall/'");
replace('payload.signature,log.fields','payload.signature,log.signature');
replace('closed-water-v1','carrier-wall-partial-v1');
replace('annual column saturation','annual column saturation where demand exists, otherwise L');
replace('P/(P+potential exchange)','P/(P+potential exchange) where demand exists, otherwise L');
replace("assert.deepEqual(pin.axes,w.axes);",`
assert.deepEqual(pin.axes,w.axes);
assert.equal(payload.valid.length,32768);
assert(payload.valid.every(x=>typeof x==='boolean'));
assert.equal(hash(Buffer.from(payload.valid)),require('../air-balance/evidence/masks.json')[seed]);
assert.equal(payload.valid.filter(x=>!x).length,log.undefined);
for(let j=0;j<32768;++j) if(!payload.valid[j]){
    assert.equal(payload.wet[j],pin.fields.wetnessField.values[j]);
    assert.equal(payload.rh[j],pin.fields.humidityTransportField.values[j]);
}
`);
if(process.argv[6]==='verify'){
    const marker="for(const sub of ['i','j'])";
    assert.equal(code.split(marker).length,2);
    code=code.slice(0,code.indexOf(marker));
}
job._compile(code,file);
