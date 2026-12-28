'use strict';
// A retained actual export, then one change at a time at each boundary.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join,resolve}=require('node:path');
const {compileFunction}=require('node:vm');
const core=require('../atlas4/core.cjs');
const files=require('../atlas4/modules.json');
const {hash}=core;
const [dir,before]=process.argv.slice(2);
const sources=root=>files.map(k=>fs.readFileSync(join(root,'js/worldgen',k),'utf8'));
const previous=sources(before);
assert.equal(hash(previous),require('./evidence/intake.json').current);
const scope={Game:{systems:{}}};
previous.forEach((s,i)=>compileFunction(s,['window'],{filename:files[i]})(scope));
const {worldgenPhase2:old,worldgenMacro:original}=scope.Game.systems;
const {worldgenPhase2:p,worldgenMacro:m}=core.load();
const numerical={plates:'upliftBias',continents:'nameSeed',seaRegions:'stormPressure',
    mountainSystems:'ridgeContinuity',volcanicZones:'activityBias',riverBasins:'catchmentScale',
    climateBands:'humidityBias',reliefRegions:'elevationBias',archipelagoRegions:'connectiveValue',
    coastalOpportunityMap:'coastalOpportunityScore',chokepoints:'controlValue',macroRoutes:'baseCost',
    isolatedZones:'isolation',strategicRegions:'stabilityScore'};
const {worldgenMacro:foundation,worldgenPhase2:standalone}=require('../../../../js/worldgen/foundation/node.cjs')
    .loadWorldGen({includeFixtureHarness:true});
const harness=standalone.runPhase2TestHarness();
assert.equal(harness.overallStatus,'pass');
const output={smoke:harness.smokeSuite.summary,regression:harness.regressionSuite.summary,before:hash(previous),current:hash(sources(resolve(__dirname,'../../../..'))),controls:[]};

function check(fixture){
    const tag=fixture.generationVersion.endsWith('legacy')?'legacy':'causal';
    const w=JSON.parse(fs.readFileSync(join(dir,tag+'-'+fixture.seed+'.wire')));
    assert.equal(hash(w),fixture.hash);
    const {pressureSeed,rhythmSeed}=w.phase0.outputs.phase0Bundle.worldSubSeedMap;
    const g=w.phase1.macroGeographyPackage;
    function direct(rows){return {...w.phase1,macroGeographyPackage:rows,pressureSeed,rhythmSeed};}
    const strict={requireSemanticCompleteness:true};
    const b=p.createPhase2InputBundle(w.phase1);
    assert.deepEqual(b,old.createPhase2InputBundle(w.phase1));
    assert.deepEqual(m.validateMacroRecordCollections(g),[]);
    foundation.assertFoundationRecordReferences(g);
    assert.throws(()=>foundation.assertFoundationRecordReferences({...g,plates:undefined}),/plates/);
    assert(m.validateMacroGeographyPackage(g,strict).isValid);
    assert(p.validatePhase2InputBundle(b).isValid);
    const changed={...g,seaRegions:[{...g.seaRegions[0],stormPressure:null},...g.seaRegions.slice(1)]};
    assert(!original.validateSeaRegionRecord(changed.seaRegions[0]).isValid);
    assert(original.validateMacroGeographyPackage(changed,strict).isValid);
    const bad=direct(changed);
    assert(old.validatePhase2MacroGeographyPackageIntake(bad).isValid);
    const stale=old.createPhase2InputBundle(bad);
    assert(old.validatePhase2InputBundle(stale).isValid);
    let bypass=null;
    if(tag==='causal'){
        const res=old.createPhase2Engine().run(bad);
        assert.equal(res.output.exportResult.exported,true);
        assert(res.stageResults.every(v=>v.status==='pass'));
        bypass={stages:res.stageResults.length,status:res.output.validationReport.finalStatus,
                exportHash:hash(res.output.exportResult.bundle)};
    }
    assert.throws(()=>p.createPhase2Engine().run(bad),/invalid_macro_record/);
    assert.throws(()=>p.assertPhase2InputBundle(stale),/invalid_macro_record/);
    const cases=[];
    function probe(k,reason,mutate,index=0){
        const arr=structuredClone(g[k]);
        mutate(arr);
        const root={...g,[k]:arr};
        assert.throws(()=>foundation.assertFoundationRecordReferences(root),e=>Array.isArray(e.issues)&&e.issues.length>0);
        const validation=m.validateMacroGeographyPackage(root,strict);
        assert(!validation.isValid,k+' '+reason);
        assert(validation.errors.some(t=>t.includes(k+'['+index+']')),k+' '+reason);
        const result=p.validatePhase2MacroGeographyPackageIntake(direct(root));
        function where(v,path){
            const entry=v.issues.find(i=>i.path===path&&i.code==='invalid_macro_record');
            assert(!v.isValid&&entry,reason+' '+path);
            return entry.message;
        }
        const msg=where(result,'macroGeographyPackage.'+k+'['+index+']');
        if(k!=='plates'){
            const group=Object.hasOwn(b.recordCollections.physical,k)?'physical':'structural';
            const rb={...b,recordCollections:{...b.recordCollections,
                    [group]:{...b.recordCollections[group],[k]:arr}}};
            assert.equal(where(p.validatePhase2InputBundle(rb),'phase2InputBundle.recordCollections.'+
                group+'.'+k+'['+index+']'),msg);
        }
        cases.push({key:k,reason,index,issue:msg});
    }
    for(const [k,field] of Object.entries(numerical)){
        probe(k,'missing '+field,r=>delete r[0][field]);
        probe(k,'null '+field,r=>r[0][field]=null);
        probe(k,'duplicate',r=>r.push(structuredClone(r[0])),g[k].length);
    }
    for(const [label,x] of [['not finite',NaN],['string','0.5'],['negative',-.1],['outside',1.001]]){
        probe('seaRegions',label,r=>r[0].stormPressure=x);
    }
    probe('seaRegions','broken link',r=>{
        r[0].climateBandIds=['missing_band'];
        r[0].primaryClimateBandId='missing_band';
    });
    probe('continents','unknown terrain',r=>r[0].reliefRegionIds.push('missing_rock'));
    probe('seaRegions','unknown navigation',r=>r[0].navigability=null);
    probe('macroRoutes','unknown waypoint',r=>r[0].through.push('missing_choke'));
    probe('macroRoutes','unknown destination',r=>r[0].toRegion='missing_end');
    probe('chokepoints','unknown waterway',r=>r[0].adjacentRegions.push('missing_sea'));
    probe('isolatedZones','no supply source',r=>r[0].resupplyDifficulty=undefined);
    probe('coastalOpportunityMap','empty object',r=>r[0]={});
    probe('archipelagoRegions','invalid primary',r=>r[0].primarySeaRegionId='detached');
    for(const endpoint of [0,1]){
        const seaRegions=structuredClone(g.seaRegions);
        seaRegions[0].stormPressure=endpoint;
        assert.deepEqual(m.validateMacroRecordCollections({seaRegions}),[]);
    }
    const owner=m.validateMacroRecordCollections;
    delete m.validateMacroRecordCollections;
    try{
        for(const v of [p.validatePhase2MacroGeographyPackageIntake(g),p.validatePhase2InputBundle(b)]){
            assert(!v.isValid&&v.issues.some(r=>r.code==='missing_macro_record_validator'));
        }
    }finally{m.validateMacroRecordCollections=owner;}
    assert.equal(hash(w),fixture.hash);
    const result=p.createPhase2Engine().run(direct(g));
    assert(result.stageResults.every(v=>v.status==='pass'));
    const o=result.output;
    assert.equal(hash(o.exportResult.bundle),fixture.phases[2]);
    assert.deepEqual(o.phase2InputBundle,b);
    const families=p.getPhase2ValidationFamilyIds().map(id=>o.validationReport[id+'Checks']);
    assert(families.every(f=>f.status==='pass'&&f.checks.every(v=>v.status==='pass')));
    const final={seed:fixture.seed,generationVersion:fixture.generationVersion,retained:fixture.hash,
        clean:hash(o.exportResult.bundle),acceptedInvalidBefore:bypass,restored:true,
        stages:result.stageResults.length,families:families.length,checks:families.reduce((n,r)=>n+r.checks.length,0),
        root:cases.length,bundle:cases.filter(v=>v.key!=='plates').length,missingValidators:2,cases};
    console.error(fixture.seed,final.root,final.bundle,final.clean);
    return final;
}
for(const v of require('./evidence/strict-replay.json'))output.controls.push(check(v));
console.log(JSON.stringify(output,null,1));
