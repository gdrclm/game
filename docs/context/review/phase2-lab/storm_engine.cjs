'use strict';
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const A=require('./storm_owner.cjs');
const V=require('./profile_runs.cjs');
const J=require('./joined_engine.cjs');
const paths=d=>Object.fromEntries(Object.entries(d.navigation).map(([k,f])=>
    [k,f.perRouteScores.map(q=>[q.recordId,q.value,q.pathTiming.value,q.pathTiming.clock])]));
function run(out,i){
    let state;
    const probe=J.run(out,i,'storm',source=>state=A.prepare(source));
    const {used}=state.weather.owner;
    assert(used.calls>=2);
    const before=require(join(out,'profile-navigation-'+i+'.json'));
    const after=probe.data;
    const old=V.read(out,before,'environmentalRhythmPackage','navigation');
    const r=V.read(out,after,'environmentalRhythmPackage','storm');
    const first=V.read(out,before,'pressureFieldPackage','navigation');
    const current=V.read(out,after,'pressureFieldPackage','storm');
    assert.deepEqual(first.domains,current.domains);
    assert.deepEqual(first.synthesized,current.synthesized);
    assert.deepEqual(after.relief,before.relief);
    const domains=Object.keys(old.domains).filter(k=>C.hash(r.domains[k])!==C.hash(old.domains[k]));
    assert(domains.includes('storms'));
    assert(domains.every(k=>['storms','navigation','predictability'].includes(k)));
    assert.deepEqual(paths(old.domains),paths(r.domains));
    const ref=require('./evidence/storm-checks.json').worlds.find(x=>x.i===i);
    assert.equal(C.hash(r.domains.storms),ref.sha);
    const compare=(a,b)=>Object.fromEntries(Object.keys(a.synthesized).map(k=>
        [k,[a.synthesized[k].summary.mean,b.synthesized[k].summary.mean]]));
    return {...probe,storms:{used,domains,series:ref.mask,rows:ref.sha,
        causal:C.hash(current.domains),steady:C.hash(r.domains.recovery),synthesis:compare(old,r)}};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(run(out,+i),null,1));
}
module.exports={run};
