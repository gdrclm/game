'use strict';
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const K=require('./recovery_checks.cjs');
const E=require('./reentry_owner.cjs');
const O=require('./recovery_owner.cjs');
const V=require('./profile_runs.cjs');
const D=require('./recovery_probe.cjs');
const val=C.owner('phase2/validation/index.js','measureReliefRelevance,measureTensionRelief');
function toy(){
    const measure=(n,t)=>E.fraction({landCellCount:n,dryTicks:t},4);
    assert.equal(measure(0,0),null);
    const probe=(n,t,q)=>E.partition(measure(n,t),1,.25*q,.125*q,{replenishedShelterSupport:.5*q},1,1,.125);
    const reference=probe(1,16,1),extraWet=probe(2,16,.5),half=probe(1,8,.5),none=probe(1,0,0);
    assert.deepEqual(reference,{localSupport:.4375,persistentSupport:.625,repeatedSupport:.34375,returnTerm:.125});
    assert.deepEqual(half,extraWet);
    for(const k of Object.keys(reference)){
        assert.equal(half[k],reference[k]/2,k);
        assert.equal(none[k],0,k);
    }
    const flooded=E.partition(0,1,0,0,undefined,.8,1,.2);
    assert.deepEqual(none,flooded);
    const invalid=[()=>measure(0,1),()=>measure(-1,0),()=>measure(1,17),()=>measure(1,.5),
        ()=>measure(1,NaN),()=>probe(1,0,1)];
    for(const f of invalid)assert.throws(f);
    return {reference,extraWet,half,none,invalid:invalid.length};
}
function register(source,more=[]){
    const {bound,projection}=source;
    return O.install(bound,projection,O.all,[E.patch(projection,bound.x.waterSites.p),...more]);
}
function compare(before,after,projection){
    const {table,proof}=projection;
    let wetTicks=0,restricted=0,land=0,unchanged=0,reentryBefore=0,reentryAfter=0,loss=0;
    for(const [k,row] of Object.entries(before)){
        const current=after[k];
        if(k==='stabilizationInterval')assert.deepEqual(row.summary,current.summary);
        for(const [j,v] of row.perReliefScores.entries()){
            const id=v.recordId,t=current.perReliefScores[j],q=table[id],n=q.landCellCount;
            assert.equal(t.recordId,id);
            const share=E.fraction(q,proof.steps);
            if(share===1||share===null)assert.deepEqual(t,v);
            assert(t.value<=v.value);
            const u=v.supportContextSnapshot,w=t.supportContextSnapshot;
            if(k==='stabilizationInterval')assert.deepEqual(t,{...v,supportContextSnapshot:{...u,recoveryCapacity:w.recoveryCapacity}});
            for(const prop of ['localWater','refuge','landCellCount','mobilityReentrySupport',
                'accessibleTerrain','supportWindow','routeIds','stabilizationDrag','scarcityDrag'])
                assert.deepEqual(u[prop],w[prop]);
            if(k!=='recoveryTempo'||!n)continue;
            const a=u.tempoReentryContribution,b=w.tempoReentryContribution;
            assert(Math.abs(a*share-b)<=1.00001e-6);
            const diff=.25*u.accessibleTerrain*u.supportWindow*(1-share);
            assert(Math.abs(u.recoveryCapacity-w.recoveryCapacity-diff)<1.4e-6);
            wetTicks+=n*proof.steps*4-q.dryTicks;
            land+=n;
            if(share!==1)restricted++;
            else unchanged++;
            reentryBefore+=a*n;reentryAfter+=b*n;loss+=a*n*(1-share);
        }
    }
    return {land,restricted,unchanged,wetTicks,yearEquivalent:wetTicks/(4*proof.steps),
        reentryBefore,reentryAfter,loss,stats:D.compare(after)};
}
function read(out,i){
    const mode='recovery',receipt=require(join(out,'profile-'+mode+'-'+i+'.json'));
    const get=k=>V.read(out,receipt,k,mode);
    const u=get('phase2InputBundle'),b=get('phase2RecordBindingLayer'),r=get('environmentalRhythmPackage'),
        p=get('pressureFieldPackage');
    const input={inputBundle:u,phase2InputBundle:u,phase2RecordBindingLayer:b,
        pressureSynthesisOutput:{domainLayers:p.domains,synthesized:p.synthesized}};
    return {receipt,input,r,p};
}
function real(out,i){
    const {receipt,input,r,p}=read(out,i);
    const source=K.load(out,i);
    const lab=register(source);
    assert.equal(receipt.packet,source.projection.proof.geometry);
    const opt={deterministicSeed:lab.x.c.v.w.streams.rhythmSeed};
    const run=q=>q.x.p.createRecoveryReliefSynthesis(opt).run(input).domain;
    const original=O.install(source.bound,source.projection);
    assert.deepEqual(run(original),r.domains.recovery);
    const y=run(lab);
    const stats=compare(r.domains.recovery,y,source.projection);
    assert.deepEqual(y,run(lab));
    assert.deepEqual(run(original),r.domains.recovery);
    const next=lab.x.p.createEnvironmentalRhythmSynthesis(opt).run({...input,rhythmDomainLayers:{...r.domains,recovery:y}});
    const state={...r,domains:next.domainLayers,synthesized:next.synthesized};
    assert.deepEqual(receipt.relief,val.measureTensionRelief(p,r));
    const q=structuredClone(source.projection);
    q.proof.steps++;
    assert.throws(()=>register({...source,projection:q}));
    return {i,seed:receipt.seed,packet:receipt.packet,pressure:C.hash(p.domains),before:C.hash(r.domains.recovery),
        after:C.hash(y),...stats,previous:receipt.relief,next:val.measureTensionRelief(p,state),signals:val.measureReliefRelevance(state)};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify({toy:toy(),...(i&&{real:real(out,+i)})},null,1));
}
module.exports={toy,real,register,read,compare};
