'use strict';
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const assert=require('node:assert/strict');
const {worldgenFoundation:f,worldgenAdmission:a}=require(process.cwd()+'/js/worldgen/foundation/node.cjs').loadWorldGen();
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const seed=createHash('sha256').update('PATHS/06-A2-J/B0/checkpoint').digest().readUInt32BE();
const rows=[a.historical,a.version].map(admissionVersion=>{
    const {attempt,world}=f.assessWorldSeed(seed,{admissionVersion});
    assert(['geographic','accepted','retryable_gameplay'].includes(attempt.status));
    const {admission:v}=attempt;
    assert.equal(v.version,admissionVersion);
    return {seed,admissionVersion,status:attempt.status,strict:attempt.strictExport,
        continents:hash(v.continents),records:hash(v.bodies),seas:hash(v.seas),
        reasons:v.reasons.map(x=>x.code),connected:v.connected,extent:v.extent,
        exportedWorld:world?hash(world.phase1):null};
});
for(const k of ['strict','continents','records','seas','connected'])assert.deepEqual(rows[0][k],rows[1][k]);
fs.writeFileSync(__dirname+'/holdout.json',JSON.stringify(rows,null,1)+'\n');
