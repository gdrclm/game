'use strict';
const fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict');
const {hash,validate,inputs,aggregate,channels}=require('./interface.cjs');
const pairs=require('../procedural/results.json').pairs;
for(const i of process.argv.slice(3).map(Number)){
    const w=pairs[i].integrated;
    const prefix=path.join(process.argv[2],'published',String(w.seed));
    const bytes=fs.readFileSync(prefix+'.json');
    const pin=JSON.parse(fs.readFileSync(prefix+'-pin.json'));
    assert.deepEqual(pin,require('./evidence/pins.json')[w.seed]);
    const p=validate(bytes,pin);
    assert.equal(p.identity.streams,hash(JSON.stringify(w.streams)));
    assert.equal(p.identity.terrain,w.final.signed);
    const cell=aggregate(p,[0]);
    const d=Object.keys(channels).map(k=>inputs(cell,k));
    assert(d.every(x=>x.score===null));
    const frozen=p.seasons[0].data.demand.findIndex((x,j)=>p.seasons.every(s=>s.data.demand[j]===0));
    assert(frozen>=0);
    for(const s of p.seasons){
        assert.equal(s.data.film[frozen]+s.data.open[frozen],0);
        assert.equal(s.data.melt[frozen],0);
    }
    assert.throws(()=>validate(bytes,{...pin,identity:{...pin.identity,boundary:'seam'}}));
    console.log(w.seed,pin.sha256);
}
