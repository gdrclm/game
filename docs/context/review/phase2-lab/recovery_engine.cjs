'use strict';
// A single T2 invocation. Keep wall time separate from reproducible data.
const assert=require('node:assert/strict');
const {join}=require('node:path');
const fs=require('node:fs');
const K=require('./recovery_checks.cjs');
const O=require('./recovery_owner.cjs');
const T=require('./profile_engine.cjs');
const V=require('./profile_runs.cjs');
const C=require('./carriers.cjs');
const D=require('./recovery_probe.cjs');
const mode='recovery';
function run(out,i){
    const t0=performance.now();
    const tests=K.test();
    const source=K.load(out,i);
    const negative=K.reject(source);
    const bound=O.install(source.bound,source.projection);
    const t1=performance.now();
    console.error(i,'T0/T1 checked, entering engine',negative);
    const result=T.run(bound);
    const t2=performance.now();
    const data=V.receipt(bound,result);
    const baseline=require(join(out,'profile-indexed-'+i+'.json'));
    assert.equal(data.packet,baseline.packet);
    assert.equal(data.source,baseline.source);
    for(const k of ['phase2InputBundle','phase2RecordBindingLayer'])assert.equal(data.hashes[k],baseline.hashes[k]);
    const {pressureFieldPackage:p,environmentalRhythmPackage:r,exportResult:e}=result.output;
    assert.deepEqual(p.domains.hydrology,source.projection.hydrology);
    assert(bound.owner.used.water>=2&&bound.owner.used.hydrology>=2);
    const snapshot=D.compare(r.domains.recovery);
    assert.equal(snapshot.land,negative.land);
    assert.equal(data.total,37);
    V.save(out,mode,result,data);
    const end=performance.now();
    const cost={mode,i,node:process.version,loadAndChecksMs:Math.round(t1-t0),
        engineAndHashesMs:Math.round(t2-t1),receiptAndCompressionMs:Math.round(end-t2),
        maxRSS:process.resourceUsage().maxRSS};
    fs.writeFileSync(join(out,'profile-cost-'+mode+'-'+i+'.json'),JSON.stringify(cost,null,1)+'\n');
    return {proof:source.projection.proof,tests,negative,used:bound.owner.used,snapshot,
        data,exportDigest:C.hash(e),bundleBytes:e.exported?Buffer.byteLength(JSON.stringify(e.bundle)):null};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(run(out,+i),null,1));
}
module.exports={run};
