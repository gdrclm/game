'use strict';
// Reconstruct the measured denominators of both sides of the design test.
// Read only the saved input and result of the same engine invocation.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const V=require('./profile_runs.cjs');
const {readClock,contained}=require('./route_metric.cjs');
const close=(a,b)=>assert.equal(a,b);
const sum=a=>a.reduce((s,n)=>s+n,0);
const mean=a=>sum(a)/a.length;
const weights={perBandScores:'climateBands',perBasinScores:'riverBasins',perReliefScores:'reliefRegions'};
function equal(x,y){assert(Math.abs(x-y)<=5.00001e-7,x+' != '+y);}
function source(field,coverage){
    const keys=Object.keys(field).filter(k=>/^per\w+Scores$/.test(k));
    assert.equal(keys.length,1,field.fieldId);
    const key=keys[0];
    const rows=field[key],carrier=weights[key];
    assert.equal(new Set(rows.map(q=>q.recordId)).size,rows.length);
    assert(rows.length&&rows.every(q=>Number.isFinite(q.value)));
    if(!carrier){
        equal(mean(rows.map(q=>q.value)),field.summary.mean);
        return {value:field.summary.mean,count:rows.length};
    }
    const cells=rows.map(q=>coverage[carrier][q.recordId].landCellCount);
    assert(cells.every(n=>Number.isInteger(n)&&n>=0));
    const total=sum(cells);
    assert(total>0);
    return {value:sum(rows.map((q,j)=>q.value*cells[j]))/total,count:rows.length,land:total};
}
function axes(p,u){
    const result={};
    for(const [id,y] of Object.entries(p.synthesized)){
        const terms=y.components.map(v=>{
            const f=p.domains[v.domainId][v.fieldId];
            const q=source(f,u.rootSupport.environmentalCoverage);
            assert.equal(q.land,v.landCellCount);
            equal(q.value,v.value);
            equal(q.value*v.weight,v.weightedValue);
            return [v.fieldId,v.weight,v.value,v.weightedValue,q.count,q.land??null];
        });
        equal(sum(terms.map(t=>t[3]))/sum(terms.map(t=>t[1])),y.value);
        assert.equal(y.value,y.summary.mean);
        result[id]={base:y.value,readable:y.readabilityValue,terms};
    }
    assert.equal(Object.keys(result).length,7);
    return result;
}
function relief(r){
    const q=r.domains.recovery,syn=r.synthesized.recoveryProfile;
    const w=syn.components;
    const positions=q.stabilizationInterval.perReliefScores;
    let amount=0,land=0;
    for(const [j,row] of positions.entries()){
        const cells=row.supportContextSnapshot.landCellCount;
        const values=w.map(t=>{
            const s=q[t.fieldId].perReliefScores[j];
            assert.equal(s.recordId,row.recordId);
            assert.equal(s.supportContextSnapshot.landCellCount,cells);
            return t.weight*s.value;
        });
        land+=cells;
        amount+=cells*(sum(values)/sum(w.map(v=>v.weight)))/(1+row.value);
    }
    equal(amount/land,syn.readabilityValue);
    return {land,mean:amount/land,score:syn.readabilityValue};
}
function navigation(out,receipt,r){
    const ref=require('./evidence/wind-lines.json').find(v=>v.i===receipt.i);
    const v=require('./evidence/site-resource.json').find(v=>v.i===receipt.i);
    assert.equal(ref.seed,receipt.seed);
    const file=fs.readFileSync(join(out,v.mode,'bound',receipt.seed+'-routes.json'));
    assert.equal(C.rawHash(file),ref.routes);
    const {routes,ticks}=JSON.parse(file);
    const d=r.domains.navigation;
    const lookup=name=>C.index(d[name].perRouteScores,'recordId');
    const blocked=lookup('blockedIntervalFrequency'),window=lookup('navigationWindowReliability');
    let missing=0,impossible=0,partial=0,backup=0;
    for(const row of routes){
        readClock(row.window,ticks);
        contained(row.window,row.reachable,ticks);
        const b=blocked.get(row.id),a=window.get(row.id);
        const open=row.window.steps/ticks;
        if(open===1)continue;
        partial++;
        if(row.reachable.steps>row.window.steps)backup++;
        if(!b.value)missing++;
        if(a.value>open+5.01e-7)impossible++;
    }
    return {total:routes.length,ticks,partial,missing,backup,aboveDirectAvailability:impossible,
        direct:mean(routes.map(q=>q.window.steps/ticks)),any:mean(routes.map(q=>q.reachable.steps/ticks)),
        blocked:d.blockedIntervalFrequency.summary.mean,navigation:r.synthesized.navigationRhythm.readabilityValue};
}
function verify(out,i,mode){
    const d=JSON.parse(fs.readFileSync(join(out,'profile-'+mode+'-'+i+'.json')));
    const read=k=>V.read(out,d,k,mode);
    const p=read('pressureFieldPackage'),r=read('environmentalRhythmPackage'),u=read('phase2InputBundle');
    const a=axes(p,u),b=relief(r),n=navigation(out,d,r);
    const projection=mean(Object.values(a).map(y=>y.readable));
    close(projection,d.relief.pressureStats.mean);
    close(projection-b.score,d.relief.tensionReliefDelta);
    assert.equal(b.score,d.relief.resolvedRecoveryMean);
    return {seed:d.seed,i,mode,verification:d.validationSignature,axes:a,base:mean(Object.values(a).map(y=>y.base)),
        projection,recovery:b,delta:projection-b.score,navigation:n};
}
if(require.main===module){
    const [out,mode,...sites]=process.argv.slice(2);
    console.log(JSON.stringify({terms:['field','weight','value','weighted','records','land'],
        rows:sites.map(i=>verify(out,+i,mode))},null,1));
}
module.exports={axes,relief,navigation,verify};
