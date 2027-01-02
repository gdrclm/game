'use strict';
// B1–B8, B37–39. No generated worlds, calibration or experimental hooks.
const assert=require('node:assert/strict');
const {join}=require('node:path');
const {readFileSync}=require('node:fs');
const {compileFunction}=require('node:vm');
const {load,hash}=require('../atlas4/core.cjs');

function registered(){
    const systems=load();
    const filename=join(__dirname,'../../../../js/worldgen/phase2/tests/index.js');
    compileFunction(readFileSync(filename,'utf8'),['window'],{filename})({Game:{systems}});
    return systems.worldgenPhase2;
}
function seeds(p){
    const catalog=p.getPhase2SubSeedNamespaceCatalog();
    assert.equal(catalog.layerRoots.length,7);
    const names=Object.values(catalog.namespacesByGroup).flat();
    assert.equal(names.length,42);
    assert.deepEqual(new Set(catalog.allNamespaces),new Set(['phase2',...names]));
    assert.equal(new Set(names).size,42);
    const parent={pressureSeed:0,macroSeed:314,rhythmSeed:4294967295,testSeed:720};
    const digest=[];
    for(const purpose of ['pressure','rhythm','recovery']){
        const field=purpose==='pressure'?'pressureSeed':'rhythmSeed';
        const peer=purpose==='pressure'?'rhythmSeed':'pressureSeed';
        const ns=catalog.namespacesByGroup[purpose];
        const control={purpose,requireSeed:true};
        const resolve=input=>p.derivePhase2SubSeedMap(input,ns,control);
        const first=resolve(parent);
        assert.deepEqual(first,resolve({...parent,[peer]:17,macroSeed:32,testSeed:31}));
        assert.deepEqual(first,resolve({worldSubSeedMap:parent}));
        assert.deepEqual(first,resolve({[field]:parent[field]}));
        assert.notDeepEqual(first,resolve({...parent,[field]:917}));
        assert.deepEqual(first,resolve(parent));
        assert.throws(()=>resolve({[peer]:1}),/Missing allowed/);
        for(const name of ns){
            const entry=p.resolvePhase2SubSeed(parent,name,control);
            assert.equal(entry.parentSeedResolution.sourceKey,field);
            assert.equal(entry.parentSeedResolution.seed,parent[field]);
            assert.equal(entry.productionUse,true);
            assert.equal(entry.seed,first[name]);
        }
        const a=p.createPhase2Rng(parent,control),b=p.createPhase2Rng(parent,control);
        for(let n=0;n<64;n++)assert.equal(a.next(),b.next());
        assert.equal(a.getDrawCount(),64);
        digest.push({purpose,parent:field,children:ns.length,sha:hash(first)});
    }
    assert.throws(()=>p.buildPhase2SubSeedNamespace('phase2.!'),/Invalid namespace/);
    return {root:catalog.rootNamespace,branches:catalog.layerRoots,descendants:names.length-7,digest};
}
function normalization(p){
    const inputs=[-1,0,0.125,0.5,0.75,1,2],expected=[0,0,0.125,0.5,0.75,1,1];
    const actual=inputs.map(v=>p.normalizePhase2ScalarWithProvenance(v,{provenance:{sourceId:'unit'}}));
    assert.deepEqual(actual.map(q=>q.normalizedValue),expected);
    for(const [j,{provenance:x}] of actual.entries()){
        assert.equal(x.sourceValue,inputs[j]);
        assert.equal(x.provenance.sourceId,'unit');
        assert.equal(x.smoothingApplied,false);
    }
    const series=p.normalizePhase2ScalarSeries([4,8,2,6]);
    assert.deepEqual(series.normalizedValues,[0.333333,1,0,0.666667]);
    return {inputs,expected,ordered:series.normalizedValues};
}
function boundary(p){
    const primary=['reliefRegions','climateBands','riverBasins','seaRegions','mountainSystems','volcanicZones'];
    const secondary=['chokepoints','macroRoutes','isolatedZones','archipelagoRegions','strategicRegions','continents'];
    const support=['coastalOpportunityMap'];
    assert.deepEqual(p.getPhase2PrimaryCarrierRecordTypes(),primary);
    assert.deepEqual(p.getPhase2SecondaryContextRecordTypes(),secondary);
    assert.deepEqual(p.getPhase2NonProfileSupportCollectionKeys(),support);
    assert.deepEqual([...p.getPhase2RequiredMacroRootRecordKeys()].sort(),[...primary,...secondary,...support].sort());
    const collapse=['routeCascadeCandidates','specialistLossSensitiveRegions','peripheryLossCandidates',
        'archipelagoCollapseSensitivity'];
    const contextual=['fragilePeripheries','routeBelts','chokeBelts'];
    const forbidden=['colonizationHints','strategicHintsForPolitics','archipelagoRoleSeeds','validationSummary'];
    const c=p.getPhase2FilteredHandoffIntakeContract();
    assert.deepEqual(c.allowedPaths.map(v=>v.path),[...collapse.map(k=>'collapsePressureSeeds.'+k),
        ...contextual.map(k=>'summaryForHistoryPhase.'+k)]);
    assert.deepEqual(c.forbiddenSections.map(v=>v.path),forbidden);
    const input={summaryForHistoryPhase:{routeBelts:['corridor']}};
    const original=p.createFilteredPhase2HandoffIntake(input).filteredHandoff;
    const checks=[];
    for(const k of forbidden){
        const tested=p.createFilteredPhase2HandoffIntake({...input,[k]:{fake:'forbidden-test-only'}}).filteredHandoff;
        assert.deepEqual(tested.allowedSections,original.allowedSections);
        assert.equal(tested.intakeMeta.promotedToRootTruth,false);
        assert(tested.intakeMeta.blockedPaths.includes(k));
        assert(!JSON.stringify(tested).includes('forbidden-test-only'));
        checks.push(k);
    }
    return {primary,secondary,support,collapse,contextual,excluded:checks};
}
function check(){
    const p=registered();
    const x=p.runPhase2TestHarness();
    assert.equal(x.overallStatus,'pass');
    for(const [suite,total] of [[x.smokeSuite,4],[x.regressionSuite,6]]){
        assert.deepEqual(suite.summary,{total,passed:total,failed:0,status:'pass'});
        assert.equal(suite.tests.length,total);
        assert(suite.tests.every(v=>v.passed));
    }
    assert.deepEqual(x.regressionSuite.tests.map(k=>k.testId),[
        'anti_scalar_collapse','anti_recovery_loss','anti_pressure_rhythm_collapse',
        'anti_climate_duplication','anti_handoff_leakage','anti_record_binding_loss']);
    const {representativeSeeds:cases,snapshots}=x.representativeSnapshots;
    assert.deepEqual(cases.map(s=>s.testSeed),[20101,20102,20103,20104,20105,20106]);
    assert.deepEqual(snapshots.recordProfiles.map(s=>s.seedContext.seed),cases.map(s=>s.testSeed));
    assert.equal(snapshots.recordProfileCollection.seedContext.seed,20100);
    assert.deepEqual(snapshots.pressureFields.map(s=>s.seedContext.seed),[20104,20103]);
    const all=[...snapshots.recordProfiles,...snapshots.pressureFields,snapshots.recordProfileCollection];
    for(const s of all){
        assert(s.supportOnly&&!s.canonicalGameplayTruth);
        assert.equal(s.seedContext.sourceKind,s===snapshots.recordProfileCollection?'fixtureSet':'testSeed');
    }
    return {scope:'synthetic support only',smoke:x.smokeSuite.tests,regression:x.regressionSuite.tests,
        cases,snapshots:hash(snapshots),readiness:hash(x.readinessNote),boundary:boundary(p),
        normalization:normalization(p),seeds:seeds(p)};
}
if(require.main===module){
    const first=check();
    assert.deepEqual(first,check());
    console.log(JSON.stringify(first,null,1));
}
module.exports={check};
