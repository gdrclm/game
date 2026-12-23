'use strict';
// A separate copy of the interpreter is used *only* for directional probes.
// All record validation and engine execution runs in the unmodified public instance.
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
const core=require('./core.cjs');
const names=require('./bands4.cjs');
const {owner}=require('./private-owner.cjs').session();
const {inferClimateSignals:climate,inferHydrologySignals:hydro}=owner(
    'phase2/pressure/index.js','inferClimateSignals,inferHydrologySignals');
const {inferSeasonalitySignals:rhythm,inferStormCadenceSignals:storm}=owner(
    'phase2/rhythm/index.js','inferSeasonalitySignals,inferStormCadenceSignals');
const {summarizeSpineOrientation:orientation}=owner('macro/tectonic-skeleton-generator.js','summarizeSpineOrientation');
const sys=core.load();
const {worldgenMacro:m,worldgenPhase2:p}=sys;
const kinds={plates:'Plate',continents:'Continent',climateBands:'ClimateBand',
    mountainSystems:'MountainSystem',volcanicZones:'VolcanicZone',riverBasins:'RiverBasin',
    seaRegions:'SeaRegion',reliefRegions:'ReliefRegion',archipelagoRegions:'ArchipelagoRegion',
    macroRoutes:'MacroRoute',strategicRegions:'StrategicRegion',chokepoints:'Chokepoint'};

function shape(k,row){
    const test=m['validate'+kinds[k]+'Record'];
    assert.equal(typeof test,'function');
    return test(row);
}
function report(groups){
    const result={};
    for (const [k,v] of Object.entries(kinds)) {
        const rows=groups[k];
        const issues=rows.map(row=>shape(k,row)).filter(t=>!t.isValid);
        result[k]={rows:rows.length,rejected:issues.length,errors:issues[0]?.errors.slice(0,5)||[]};
    }
    return result;
}
function index(keys,key){
    const src=Object.fromEntries(keys.map(row=>[row[key],row]));
    assert.equal(Object.keys(src).length,keys.length);
    return src;
}
function references(r){
    const check={plateIds:index(r.plates,'plateId'),seaRegionIds:index(r.seaRegions,'seaRegionId'),
        climateBandIds:index(r.climateBands,'climateBandId'),continentIds:index(r.continents,'continentId'),
        reliefRegionIds:index(r.reliefRegions,'reliefRegionId'),mountainSystemIds:index(r.mountainSystems,'mountainSystemId')};
    const alt={sourceMountainSystemIds:'mountainSystemIds',terminalSeaRegionIds:'seaRegionIds',
        adjacentSeaRegionIds:'seaRegionIds'};
    let n=0;
    for(const k of Object.keys(kinds))for(const row of r[k])for(const [field,values] of Object.entries(row)){
        const key=alt[field]||field;
        if(!Object.hasOwn(check,key))continue;
        assert.equal(new Set(values).size,values.length);
        for(const v of values){
            if(!Object.hasOwn(check[key],v))throw Error('unresolved '+field);
            n++;
        }
    }
    return n;
}
function summarize(rows,k){
    const v=rows.map(r=>r[k]);
    assert(v.length&&v.every(Number.isFinite));
    return {n:v.length,min:Math.min(...v),max:Math.max(...v),mean:v.reduce((a,b)=>a+b)/v.length};
}
function climateAssay(groups,facts,source) {
    const {climateBands:bands}=groups;
    const positions=new Map(facts.map(v=>[v.id,v]));
    assert.equal(source,names.source);
    assert.equal(positions.size,bands.length);
    const out=[];
    const changes={moisture:0,dry:0,season:0,temperature:0,localDeficitUnsupported:0,
        stormUnknown:0,distinctType:0,subhumid:0,ambiguousStable:0,area:0};
    const use=row=>{
        assert(shape('climateBands',row).isValid);
        const {coldSignal,heatSignal,humiditySignal,drynessSignal,climateExposureSignal}=climate(row);
        const {seasonalityStrength,annualSwingStrength,environmentalCycleClarity}=rhythm(row);
        const values={coldSignal,heatSignal,humiditySignal,drynessSignal,climateExposureSignal,
            seasonalityStrength,annualSwingStrength,environmentalCycleClarity};
        assert(Object.values(values).every(v=>Number.isFinite(v)&&v>=0&&v<=1));
        return values;
    };
    for(const band of bands) {
        const f=positions.get(band.climateBandId);
        assert.equal(f.source.types[0],band.bandType);
        assert(f.samples>0&&f.seasonalKgM2.length===4&&f.stormScore===null);
        const q=use(band);
        // No assumed storm category. All possible names have to agree.
        for(const name of f.source.types.slice(1))assert.deepEqual(use({...band,bandType:name}),q);
        changes.area+=f.samples;
        changes.distinctType+=Number(f.source.types.length>=2);
        changes.ambiguousStable+=Number(f.source.types.length>2);
        changes.subhumid+=Number(band.bandType.includes('subhumid'));
        const off={...band,humidityBias:0};
        const d=use(off);
        const hot=use({...band,temperatureBias:1});
        const zero=use({...band,seasonalityBias:0});
        changes.moisture+=Number(q.humiditySignal!==d.humiditySignal);
        changes.dry+=Number(q.drynessSignal!==d.drynessSignal);
        changes.temperature+=Number(q.heatSignal!==hot.heatSignal);
        changes.season+=Number(zero.seasonalityStrength!==q.seasonalityStrength);
        assert.equal(q.drynessSignal,zero.drynessSignal);
        assert.equal(q.humiditySignal,zero.humiditySignal);
        assert.equal(q.coldSignal,d.coldSignal);
        if(f.liquidDeficit.known){
            // Extra numeric observations are not automatically loaded by the current interpreter.
            assert.deepEqual(use({...band,liquidDeficit:1-f.liquidDeficit.mean}),q);
            changes.localDeficitUnsupported++;
        }
        assert.deepEqual(use(band),q);
        changes.stormUnknown++;
        out.push({id:f.id,...q});
    }
    assert.equal(changes.area,32768);
    assert(changes.dry&&changes.moisture&&changes.season&&changes.temperature);
    for(const k of ['bandType','temperatureBias','humidityBias','seasonalityBias']) {
        const v=structuredClone(bands[0]);
        delete v[k];
        assert(!shape('climateBands',v).isValid);
        assert.throws(()=>use(v));
    }
    // A band name held fixed isolates the direct numeric input. Test the
    // separate discontinuity at the actual bucket edge with the owner as-is.
    function transition(h){
        const d=names.get(.5,h,.5,false,.5);
        const t={...bands[0],temperatureBias:.5,humidityBias:h,seasonalityBias:.5,bandType:d.types[0]};
        return {name:t.bandType,h,...use(t)};
    }
    const edge=[.16,.34,.52,.72].map(q=>[transition(q-1e-8),transition(q)]);
    return {summary:Object.fromEntries(Object.keys(out[0]).slice(1).map(k=>[k,summarize(out,k)])),
            changes,source,edge,hash:core.hash(out),profiles:out};
}
function hydrologyAssay(g,facts){
    const maps=index(g.mountainSystems,'mountainSystemId'),seas=index(g.seaRegions,'seaRegionId');
    const observations=index(facts,'id');
    const rows=[];
    let branches=0,alt=0,clipped=0,unsupported=0;
    for(const row of g.riverBasins) {
        const y=observations[row.riverBasinId];
        assert(y&&y.size>0);
        if(row.basinContinuity===null){
            assert.equal(y.method,'curvature');
            assert(!shape('riverBasins',row).isValid);
            clipped++;
            continue;
        }
        assert(shape('riverBasins',row).isValid);
        const values=hydro(row,maps,seas);
        assert.equal(values.linkedMountainSystemCount,row.sourceMountainSystemIds.length);
        assert.equal(values.linkedTerminalSeaCount,row.terminalSeaRegionIds.length);
        const flat=hydro({...row,sourceMountainSystemIds:[]},maps,seas);
        const cut=hydro({...row,basinContinuity:0},maps,seas);
        if(flat.waterReliabilityInverse!==values.waterReliabilityInverse)branches++;
        if(cut.waterReliabilityInverse!==values.waterReliabilityInverse)alt++;
        if(y.activeStreams) {
            assert.deepEqual(hydro({...row,terminalKg:0,duty:0,reachable:0},maps,seas),values);
            unsupported++;
        }
        assert.deepEqual(hydro(row,maps,seas),values);
        rows.push({id:y.id,...values});
    }
    assert(rows.length&&alt>0);
    return {observed:g.riverBasins.length,clipped,branches,continuityChanged:alt,observationsUnread:unsupported,
        inverse:summarize(rows,'waterReliabilityInverse'),pressure:summarize(rows,'waterStress'),
        hash:core.hash(rows),profiles:rows};
}
function admissibleStorm(row,sea,witness) {
    if(!witness||!Object.hasOwn(witness,'physicalTimeline')||!witness.physicalTimeline||
       row.seaRegionIds.some(k=>!sea[k]||!Number.isFinite(sea[k].stormPressure)||!Number.isFinite(sea[k].navigability)))
        throw new Error('incomplete mechanical exposure');
    return storm(row,sea);
}
function gate(candidate,streams) {
    const r=m.validateMacroGeographyPackage(candidate,{requireSemanticCompleteness:true});
    const v=p.validatePhase2MacroGeographyPackageIntake({macroGeographyPackage:candidate});
    const input={macroGeographyPackage:candidate,pressureSeed:streams.pressureSeed,rhythmSeed:streams.rhythmSeed};
    let first=null;
    try{p.createPhase2Engine().run(input);}catch(e){first={name:e.name,message:e.message.slice(0,950)};}
    const issue=Object.create(null);
    for(const entry of v.issues) {
        const code=entry.code||entry.message;
        issue[code]=(issue[code]||0)+1;
    }
    // Negative only. Never hand off a partial package by supplying a made-up validation report.
    assert(!r.isValid&&!v.isValid&&first?.message);
    return {valid:r.isValid,macroErrors:r.errors.length,examples:r.errors.slice(0,8),
        intake:v.isValid,issues:issue,first,export:false,import:false,handoff:null};
}
function apply(raw,digest) {
    if(createHash('sha256').update(raw).digest('hex')!==digest)throw Error('foreign physical packet');
    const data=JSON.parse(raw);
    const {seed,version,identity,streams,groups,axes,bands,water,classification}=data;
    assert.equal(version,core.version);
    assert.equal(identity.length,64);
    assert.deepEqual(streams,core.input(sys,seed).streams);
    assert.equal(groups.macroSeed,streams.macroGeographySeed);
    for (const r of groups.mountainSystems) {
        const [x,y]=axes[r.mountainSystemId].direction;
        r.spineOrientation=orientation({x,y});
    }
    const missing=structuredClone(groups.climateBands[0]);
    missing.reliefRegionIds=['absent'];
    assert.throws(()=>references({...groups,climateBands:[missing]}),/unresolved/);
    const linked=references(groups);
    const records=report(groups);
    const sky=climateAssay(groups,bands,classification);
    const rivers=hydrologyAssay(groups,water);
    const seas=index(groups.seaRegions,'seaRegionId');
    const marine=groups.climateBands.find(r=>r.seaRegionIds.length);
    assert(marine);
    assert.throws(()=>admissibleStorm(marine,seas,null),/incomplete/);
    assert.throws(()=>admissibleStorm(marine,seas,{physicalTimeline:identity}),/incomplete/);
    const strict=gate(groups,streams);
    const summary={identity,seed,version,linked,records,sky,rivers,
        storm:{score:null,thresholds:[.16,.14],missing:'physical storm cadence and sea interpretation'},
        strict,source:digest};
    const profiles={climate:sky.profiles,water:rivers.profiles};
    delete sky.profiles;
    delete rivers.profiles;
    return {summary,profiles,groups};
}
const bytes=readFileSync(0);
assert.throws(()=>apply(bytes.subarray(1),process.argv[2]),/foreign physical/);
process.stdout.write(JSON.stringify(apply(bytes,process.argv[2])));
