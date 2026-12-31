'use strict';
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const A=require('./navigation_owner.cjs');
const V=require('./profile_runs.cjs');
const J=require('./joined_engine.cjs');
const checks=require('./joined_axes.cjs');
function run(out,i){
    let state;
    const probe=J.run(out,i,'navigation',source=>state=A.prepare(source));
    const {used}=state.owner;
    assert(used.calls>=2&&used.rows===3*state.nav.intervals.size*used.calls);
    const before=require(join(out,'profile-reentry-'+i+'.json'));
    const after=probe.data;
    const old=V.read(out,before,'environmentalRhythmPackage','reentry');
    const r=V.read(out,after,'environmentalRhythmPackage','navigation');
    const first=V.read(out,before,'pressureFieldPackage','reentry');
    const current=V.read(out,after,'pressureFieldPackage','navigation');
    assert.deepEqual(first.domains,current.domains);
    assert.deepEqual(first.synthesized,current.synthesized);
    assert.deepEqual(after.relief,before.relief);
    const domains=Object.keys(old.domains).filter(k=>C.hash(r.domains[k])!==C.hash(old.domains[k]));
    assert(domains.includes('navigation'));
    assert(domains.every(k=>['navigation','predictability'].includes(k)));
    const audit=checks.navigation(out,after,r);
    assert(!audit.missing&&!audit.aboveDirectAvailability);
    const ref=require('./evidence/navigation-checks.json').worlds.find(x=>x.i===i);
    assert.equal(C.hash(r.domains.navigation),ref.hash);
    return {...probe,navigation:{used,domains,audit,
        causal:C.hash(current.domains),steady:C.hash(r.domains.recovery),route:ref.hash}};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(run(out,+i),null,1));
}
module.exports={run};
