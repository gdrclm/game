'use strict';
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const R=require('./root_bound.cjs');
const A=require('./root_admission.cjs');
function tests(out){
    const {bound}=R.boundFrom(out);
    const frame=C.read(join(out,'geography.json'));
    const a=A.survey(bound,frame);
    const instrument=bound.x.systems.worldgenAdmission;
    const rejected=[];
    function fail(name,edit){
        const b=structuredClone(frame);
        edit(b);
        assert.throws(()=>A.survey(bound,b));
        rejected.push(name);
    }
    const bank=b=>b.bodies.find(r=>r.contacts.length).contacts[0];
    fail('clock',b=>b.clock=b.stone);
    fail('origin',b=>b.stone=b.height);
    fail('support',b=>b.continents[0].largestContinentalPatchCells--);
    fail('dry',b=>b.extent.dryArea++);
    fail('mountain',b=>b.mountains.pop());
    fail('duplicate',b=>b.bodies.push(b.bodies[0]));
    fail('absent',b=>b.bodies.pop());
    fail('false landfall',b=>bank(b).landCell=bank(b).waterCell);
    fail('foreign sea',b=>bank(b).sea++);
    fail('detached port',b=>bank(b).index=-1);
    fail('shape',b=>b.bodies[0].square=false);
    for(const entry of a.sections){
        assert(instrument.consistent(entry));
        assert(!instrument.consistent({...entry,connected:entry.connected+1}));
    }
    assert.deepEqual(A.survey(bound,frame),a);
    const summary={seed:a.seed,eligible:a.eligible,source:a.source,packet:a.network,coverage:a.coverage,
        required:{continents:frame.continents,mountains:frame.mountains.length,passages:a.sections[0].passages,
            groups:a.coverage.groupCount},version:a.version,areas:frame.extent,
        capacities:a.sections.map(s=>({ids:s.archipelagos,shaped:s.shaped,landed:s.landed,connected:s.connected})),
        rejected,refusedCounterEdits:a.sections.length,receipt:C.hash(a)};
    return summary;
}
if(require.main===module)console.log(JSON.stringify(tests(process.argv[2]),null,1));
module.exports={tests};
