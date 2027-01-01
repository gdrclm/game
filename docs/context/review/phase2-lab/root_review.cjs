'use strict';
// Reopen retained full runs made before the assessment option. Never synthesize a rebalance response.
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const R=require('./root_bound.cjs');
const E=require('./root_engine.cjs');
const A=require('./root_admission.cjs');
const J=require('./joined_engine.cjs');

function replay(out,referenceOut){
    const recorded=C.read(join(out,'engine.json'));
    const source=R.boundFrom(out);
    const frame=C.read(join(out,'geography.json'));
    const admission=A.survey(source.bound,frame);
    let assessment;
    if(recorded.data.exported){
        assert(referenceOut&&fs.realpathSync(out)!==fs.realpathSync(referenceOut),'independent replay required');
        const {world}=require('./root_wire.cjs').open(out,join(out,'world.json.gz'),
            source.bound.header.seed,require('./root_wire.cjs').version,C.read(join(referenceOut,'world.json')));
        assert.equal(C.hash(world.phase2.validationReport),recorded.data.validationSignature);
        assessment=A.classify(source.bound,null,recorded.data,admission);
    }else{
        const model=E.prepare(source);
        const {result,data}=J.invoke(model);
        assert.deepEqual(data,recorded.data);
        assert.deepEqual(result.output.validationReport,recorded.report);
        assert.deepEqual(result.output.exportResult,recorded.result);
        assert.equal(C.hash(result.output.exportResult),recorded.exportDigest);
        assessment=A.classify(model.bound,result,data,admission);
    }
    for(const [k,v] of Object.entries({admission,assessment}))
        fs.writeFileSync(join(out,k+'.json'),JSON.stringify(v,null,1)+'\n');
    return {seed:frame.seed,coverage:admission.coverage,assessment};
}
if(require.main===module)console.log(JSON.stringify(replay(...process.argv.slice(2))));
module.exports={replay};
