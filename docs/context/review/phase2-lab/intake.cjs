'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join,resolve}=require('node:path');
const {compileFunction}=require('node:vm');
const core=require('../atlas4/core.cjs');
const files=require('../atlas4/modules.json');
const ref=require('../atlas4/evidence/runtime.json');
const {hash}=core;
const [dir,before]=process.argv.slice(2);
const sources=root=>files.map(k=>fs.readFileSync(join(root,'js/worldgen',k),'utf8'));

// Pin all previous source bytes, not just version names.
const previous=sources(before);
assert.equal(hash(previous),ref.moduleSources);
const scope={Game:{systems:{}}};
previous.forEach((s,i)=>compileFunction(s,['window'],{filename:files[i]})(scope));
const {worldgenPhase2:old}=scope.Game.systems;
const {worldgenPhase2:p,worldgenMacro:m}=core.load();
const data={baseline:ref.moduleSources,current:hash(sources(resolve(__dirname,'../../../..'))),controls:[]};

function runInput(w){
    const {pressureSeed,rhythmSeed}=w.phase0.outputs.phase0Bundle.worldSubSeedMap;
    return {...w.phase1,pressureSeed,rhythmSeed};
}

function invalidReports(ok){
    const modified=change=>{
        const r=structuredClone(ok);
        change(r);
        return r;
    };
    return {
        missing:undefined,empty:{},null:null,nonBoolean:{...ok,isValid:'true'},
        onlyFlag:{isValid:true},explicitFailure:{...ok,isValid:false},
        missingScore:modified(r=>delete r.scores.chokeValue),
        nonFinite:modified(r=>r.scores.chokeValue=NaN),
        contradictory:modified(r=>r.failReasons.push('failed')),
        blocked:modified(r=>r.diagnostics.blockedDownstreamPhases.push('exportPackage')),
        corruptedAction:modified(r=>r.rebalanceActions.push(7)),
        scoreBelow:modified(r=>r.scores.chokeValue=.3-Number.EPSILON),
        meanBelow:modified(r=>{for(const k of Object.keys(r.scores))r.scores[k]=.5;r.scores.unknown=1;}),
    };
}

function checkControl(tag,seed){
    const w=JSON.parse(fs.readFileSync(join(dir,tag+'-'+seed+'.wire')));
    const row=ref.fixtures.find(v=>v.generationVersion===w.generationVersion&&v.seed===seed);
    assert.equal(hash(w),row.hash);
    const input=runInput(w),macro=input.macroGeographyPackage;
    const ok=macro.validationReport;
    const result=p.createPhase2Engine().run(input);
    const stages=result.stageResults.map(a=>a.stageId);
    assert.deepEqual(stages,['intake','binding','pressure','recovery','rhythm','summaries','validation','rebalance','export']);
    assert(result.stageResults.every(v=>v.status==='pass'));
    const o=result.output;
    const bundle=o.phase2InputBundle;
    assert.equal(p.validatePhase2InputBundle(bundle).isValid,true);
    assert.deepEqual(bundle.rootSupport.validationReport,ok);
    assert.equal(o.exportResult.exported,true);
    assert.equal(hash(o.exportResult.bundle),row.phases[2]);
    const families={};
    for(const id of p.getPhase2ValidationFamilyIds()){
        const group=o.validationReport[id+'Checks'];
        assert.equal(group.familyId,id);
        assert.equal(group.status,'pass');
        assert(group.checks.every(v=>v.status==='pass'));
        families[id]=group.checks.map(v=>v.checkId);
    }
    assert.deepEqual(Object.values(families).map(v=>v.length),[8,9,4,4,4,5,3]);
    const ids=o.phase2RecordBindingLayer.recordIndexTables.byRecordType;
    const counts={};
    for(const key of p.getPhase2RequiredMacroRootRecordKeys()){
        const rows=macro[key];
        assert.equal(rows.length,row.collections[key]);
        counts[key]=rows.length;
        const table=ids[key];
        if(!table){
            assert.equal(key,'coastalOpportunityMap');
            assert.deepEqual(bundle.recordCollections.structural[key],rows);
            continue;
        }
        assert.equal(table.skippedCount,0);
        const originals=rows.map(v=>v[table.idField]);
        assert.equal(new Set(originals).size,rows.length);
        assert.deepEqual([...table.recordIds].sort(),originals.sort());
    }
    assert.equal(Object.keys(counts).length,13);
    const bad=invalidReports(ok);
    const altered={...input,macroGeographyPackage:{...macro,validationReport:{}}};
    assert(!m.validateMacroGeographyPackage(altered.macroGeographyPackage,{requireSemanticCompleteness:true}).isValid);
    let before;
    if(tag==='causal'){
        assert.equal(old.validatePhase2MacroGeographyPackageIntake(altered).isValid,true);
        const oldRun=old.createPhase2Engine().run(altered).output;
        assert.equal(oldRun.exportResult.exported,true);
        before={validation:oldRun.validationReport.finalStatus,wronglyExported:hash(oldRun.exportResult.bundle)};
        assert.equal(before.wronglyExported,row.phases[2]);
    }
    assert.throws(()=>p.createPhase2Engine().run(altered),/invalid_validation_report/);
    const failures={};
    for(const [id,r] of Object.entries(bad)){
        const root={...macro,validationReport:r};
        const rootSupport={...bundle.rootSupport,validationReport:r};
        if(id==='missing'){delete root.validationReport;delete rootSupport.validationReport;}
        const check=p.validatePhase2MacroGeographyPackageIntake(root);
        const after=p.validatePhase2InputBundle({...bundle,rootSupport});
        assert(!check.isValid&&!after.isValid,id);
        const why=[check,after].map(v=>v.issues.filter(i=>i.path.includes('validationReport')).map(i=>i.code));
        const code=id==='explicitFailure'?'failed_macro_validation_report':'invalid_validation_report';
        assert.deepEqual(why,id==='missing'?[['missing_required_root_support'],['missing_phase2_input_bundle_root_support']]:[[code],[code]],id);
        failures[id]=why.map(a=>a[0]);
    }
    const test=structuredClone(ok);
    test.scores.chokeValue=.30;
    for(const k of Object.keys(test.scores))if(k!=='chokeValue')test.scores[k]=.75;
    assert(m.validateMacroReportForDownstream(test).isValid);
    const fn=m.validateMacroReportForDownstream;
    try{
        delete m.validateMacroReportForDownstream;
        assert(p.validatePhase2InputBundle(bundle).issues.some(i=>i.code==='missing_macro_report_validator'));
    }finally{m.validateMacroReportForDownstream=fn;}
    assert.equal(hash(w),row.hash);
    return {seed,version:w.generationVersion,stages,counts,indexed:Object.keys(ids).length,
        families,phase2:row.phases[2],before,failures,missingOwnerRejected:true,minimumAccepted:true};
}
data.controls.push(checkControl('causal',2027808484),checkControl('legacy',3224355349));
console.log(JSON.stringify(data,null,1));
