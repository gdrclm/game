'use strict';
// Counterfactual support only. No spatial labels or fictitious regional records.
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
const {selected}=require('./signals5.cjs');
const data=readFileSync(0);
assert.equal(createHash('sha256').update(data).digest('hex'),process.argv[2]);
const {rows,fields}=JSON.parse(data);
const results=rows.map(([temperatureBias,humidityBias,seasonalityBias,seaRegionIds,series])=>{
    const v=selected({temperatureBias,humidityBias,seasonalityBias,seaRegionIds},series);
    assert.deepEqual(Object.keys(v),fields);
    return fields.map(key=>v[key]);
});
process.stdout.write(JSON.stringify(results));
