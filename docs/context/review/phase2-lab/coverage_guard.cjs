'use strict';
// Preserve an actual handoff from each version. The projection omits raw branches by contract.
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
assert.equal(hash(previous),require('./evidence/record-guard.json').current);
const scope={Game:{systems:{}}};
previous.forEach((s,i)=>compileFunction(s,['window'],{filename:files[i]})(scope));
const {worldgenPhase2:old,worldgenMacro:original}=scope.Game.systems;
const {worldgenPhase2:p,worldgenMacro:m}=core.load();
const {worldgenPhase2:standalone}=require('../../../../js/worldgen/foundation/node.cjs')
    .loadWorldGen({includeFixtureHarness:true});
const harness=standalone.runPhase2TestHarness();
assert.equal(harness.overallStatus,'pass');
const output={smoke:harness.smokeSuite.summary,regression:harness.regressionSuite.summary,
    before:hash(previous),current:hash(sources(resolve(__dirname,'../../../..'))),controls:[]};

function targets(coverage,source,field,target){
    const src=Object.values(coverage[source]);
    const incoming=new Map();
    for(const row of src)for(const [id,n] of Object.entries(row[field]||{}))
        incoming.set(id,(incoming.get(id)||0)+n);
    const sizes=Object.entries(coverage[target]);
    const missed=sizes.map(([id,row])=>row.landCellCount-(incoming.get(id)||0));
    assert(Math.min(...missed)>=0);
    return {source,field,target,uncovered:missed.reduce((a,b)=>a+b,0),rows:sizes.length,full:missed.filter(n=>!n).length};
}

function doubleCount(source){
    // Change only a relation. Keep both row counts and each individual target check valid.
    const dest=Object.entries(source.climateBands).find(([,v])=>v.landCellCount>0);
    const [target,row]=dest;
    const donors=Object.values(source.reliefRegions).filter(r=>r.landCellCount>0);
    let remaining=row.landCellCount+1;
    for(const r of donors){
        if(!remaining)break;
        const delta=Math.min(remaining,r.landCellCount,row.landCellCount);
        r.climateBandCells={[target]:delta};
        remaining-=delta;
    }
    assert.equal(remaining,0);
}

function check(control){
    const tag=control.generationVersion.endsWith('legacy')?'legacy':'causal';
    const w=JSON.parse(fs.readFileSync(join(dir,tag+'-'+control.seed+'.wire')));
    assert.equal(hash(w),control.hash);
    const {pressureSeed,rhythmSeed}=w.phase0.outputs.phase0Bundle.worldSubSeedMap;
    const g=w.phase1.macroGeographyPackage;
    const b=p.createPhase2InputBundle(w.phase1);
    assert.deepEqual(b,old.createPhase2InputBundle(w.phase1));
    const {environmentalCoverage:coverage,reliefWaterAccess:access}=b.rootSupport;
    assert(coverage&&!Object.hasOwn(coverage,'localWater'));
    assert.equal(hash(access),hash(g.environmentalCoverage.localWater.reliefRegions));
    const key=Object.keys(access).find(id=>access[id].landCellCount>0&&access[id].reachableCellCount>0);
    assert(key);
    const stamp=hash(b);
    const log=[];
    const isValid=record=>record.isValid&&!record.issues.some(v=>v.severity==='error');
    const active='invalid_environmental_coverage';
    function sample(name,mutate,{code=active,oldAccepted=true,root=false,rootAccepted=false}={}){
        const copy=structuredClone(b);
        const h=copy.rootSupport;
        mutate(h.environmentalCoverage,h.reliefWaterAccess,h);
        const was=old.validatePhase2InputBundle(copy);
        const now=p.validatePhase2InputBundle(copy);
        assert.equal(isValid(was),oldAccepted,'before '+name);
        assert(!isValid(now)&&now.issues.some(e=>e.code===code),name+': '+JSON.stringify(now.issues.slice(0,2)));
        assert.throws(()=>p.assertPhase2InputBundle(copy),new RegExp(code));
        const result={name,formerlyPassed:was.isValid,blocked:[...new Set(now.issues.map(r=>r.code))]};
        if(root){
            const full=structuredClone(g.environmentalCoverage);
            mutate(full,full.localWater.reliefRegions);
            const changed={...g,environmentalCoverage:full};
            assert.equal(original.validateEnvironmentalCoverage(changed).length===0,rootAccepted,name);
            const direct=p.validatePhase2MacroGeographyPackageIntake(changed);
            assert(!direct.isValid&&direct.issues.some(r=>r.code===active),'direct '+name);
            assert(!m.validateMacroGeographyPackage(changed,{requireSemanticCompleteness:true}).isValid);
            assert.throws(()=>p.createPhase2InputBundle(changed),/invalid_environmental_coverage/);
            result.source={formerlyPassed:rootAccepted,blocked:true};
        }
        log.push(result);
    }
    const root={root:true};
    sample('negative area',c=>{c.reliefRegions[key].landCellCount=-1;},root);
    sample('lost area',c=>{delete c.reliefRegions[key];},root);
    sample('unsupported version',c=>{c.version=0;},root);
    sample('unknown target',c=>{c.reliefRegions[key].riverBasinCells={orphan:1};},root);
    sample('excess overlap',c=>{c.reliefRegions[key].climateBandCells={[Object.keys(c.climateBands)[0]]:c.reliefRegions[key].landCellCount+1};},root);
    sample('invalid relation',c=>{c.reliefRegions[key].riverBasinCells=[];},root);
    sample('target overdrawn',doubleCount,{root:true,rootAccepted:true});
    sample('wet patch outside refuge',c=>{c.reliefRefuges.regions[key].wateredLandCells=c.reliefRegions[key].landCellCount+1;},root);
    sample('wrong method',c=>{c.reliefRefuges.method='assumed';},root);
    sample('extra summary',(c,a)=>{a.extra=structuredClone(a[key]);},root);
    sample('source count',(c,a)=>{a[key].sourceCellCount=a[key].landCellCount+1;},root);
    sample('inverted flow',(c,a)=>{a[key].meanSourceLowFlow=a[key].meanSourceFlow+1;},root);
    sample('inverted supply',(c,a)=>{a[key].allocatedLowSupplyPerArea=a[key].allocatedSupplyPerArea+1;},root);
    sample('negative climb',(c,a)=>{a[key].meanAscent=-.01;},root);
    sample('false reach',(c,a)=>{a[key].reachableCellCount=a[key].landCellCount+1;},root);
    sample('absent row',(c,a,h)=>{delete a[key];h.replenishmentReference=p.measureReplenishmentReference(a);});
    sample('orphan profile',(c,a,h)=>{delete h.environmentalCoverage;});
    sample('drainage injected',c=>{c.localWater=g.environmentalCoverage.localWater;});
    sample('null geometry',(c,a,h)=>{h.environmentalCoverage=null;});
    sample('wrong scale',(c,a,h)=>{h.worldBounds.width=0;},{code:'invalid_world_bounds'});
    sample('missing reference',(c,a,h)=>{delete h.replenishmentReference;},{code:'invalid_replenishment_reference'});
    sample('unmatched reference',(c,a,h)=>{h.replenishmentReference+=1;},{code:'invalid_replenishment_reference',oldAccepted:false});
    sample('missing summaries',(c,a,h)=>{delete h.replenishmentReference;delete h.reliefWaterAccess;});
    sample('no local measurement',(c,a,h)=>{h.reliefWaterAccess=null;delete h.replenishmentReference;});
    const over=structuredClone(access[key]);
    over.reachableCellCount=over.landCellCount+1;
    const falseShare=old.describeReliefRecoveryWater(over).sourceAccess.reachableLandFraction;
    assert(falseShare>1);
    const partial=structuredClone(b);
    delete partial.rootSupport.environmentalCoverage.reliefRegions[key].riverBasinCells;
    assert(isValid(p.validatePhase2InputBundle(partial)));
    const shape=structuredClone(b);
    delete shape.rootSupport.environmentalCoverage.reliefRefuges;
    delete shape.rootSupport.reliefWaterAccess;
    delete shape.rootSupport.replenishmentReference;
    assert(isValid(p.validatePhase2InputBundle(shape)));
    delete shape.rootSupport.environmentalCoverage;
    assert(isValid(p.validatePhase2InputBundle(shape)));
    const missing=[];
    for(const [owner,direct,ready] of [['validateEnvironmentalCoverage',true,false],
        ['validateProjectedEnvironmentalCoverage',false,true],['validateWaterAccessSummary',true,true],
        ['validateDrainageCoverage',true,false],['validateRegionalIslandEnvironment',true,false]]){
        const fn=m[owner];
        try{
            delete m[owner];
            const validate=[...(direct?[p.validatePhase2MacroGeographyPackageIntake(g)]:[]),
                ...(ready?[p.validatePhase2InputBundle(b)]:[])];
            assert(validate.every(v=>!v.isValid&&v.issues.some(r=>r.code==='missing_coverage_validator')));
            missing.push({owner,checks:validate.length});
        }finally{m[owner]=fn;}
    }
    const checks=targets.bind(null,coverage);
    const gaps=[checks('reliefRegions','climateBandCells','climateBands'),
        checks('reliefRegions','riverBasinCells','riverBasins'),checks('climateBands','riverBasinCells','riverBasins')];
    const changed={...g,environmentalCoverage:structuredClone(g.environmentalCoverage)};
    doubleCount(changed.environmentalCoverage);
    const input=geo=>({...w.phase1,macroGeographyPackage:geo,pressureSeed,rhythmSeed});
    assert.throws(()=>p.createPhase2Engine().run(input(changed)),/invalid_environmental_coverage/);
    let bypass;
    if(tag==='causal'){
        const v=old.createPhase2Engine().run(input(changed));
        bypass={stages:v.stageResults.length,status:v.output.validationReport.finalStatus,
            exported:v.output.exportResult.exported,hash:hash(v.output.exportResult.bundle)};
    }
    assert.equal(hash(b),stamp);
    assert(p.validatePhase2InputBundle(b).isValid);
    assert.equal(hash(w),control.hash);
    const result=p.createPhase2Engine().run(input(g));
    const o=result.output;
    assert(result.stageResults.every(v=>v.status==='pass'));
    const families=p.getPhase2ValidationFamilyIds().map(id=>o.validationReport[id+'Checks']);
    assert(families.every(f=>f.status==='pass'&&f.checks.every(v=>v.status==='pass')));
    assert.equal(hash(o.exportResult.bundle),control.phases[2]);
    assert.deepEqual(o.phase2InputBundle,b);
    console.error(control.seed,log.length,hash(o.exportResult.bundle),bypass);
    return {seed:control.seed,generationVersion:control.generationVersion,retained:control.hash,
        clean:hash(o.exportResult.bundle),bundle:hash(b),bypass,reach:{key,falseShare},gaps,missing,
        stages:result.stageResults.length,families:families.length,checks:families.reduce((n,r)=>n+r.checks.length,0),
        projected:log.length,root:log.filter(r=>r.source).length,cases:log};
}
for(const v of require('./evidence/strict-replay.json'))output.controls.push(check(v));
console.log(JSON.stringify(output,null,1));
