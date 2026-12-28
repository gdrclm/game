'use strict';
// A regional measurement may be checked without pretending its missing raster has been reconstructed.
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
assert.equal(hash(previous),require('./evidence/coverage-guard.json').current);
const scope={Game:{systems:{}}};
previous.forEach((s,i)=>compileFunction(s,['window'],{filename:files[i]})(scope));
const {worldgenPhase2:old,worldgenMacro:original}=scope.Game.systems;
const {worldgenPhase2:p,worldgenMacro:m}=core.load();
const {worldgenPhase2:standalone}=require('../../../../js/worldgen/foundation/node.cjs')
    .loadWorldGen({includeFixtureHarness:true});
const harness=standalone.runPhase2TestHarness();
assert.equal(harness.overallStatus,'pass');
const log={smoke:harness.smokeSuite.summary,regression:harness.regressionSuite.summary,
    before:hash(previous),current:hash(sources(resolve(__dirname,'../../../..'))),controls:[]};

function check(fixture){
    const tag=fixture.generationVersion.endsWith('legacy')?'legacy':'causal';
    const w=JSON.parse(fs.readFileSync(join(dir,tag+'-'+fixture.seed+'.wire')));
    assert.equal(hash(w),fixture.hash);
    const {pressureSeed,rhythmSeed}=w.phase0.outputs.phase0Bundle.worldSubSeedMap;
    const g=w.phase1.macroGeographyPackage;
    const b=p.createPhase2InputBundle(w.phase1);
    assert.deepEqual(b,old.createPhase2InputBundle(w.phase1));
    const {regionalIslandEnvironment:env}=b.rootSupport;
    const region=g.regionalArchipelago;
    assert.deepEqual(env,region.islandEnvironment);
    const stamp=hash(b);
    const probe=env.records.findIndex(q=>q.catchments.length>1&&q.physicalSetting?.transport?.landfallCellIndex!=null
        &&q.waterAccess.reachableCellCount&&q.waterDelivery.distance&&q.shelteredWaterAccess&&q.waterAccess.landCellCount>1);
    assert(probe>=0);
    const valid=p.validatePhase2InputBundle(b);
    assert(valid.isValid);
    const cases=[];
    const code='invalid_regional_island_environment';
    const alt=v=>({...b,rootSupport:{...b.rootSupport,regionalIslandEnvironment:v}});
    function test(name,mutate,{legacy=false,projectionOnly=false}={}){
        const e=structuredClone(env),row=e.records[probe];
        mutate(row,e);
        const invalid=alt(e);
        assert(old.validatePhase2InputBundle(invalid).isValid,name);
        const next=p.validatePhase2InputBundle(invalid);
        assert(!next.isValid&&next.issues.some(r=>r.code===code),name);
        assert.throws(()=>p.assertPhase2InputBundle(invalid),new RegExp(code));
        const source={...region,islandEnvironment:e};
        let verified=false;
        if(!projectionOnly){
            assert.equal(original.validateRegionalIslandEnvironment(source,g).length===0,legacy,name);
            assert(m.validateRegionalIslandEnvironment(source,g).length>0,name);
            verified=true;
        }
        cases.push({name,retainedRaster:verified,previouslyPassedSource:verified?legacy:null,
            previouslyPassedProjection:true,issue:next.issues.find(r=>r.code===code).message});
    }
    test('area',r=>{r.landCellCount=-1;});
    test('duplicate',(_,e)=>{e.records.push(e.records[0]);});
    test('no ID',r=>{r.islandId='';});
    test('climate range',r=>{r.climate.wetness=1.1;});
    test('climate row',r=>{r.climateBandCells.missing=1;});
    test('climate area',r=>{r.unmatchedClimateCells++;});
    test('water area',r=>{r.catchments[0].contributingCells++;});
    test('no catchment',r=>{r.catchments[0]=null;});
    test('duplicated outlet',r=>{r.catchments[1].outletCellIndex=r.catchments[0].outletCellIndex;});
    test('outlet below range',r=>{r.catchments[0].outletCellIndex=-1;});
    test('wrong receiver',r=>{r.catchments[0].receiver='open';});
    test('self receipt',r=>{const c=r.catchments[0];c.receiver='ocean';c.receivingCellIndex=c.outletCellIndex;});
    test('runoff changed',r=>{r.runoffPotential+=1;});
    test('retention lost',r=>{r.waterAccess.storageSpace+=.5;});
    test('dry season exceeds input',r=>{r.catchments[0].lowInputPotential=r.catchments[0].runoffPotential+1;});
    test('reach exceeds land',r=>{r.waterAccess.reachableCellCount=r.landCellCount+1;});
    test('allocation',r=>{r.waterAccess.allocatedSupplyPerArea=1e6;});
    test('shelter area',r=>{r.shelteredWaterAccess.landCellCount++;});
    test('barrier',r=>{r.physicalSetting.terrainShelter.meanUpwindBarrierSlope=-1;});
    test('climate maximum',r=>{r.physicalSetting.climateRange.temperature.max='1';},{legacy:true});
    test('link',r=>{r.physicalSetting.transport.seaLinkCount=-1;});
    test('landfall',r=>{r.physicalSetting.transport.landfallCellIndex=-1;});
    test('distance',r=>{r.physicalSetting.transport.meanDistanceToLandfall=null;});
    test('unbounded delivery',r=>{r.waterDelivery.distance.p90=r.waterDelivery.distance.max+1;});
    test('string delivery',r=>{const d=r.waterDelivery.distance;d.p90=String(d.p90);},{legacy:true});
    test('scale',(_,e)=>{e.cellAreaInMacroCells=.6;});
    test('units',(_,e)=>{e.runoffUnits='km';});
    test('delivery without scale',(_,e)=>{delete e.cellAreaInMacroCells;},{projectionOnly:true});
    const changed=structuredClone(env);
    changed.records[probe].landCellCount=-1;
    const bad={...g,regionalArchipelago:{...region,islandEnvironment:changed}};
    const intake=p.validatePhase2MacroGeographyPackageIntake(bad);
    assert(!intake.isValid&&intake.issues.some(r=>r.code===code));
    assert.throws(()=>p.createPhase2InputBundle(bad),new RegExp(code));
    // Positive boundary for information loss: an arbitrary replacement of a
    // valid-looking landing cannot be authenticated by a projection alone.
    const orphan=structuredClone(env);
    const h=orphan.records[probe].physicalSetting.transport;
    const prev=h.landfallCellIndex;
    h.landfallCellIndex=prev===0?1:0;
    assert(p.validatePhase2InputBundle(alt(orphan)).isValid);
    assert(m.validateRegionalIslandEnvironment({...region,islandEnvironment:orphan},g).length>0);
    assert(p.validatePhase2InputBundle(alt(undefined)).isValid);
    const limited=structuredClone(env);
    delete limited.cellAreaInMacroCells;
    for(const row of limited.records){
        for(const k of ['waterDelivery','shelteredWaterAccess','waterAccess','physicalSetting'])delete row[k];
    }
    assert(p.validatePhase2InputBundle(alt(limited)).isValid);
    const missing=[];
    for(const owner of ['validateProjectedIslandEnvironment','validateIslandPhysicalSummary',
                       'validateWaterDelivery','validateWaterAccessSubset','validRetentionToSurfaceWater']){
        const fn=m[owner];
        try{
            delete m[owner];
            const outcome=p.validatePhase2InputBundle(b);
            assert(!outcome.isValid&&outcome.issues.some(r=>r.code==='missing_coverage_validator'));
            missing.push(owner);
        }finally{m[owner]=fn;}
    }
    assert.equal(hash(b),stamp);
    assert.equal(hash(w),fixture.hash);
    const result=p.createPhase2Engine().run({...w.phase1,pressureSeed,rhythmSeed});
    const o=result.output;
    assert(result.stageResults.every(v=>v.status==='pass'));
    const families=p.getPhase2ValidationFamilyIds().map(id=>o.validationReport[id+'Checks']);
    assert(families.every(f=>f.status==='pass'&&f.checks.every(v=>v.status==='pass')));
    assert.equal(hash(o.exportResult.bundle),fixture.phases[2]);
    assert.deepEqual(o.phase2InputBundle,b);
    console.error(fixture.seed,env.records.length,cases.length,hash(o.exportResult.bundle));
    return {seed:fixture.seed,generationVersion:fixture.generationVersion,retained:fixture.hash,
        clean:hash(o.exportResult.bundle),bundle:hash(b),rawRequired:{old:prev,changed:h.landfallCellIndex},
        records:env.records.length,catchments:env.records.reduce((n,r)=>n+r.catchments.length,0),
        tested:env.records[probe].islandId,missing,stages:result.stageResults.length,
        families:families.length,checks:families.reduce((n,r)=>n+r.checks.length,0),
        projected:cases.length,root:cases.filter(r=>r.retainedRaster).length,cases};
}
for(const v of require('./evidence/strict-replay.json'))log.controls.push(check(v));
console.log(JSON.stringify(log,null,1));
