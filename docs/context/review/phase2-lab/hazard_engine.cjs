'use strict';
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const A=require('./hazard_owner.cjs');
const V=require('./profile_runs.cjs');
const J=require('./joined_engine.cjs');
const checks=require('./joined_axes.cjs');
const ref=(source,i)=>require('./evidence/'+source+'-checks.json').worlds.find(x=>x.i===i);
function run(out,i){
    let state;
    const probe=J.run(out,i,'hazard',source=>state=A.prepare(source));
    const {used}=state.hazard.owner;
    const expected=ref('hazard',i);
    assert(used.reads>=expected.n*5*2);
    const before=require(join(out,'profile-reentry-'+i+'.json'));
    const after=probe.data;
    const r=V.read(out,after,'environmentalRhythmPackage','hazard');
    const p=V.read(out,after,'pressureFieldPackage','hazard');
    const old=V.read(out,before,'pressureFieldPackage','reentry');
    const sites=ref('navigation',i);
    const fields=Object.entries(r.domains.navigation).map(([k,y])=>[k,y.perRouteScores]);
    for(const [k,scores] of fields)for(const q of scores){
        const row=sites.rows.find(z=>z.id===q.recordId);
        assert.equal(q.value,row.updated[k]);
        assert.equal(q.value,q.pathTiming.value);
    }
    const nav=checks.navigation(out,after,r);
    assert(!nav.missing&&!nav.aboveDirectAvailability);
    const change=Object.keys(p.domains).filter(k=>C.hash(p.domains[k])!==C.hash(old.domains[k]));
    assert.deepEqual(change,['catastrophe']);
    assert.equal(C.hash(r.domains.storms),ref('storm',i).sha);
    assert.equal(C.hash(p.domains.catastrophe),expected.after);
    assert.equal(C.hash(old.domains.catastrophe),expected.before);
    const loads=checks.axes(p,state.control.input);
    const recovery=checks.relief(r);
    assert.equal(recovery.score,after.relief.resolvedRecoveryMean);
    return {...probe,hazard:{used,change,previous:before.relief,areas:expected.n,category:expected.after,
        participation:state.weather.owner.used,clock:state.owner.used,nav,recovery,
        axes:Object.fromEntries(Object.entries(loads).map(([k,y])=>[k,y.readable]))}};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(run(out,+i),null,1));
}
module.exports={run};
