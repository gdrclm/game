'use strict';
// Private caller supplies a directory produced by an independent execution of run_candidate.
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const W=require('./root_wire.cjs');
function check(out,file,seed,algorithm,python){
    const stamp=C.read(join(out,'world.json'));
    const model=W.open(out,file,seed,algorithm,stamp);
    const {world,bound}=model;
    assert.deepEqual(world.phase2.validationReport,C.read(join(out,'engine.json')).report);
    const extra=python?require('./root_projection.cjs').write(model,out,python,stamp):{};
    return {...stamp,...extra,packet:bound.header.packet,phase0:C.hash(world.phase0),
        phase2:C.hash(world.phase2),report:C.hash(world.phase2.validationReport)};
}
if(require.main===module){
    const [out,file,id,algorithm,python]=process.argv.slice(2);
    console.log(JSON.stringify(check(out,file,Number(id),algorithm,python)));
}
module.exports={check};
