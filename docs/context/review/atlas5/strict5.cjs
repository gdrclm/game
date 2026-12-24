'use strict';
// Measurements, public field interpreters and full admission are independent assertions.
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
const core=require('../atlas4/core.cjs');
const {owner}=require('../atlas4/private-owner.cjs').session();
const {names,createMeasuredOwner}=require('./water5.cjs');
const {summarizeSpineOrientation:orientation}=owner('macro/tectonic-skeleton-generator.js','summarizeSpineOrientation');
const policy=owner('phase2/pressure/index.js','HYDROLOGY_BURDEN_CONTRAST_POLICY,applyThresholdContrast,roundValue');
const measured=createMeasuredOwner(policy);
const {inferClimateSignals:infer}=owner('phase2/pressure/index.js','inferClimateSignals');
const sys=core.load();
const {worldgenMacro:m,worldgenPhase2:p}=sys;
const kinds={plates:'Plate',continents:'Continent',climateBands:'ClimateBand',
    mountainSystems:'MountainSystem',volcanicZones:'VolcanicZone',riverBasins:'RiverBasin',
    seaRegions:'SeaRegion',reliefRegions:'ReliefRegion',archipelagoRegions:'ArchipelagoRegion',
    macroRoutes:'MacroRoute',strategicRegions:'StrategicRegion',chokepoints:'Chokepoint'};

function index(rows,key){
    const map=new Map();
    for(const row of rows){
        const id=row[key];
        if(!id||typeof id!=='string'||map.has(id))throw Error('invalid or duplicate '+key);
        map.set(id,row);
    }
    return map;
}
function references(g){
    const types={};
    for(const [k,name] of Object.entries(kinds)){
        const key=name[0].toLowerCase()+name.slice(1)+'Id';
        types[key+'s']=index(g[k],key);
    }
    const aliases={sourceMountainSystemIds:'mountainSystemIds',terminalSeaRegionIds:'seaRegionIds',
        adjacentSeaRegionIds:'seaRegionIds',adjacentRegions:'seaRegionIds'};
    let n=0;
    for(const k of Object.keys(kinds))for(const row of g[k])for(const [field,values] of Object.entries(row)){
        if(field.startsWith('primary')&&field.endsWith('Id')){
            const list=field[7].toLowerCase()+field.slice(8)+'s';
            if(!Array.isArray(row[list])||!row[list].includes(values))throw Error('detached '+field);
        }
        const key=aliases[field]||field;
        if(!Object.hasOwn(types,key))continue;
        if(!Array.isArray(values)||new Set(values).size!==values.length)throw Error('invalid '+field);
        for(const v of values){
            if(!types[key].has(v))throw Error('unknown '+field);
            n++;
        }
    }
    return n;
}
function report(groups){
    const result={};
    for(const [k,v] of Object.entries(kinds)){
        const tests=groups[k].map(row=>m['validate'+v+'Record'](row));
        const failed=tests.filter(t=>!t.isValid);
        result[k]={rows:tests.length,rejected:failed.length,errors:failed[0]?.errors.slice(0,5)||[]};
    }
    return result;
}
function gate(candidate,streams){
    const macro=m.validateMacroGeographyPackage(candidate,{requireSemanticCompleteness:true});
    const v=p.validatePhase2MacroGeographyPackageIntake({macroGeographyPackage:candidate});
    let failure=null;
    try{
        p.createPhase2Engine().run({macroGeographyPackage:candidate,
            pressureSeed:streams.pressureSeed,rhythmSeed:streams.rhythmSeed});
    }catch(error){failure={name:error.name,message:error.message.slice(0,820)};}
    assert(!macro.isValid&&!v.isValid&&failure?.message);
    const byCode=Object.create(null);
    for(const r of v.issues)byCode[r.code]=(byCode[r.code]||0)+1;
    return {macro:macro.isValid,macroErrors:macro.errors.length,examples:macro.errors.slice(0,6),
        intake:v.isValid,issues:v.issues.length,byCode,first:v.issues[0],failure,
        export:false,import:false,handoff:null};
}
function pass(g,streams,water){
    const {climateBands,mountainSystems,riverBasins,seaRegions}=g;
    const c=p.createClimateBurdenInterpreter({deterministicSeed:streams.pressureSeed});
    const y=p.createSeasonalityInterpreter({deterministicSeed:streams.rhythmSeed});
    const h=p.createHydrologyStressGenerator({deterministicSeed:streams.pressureSeed});
    const run=(o,physical)=>o.run({inputBundle:{recordCollections:{physical}}}).domain;
    const raw=run(h,{mountainSystems,riverBasins,seaRegions});
    const extended=riverBasins.map(row=>({...row,...water.get(row.riverBasinId)}));
    // The full observed water vector is physically linked and present at the basin.
    assert.deepEqual(run(h,{mountainSystems,riverBasins:extended,seaRegions}),raw);
    assert.deepEqual(run(h,{mountainSystems,riverBasins,seaRegions}),raw);
    assert.throws(()=>run(h,{mountainSystems,riverBasins}));
    assert.throws(()=>run(c,{}));
    assert.throws(()=>run(y,{}));
    function outputs(rows,key,fields,domains){
        const profiles=new Map(rows.map(v=>[v[key],{id:v[key]}]));
        const proofs={};
        for(const domain of domains)for(const [k,f] of Object.entries(domain)){
            const lines=f.perBandScores||f.perBasinScores;
            assert.equal(lines.length,rows.length);
            for(const line of lines){
                const row=profiles.get(line.recordId);
                assert(row&&fields.includes(line.signalKey)&&!Object.hasOwn(row,line.signalKey));
                assert(Number.isFinite(line.value)&&line.value>=0&&line.value<=1);
                row[line.signalKey]=line.value;
            }
            proofs[k]=core.hash(lines);
        }
        for(const r of profiles.values())assert(fields.every(k=>Object.hasOwn(r,k)));
        return {profiles,proofs};
    }
    return {
        heat:fields=>outputs(climateBands,'climateBandId',fields,[run(c,{climateBands}),run(y,{climateBands})]),
        water:outputs(riverBasins,'riverBasinId',names,[raw])};
}

function interpret(data,input){
    const {seed,physical,version,streams,groups,axes,certificate,fields}=data;
    assert.equal(version,'worldgen-v1-06a2m-atlas-5');
    assert.equal(data.revision,'atlas5-water-source-1');
    assert.equal(version,groups.version);
    assert.equal(physical,certificate.origin);
    assert.equal(seed,certificate.seed);
    assert.equal(Object.keys(streams).length,14);
    assert.deepEqual(streams,core.input(sys,seed).streams);
    assert.equal(groups.macroSeed,streams.macroGeographySeed);
    assert.equal(data.coverage,groups.worldBounds.width*groups.worldBounds.height);
    for(const k of [physical,data.coordinates,data.local,certificate.ledger,certificate.access,
        certificate.survey,certificate.times,certificate.alternative])assert.match(k,/^[0-9a-f]{64}$/);
    for(const r of groups.mountainSystems){
        const [x,y]=axes[r.mountainSystemId].direction;
        assert([x,y].every(Number.isFinite));
        r.spineOrientation=orientation({x,y});
    }
    const refs=references(groups);
    const counts=report(groups);
    for(const k of ['climateBands','riverBasins','mountainSystems','reliefRegions'])
        assert.equal(counts[k].rejected,0,k);
    const observations=index(data.water,'id');
    const regions=index(data.regions,'id');
    assert.equal(observations.size,groups.riverBasins.length);
    assert.equal(regions.size,groups.climateBands.length);
    const measuredWater=groups.riverBasins.map(b=>measured(observations.get(b.riverBasinId),b));
    const proc=pass(groups,streams,observations);
    const climate=proc.heat(fields.filter(k=>k!=='drynessSignal'));
    // Dryness is internal to environmental exposure and is never a separate public result.
    for(const band of groups.climateBands){
        const row=climate.profiles.get(band.climateBandId);
        const metrics=infer(band);
        assert(!Object.hasOwn(row,'drynessSignal'));
        for(const k of ['coldSignal','heatSignal','humiditySignal','climateExposureSignal'])
            assert.equal(row[k],metrics[k]);
        row.drynessSignal=metrics.drynessSignal;
    }
    const diff={};
    const profiles={climate:Array.from(climate.profiles.values()),water:Array.from(proc.water.profiles.values()),measuredWater};
    for(const key of names){
        const good=measuredWater.filter(q=>q.observed[key]!==null);
        const changed=good.filter(q=>q.observed[key]!==proc.water.profiles.get(q.id)[key]);
        const cells=r=>r.reduce((n,q)=>n+observations.get(q.id).cells,0);
        diff[key]={observed:good.length,unresolved:observations.size-good.length,positive:good.filter(
            q=>q.observed[key]>0).length,changed:changed.length,definedCells:cells(good),changedCells:cells(changed)};
    }
    const change={};
    for(const [j,key] of fields.entries()){
        let sum=0,area=0,peak=0;
        for(const [id,row] of climate.profiles){
            const r=regions.get(id);
            assert(r&&Number.isInteger(r.count)&&r.count>0&&r.mean.length===fields.length);
            const q=r.mean[j];
            assert(Number.isFinite(q)&&q>=0&&q<=1);
            const v=Math.abs(row[key]-q);
            sum+=v*r.count;
            area+=r.count;
            peak=Math.max(peak,v);
        }
        assert.equal(area,data.coverage);
        change[key]={meanAbs:sum/area,peak,internal:key==='drynessSignal'};
    }
    const receipt={seed,input,physical,version,refs,counts,gate:gate(groups,streams),
        publicFields:{...climate.proofs,...proc.water.proofs},climate:change,
        water:{records:observations.size,fields:diff,sourceFieldsIgnored:true,
            policy:policy.HYDROLOGY_BURDEN_CONTRAST_POLICY,observations:core.hash(data.water)},
        local:data.local,coordinates:data.coordinates,groups:core.hash(groups),profiles:core.hash(profiles)};
    return {report:receipt,groups,profiles};
}

function check(raw,digest){
    if(createHash('sha256').update(raw).digest('hex')!==digest)throw Error('foreign physical packet');
    return JSON.parse(raw);
}
if(require.main===module){
    const bytes=readFileSync(process.argv[2]);
    const digest=process.argv[3];
    assert.throws(()=>check(bytes.subarray(1),digest),/foreign physical/);
    const data=check(bytes,digest);
    process.stdout.write(JSON.stringify(interpret(data,digest)));
}
module.exports={interpret,check,references,index,report,gate};
