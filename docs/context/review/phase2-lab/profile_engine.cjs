'use strict';
// Supply only two summary readers to a fresh spherical registry. No edits to
// production modules, contracts, validation, replay, rebalance or export.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const C=require('./carriers.cjs');
const W=require('./profile_walk.cjs');
const filename=join(__dirname,'../../../../js/worldgen/phase2/summaries/index.js');
const source=fs.readFileSync(filename,'utf8');
const lo=source.indexOf('    function buildRecordPressureEntries(');
const hi=source.indexOf('    function buildRecordBoundPressureProfile(',lo);
assert(hi>lo&&lo>0);
const rewrite=source.slice(0,lo)+
    '    const buildRecordPressureEntries = summarize;\n'+
    '    const buildRecordRhythmEntries = summarize;\n'+source.slice(hi);
function install(x,summarize=W.accumulator()){
    const p=x.p;
    assert.notEqual(p,C.p);
    assert.equal(x.g.marineGeometryVersion,3);
    const copy={...p,__contractFirstStubs:{}};
    const scope={Game:{systems:{...x.systems,worldgenPhase2:copy}}};
    compileFunction(rewrite,['window','summarize'],{filename:filename+'#lab'})(scope,summarize);
    for(const k of ['createPressureSummaryGenerator','createRhythmSummaryGenerator']){
        assert.equal(typeof copy[k],'function');
        assert.notEqual(p[k],copy[k]);
        p[k]=copy[k];
    }
}
const outputs=['validationReport','pressureFieldPackage','environmentalRhythmPackage','pressureSummaryOutput',
    'rhythmSummaryOutput','phase2InputBundle','phase2RecordBindingLayer'];
function run(bound,summarize){
    const {x,g}=bound;
    const {pressureSeed,rhythmSeed}=x.c.v.w.streams;
    if(summarize!==false)install(x,summarize);
    const r=x.p.createPhase2Engine().run({macroGeographyPackage:g,pressureSeed,rhythmSeed});
    const {stageResults,executionOrder,output,metadata}=r;
    assert.deepEqual(executionOrder,['intake','binding','pressure','recovery','rhythm','summaries','validation','rebalance','export']);
    assert.equal(stageResults.length,executionOrder.length);
    assert(metadata.executionOrderMatchesPipeline&&metadata.blocksInvalidOutputs&&!metadata.skipsValidationGate);
    const {validationReport:report,exportResult}=output;
    const hashes=Object.fromEntries(outputs.map(k=>[k,C.hash(output[k])]));
    const header={seed:x.c.u.seed,i:x.c.u.i,packet:C.hash(g),engine:r.version,order:executionOrder,stageResults,
        hashes,status:report.finalStatus,exported:exportResult.exported};
    return {header,output};
}
module.exports={install,run,outputs,source,rewrite};
