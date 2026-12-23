'use strict';
// Supply only each public owner's actual inputs. No artificial success flag on the root package.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const core=require('./core.cjs');
const {session}=require('./private-owner.cjs');
const {owner}=session();
const {inferStormCadenceSignals:storm}=owner('phase2/rhythm/index.js','inferStormCadenceSignals');
const {inferClimateSignals:atmosphere}=owner('phase2/pressure/index.js','inferClimateSignals');
const {worldgenPhase2:p,worldgenMacro:m}=core.load();
const cwd=process.argv[2];
const read=file=>JSON.parse(fs.readFileSync(path.join(cwd,file),'utf8'));
const input=physical=>({inputBundle:{recordCollections:{physical}}});
function compare(field,refs,total) {
    const scores=field.perBandScores||field.perBasinScores;
    assert.equal(scores.length,total);
    const ids=new Set();
    for(const entry of scores){
        assert(!ids.has(entry.recordId));
        ids.add(entry.recordId);
        assert.equal(entry.value,refs.get(entry.recordId)[entry.signalKey]);
        assert(Number.isFinite(entry.value));
    }
    return {rows:total,signature:core.hash(scores),owner:field.ownership};
}
function active(s){
    const pre='assay/'+s+'-';
    const {groups:r,profiles}=read(pre+'projected.json');
    const {streams,identity,seed}=read(pre+'input.json');
    const proof=read(pre+'report.json').interpreted;
    assert.equal(s,seed);
    assert.equal(proof.identity,identity);
    assert.equal(proof.sky.hash,core.hash(profiles.climate));
    assert.equal(proof.rivers.hash,core.hash(profiles.water));
    assert(r.climateBands.every(b=>m.validateClimateBandRecord(b).isValid));
    assert(r.riverBasins.every(b=>m.validateRiverBasinRecord(b).isValid));
    const {climateBands,mountainSystems,riverBasins,seaRegions}=r;
    const c=p.createClimateBurdenInterpreter({deterministicSeed:streams.pressureSeed});
    const y=p.createSeasonalityInterpreter({deterministicSeed:streams.rhythmSeed});
    const h=p.createHydrologyStressGenerator({deterministicSeed:streams.pressureSeed});
    const f=input({climateBands});
    const g=input({mountainSystems,riverBasins,seaRegions});
    const raw=[c.run(f),y.run(f),h.run(g)];
    const ref=profiles.climate;
    const surface=new Map(ref.map(v=>[v.id,v]));
    const hydro=new Map(profiles.water.map(v=>[v.id,v]));
    const records=Object.create(null);
    for(const [k,q] of raw.entries()){
        for(const [key,v] of Object.entries(q.domain))
            records[key]=compare(v,k===2?hydro:surface,k===2?riverBasins.length:climateBands.length);
    }
    assert.throws(()=>c.run(input({})));
    assert.throws(()=>h.run(input({mountainSystems,riverBasins})));
    assert.throws(()=>y.run(input({})));
    assert(!p.validatePhase2MacroGeographyPackageIntake({macroGeographyPackage:r}).isValid);
    const clone=structuredClone(r);
    const [first,second]=clone.climateBands;
    assert.notEqual(first.climateBandId,second.climateBandId);
    first.primaryReliefRegionId='orphan';
    first.reliefRegionIds=['orphan'];
    function issues(candidate) {
        try {
            m.assertFoundationRecordReferences(candidate);
            return [];
        } catch(e) {
            assert(Array.isArray(e.issues));
            return e.issues;
        }
    }
    const before=issues(r);
    const added=issues(clone).filter(v=>!before.includes(v));
    assert(!before.some(v=>v.includes('does not resolve')||v.includes('missing or repeated')));
    assert.deepEqual(added.sort(),['primaryReliefRegionId','reliefRegionIds'].map(field=>
        'climateBands.'+first.climateBandId+'.'+field+' does not resolve: orphan').sort());
    assert.deepEqual(issues(r),before);
    // Reference checks alone do not authenticate a physically meaningful component.
    const edge=proof.sky.edge;
    assert(edge[0][1].drynessSignal>edge[0][0].drynessSignal);
    assert(edge[3][1].humiditySignal<edge[3][0].humiditySignal);
    const reversing={drierWhenWetter:0,humidityLost:0,sameNumbersDifferentNames:0};
    for(const b of climateBands){
        const {bandType:k}=b;
        const clean=k.replace(/^(wet|subhumid|humid|arid|dry)_/,'');
        const q=atmosphere(b),v=atmosphere({...b,bandType:clean});
        if(q.humiditySignal!==v.humiditySignal||q.drynessSignal!==v.drynessSignal)reversing.sameNumbersDifferentNames++;
        if(k.startsWith('wet_')&&q.humiditySignal<atmosphere({...b,bandType:k.replace(/^wet_/,'humid_')}).humiditySignal)
            reversing.humidityLost++;
        if(k.startsWith('arid_')&&q.drynessSignal<atmosphere({...b,bandType:k.replace(/^arid_/,'dry_')}).drynessSignal)
            reversing.drierWhenWetter++;
    }
    assert.equal(core.hash([c.run(f),y.run(f),h.run(g)]),core.hash(raw));
    return {seed,identity,records,reversing,publicReplay:true,negative:4,
        links:{brokenBefore:0,unrelatedIssues:before.length,brokenAfter:added.length,restored:true}};
}
function baseline() {
    const stem='control/causal-2027808484';
    const base=read(stem+'.wire');
    assert.equal(core.hash(base),read(stem+'.json').hash);
    const g=base.phase1.macroGeographyPackage;
    const {rhythmSeed}=base.phase0.outputs.phase0Bundle.worldSubSeedMap;
    assert(g.seaRegions.every(k=>m.validateSeaRegionRecord(k).isValid));
    const sea=Object.fromEntries(g.seaRegions.map(r=>[r.seaRegionId,r]));
    const model=p.createStormCadenceInterpreter({deterministicSeed:rhythmSeed});
    const measured=model.run(input(g));
    const ref=new Map(g.climateBands.map(r=>[r.climateBandId,storm(r,sea)]));
    for(const f of Object.values(measured.domain))compare(f,ref,g.climateBands.length);
    let varying=0;
    for(const b of g.climateBands) {
        if(!b.seaRegionIds.length)continue;
        const before=ref.get(b.climateBandId);
        const off=structuredClone(sea);
        for(const id of b.seaRegionIds) {
            assert(off[id]);
            off[id].stormPressure=0;
        }
        const drop=storm(b,off);
        if(before.stormCadence!==drop.stormCadence||before.stormBurstClustering!==drop.stormBurstClustering)
            varying++;
        assert.deepEqual(storm(b,sea),before);
    }
    assert(varying);
    assert.throws(()=>model.run(input({climateBands:g.climateBands})));
    assert.deepEqual(model.run(input(g)),measured);
    return {source:core.hash(base),changed:varying,rows:ref.size,owner:core.hash(measured),negative:true,restored:true};
}
const n=m.getContinentMinimumSize(32768);
assert.equal(n,819);
process.stdout.write(JSON.stringify({referenceStorm:baseline(),minimumLand:n,roots:process.argv.slice(3).map(s=>active(Number(s)))},null,1)+'\n');
