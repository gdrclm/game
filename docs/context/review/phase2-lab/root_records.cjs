'use strict';
// Accept only live material and atmospheric receipts for the same seed.
// No ordinal, eligibility or pre-recorded answer is an input.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const A=require('./weather_records.cjs');
const W=require('./weather_read.cjs');
function records(out,rock,air){
    const {atmosphere:frame,environment:chain,weather:q}=air;
    const s=rock.seed;
    assert(Number.isInteger(s)&&s>=0&&s<=0xffffffff&&q.i===s);
    assert([frame,chain,q].every(x=>x.seed===s&&x.mode==='coupled-2-16-1-ticks'&&x.origin===frame.origin));
    assert.equal(frame.surface,rock.origin);
    assert.equal(frame.clock,q.clock);
    assert.equal(frame.weather.load,q.wind);
    assert.equal(frame.weather.signature,q.context);
    assert.equal(frame.weather.formula,q.law);
    assert.equal(frame.weather.mechanical,q.statistics);
    const v=A.supply(out,q,chain,rock);
    const data=A.linked(v,A.verify(v),v.t.storm,true);
    assert.deepEqual(C.m.validateMacroRecordCollections(data.g),[]);
    return {i:s,proof:A.store(v,data)};
}
function reopen(out,rock,air,check){
    assert.equal(check.i,rock.seed);
    assert.equal(check.i,air.weather.i);
    return W.readSource(out,air.weather,check,air.environment,rock);
}
if(require.main===module){
    const [out]=process.argv.slice(2);
    const rock=JSON.parse(fs.readFileSync(join(out,'solid.json')));
    const air=JSON.parse(fs.readFileSync(join(out,'climate.json')));
    const check=records(out,rock,air);
    reopen(out,rock,air,check);
    console.log(JSON.stringify(check,null,1));
}
module.exports={records,reopen};
