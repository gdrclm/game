'use strict';
// A single engine for an authenticated spherical input and its actual readers.
// All four post-synthesis stages are the registered Phase 2 stages.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const K=require('./recovery_checks.cjs');
const R=require('./reentry_checks.cjs');
const L=require('./profile_local.cjs');
const T=require('./profile_engine.cjs');
const V=require('./profile_runs.cjs');
function prepare(source,more=[]){
    const bound=R.register(source,more);
    return {bound,control:L.configure(bound)};
}
function invoke({bound,control}){
    const result=T.run(bound,control.get);
    const y=result.output;
    const data=V.receipt(bound,result);
    assert.deepEqual(y.phase2InputBundle,control.input);
    assert.deepEqual(y.phase2RecordBindingLayer,control.binding);
    assert.equal(data.total,37);
    assert.equal(data.entries,control.space.receipt.total);
    assert(bound.owner.used.water>=2&&bound.owner.used.hydrology>=2);
    console.error(data.seed,data.entries,data.status,data.problems.map(q=>q.checkId),data.exported);
    L.replay(bound,control,y.pressureFieldPackage,y.environmentalRhythmPackage);
    return {result,data};
}
function run(out,i,mode='reentry',build=prepare){
    const start=performance.now();
    const source=K.load(out,i);
    const model=build(source),{bound,control}=model;
    const prepared=performance.now();
    console.error(mode,i,'prepared',Math.round(prepared-start));
    const {result,data}=invoke(model);
    const engine=performance.now();
    const y=result.output;
    assert.deepEqual(y.pressureFieldPackage.domains.hydrology,source.projection.hydrology);
    assert.equal(data.packet,source.projection.proof.geometry);
    const baseline=require(join(out,'profile-indexed-'+i+'.json'));
    for(const k of ['phase2InputBundle','phase2RecordBindingLayer'])assert.equal(data.hashes[k],baseline.hashes[k]);
    assert.equal(data.source,baseline.source);
    V.save(out,mode,result,data);
    const recovery=C.hash(y.environmentalRhythmPackage.domains.recovery);
    if(mode==='reentry'&&fs.existsSync(join(out,'reentry-test-'+i+'.json'))){
        const {real}=require(join(out,'reentry-test-'+i+'.json'));
        assert.equal(recovery,real.after);
        assert.equal(C.hash(y.pressureFieldPackage.domains),real.pressure);
        assert.deepEqual(data.relief,real.next);
    }
    const proof={mode,projection:source.projection.proof,profiles:control.space.receipt,
        used:bound.owner.used,recovery,data,report:y.validationReport,
        result:data.exported?{exported:true,bundleBytes:Buffer.byteLength(JSON.stringify(y.exportResult.bundle)),
            keys:Object.keys(y.exportResult.bundle)}:y.exportResult,exportDigest:C.hash(y.exportResult)};
    const cost={mode,i,node:process.version,loadMs:Math.round(prepared-start),
        engineReplayAndHashesMs:Math.round(engine-prepared),
        receiptAndCompressionMs:Math.round(performance.now()-engine),maxRSS:process.resourceUsage().maxRSS};
    fs.writeFileSync(join(out,'profile-cost-'+mode+'-'+i+'.json'),JSON.stringify(cost,null,1)+'\n');
    return proof;
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(run(out,+i),null,1));
}
module.exports={prepare,invoke,run};
