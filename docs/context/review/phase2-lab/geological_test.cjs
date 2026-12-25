'use strict';
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const G=require('./geological.cjs');
const {gate,references,report}=require('../atlas5/strict5.cjs');
const prev=require('./evidence/water-physical.json');
const physical=require('./evidence/geophysical.json');

function cases(){
    const dry=G.signal(-1,0,1,1);
    const ocean=G.signal(-1,0,0,0);
    const mix=G.signal(-1,0,.25,.75);
    assert.deepEqual(G.signal(0,0,0,0),{compression:0,fracture:0,arc:0});
    assert(dry.compression===ocean.compression&&dry.fracture===ocean.fracture&&ocean.arc===ocean.compression);
    assert(dry.arc===0&&mix.arc===ocean.arc/2);
    const reversed=G.signal(1,0,0,0);
    const shear=G.signal(0,-1,0,0);
    assert(reversed.compression===0&&reversed.arc===0&&reversed.fracture===ocean.fracture);
    assert(shear.fracture>0&&shear.compression===0&&shear.arc===0);
    assert.deepEqual(G.signal(-1,.8,.2,.6),G.signal(-1,-.8,.6,.2));
    assert.deepEqual(G.signal(-.5,0,0,0),Object.fromEntries(Object.entries(ocean).map(([k,v])=>[k,v/2])));
    for(const a of [[3,0,1,0],[0,NaN,0,0],[-1,0,-1,0],[0,0,0,null]])assert.throws(()=>G.signal(...a));
}

function witness(q,out,seed){
    const src=physical.find(a=>a.seed===seed);
    const w=C.source(q,out,prev.find(t=>t.seed===seed));
    const blob=fs.readFileSync(join(out,seed+'-geology.json'));
    assert.equal(C.rawHash(blob),src.sha);
    const data=JSON.parse(blob);
    const value=G.project(data,w);
    const {plates,volcanicZones}=value;
    const groups={...w.groups,plates,volcanicZones};
    return {src,w,data,value,groups};
}

function corrupt(data,w){
    const checks=[
        a=>a.origin='wrong',a=>a.areaKeys='wrong',a=>a.seed++,a=>a.macro++,
        a=>a.drift.plates[0].liftM3+=a.drift.plates[0].supportM3,
        a=>a.drift.plates[0].drift=NaN,a=>a.drift.faces.push(a.drift.faces[0]),
        a=>a.drift.faces.shift(),a=>a.drift.faces[0][5]=-1,
        a=>a.drift.faces[0][7]=NaN,a=>a.drift.faces[0][8]=1.01,
        a=>a.zones[0].records.push(a.zones[0].records[0]),a=>a.zones[0].relief=[],
        a=>a.zones[0].records[0][4]*=.75,a=>a.zones[0].records[0][3]=0,
        a=>a.zones[0].records[0][2]=-1,a=>a.zones[0].records[0][1]=-1,
        a=>a.zones[0].kg*=2,a=>a.zones.pop(),a=>a.mantle.emplacedKg*=.95
    ];
    for(const mutate of checks){
        const bad=structuredClone(data);
        mutate(bad);
        assert.throws(()=>G.project(bad,w),assert.AssertionError,mutate.toString());
    }
    return checks.length;
}

function stats(rows,key){
    const values=rows.map(a=>a[key]);
    return [Math.min(...values),Math.max(...values),values.filter(x=>x>0).length];
}

function run(q,out,seed){
    const {src,w,data,value,groups}=witness(q,out,seed);
    const {plates,volcanicZones,overlaps}=value;
    const ref=references(groups);
    const tests=report(groups);
    assert(tests.plates.rejected===0&&tests.volcanicZones.rejected===0);
    for(const key of Object.keys(tests))if(!['plates','volcanicZones'].includes(key)){
        assert.deepEqual(groups[key],w.groups[key]);
    }
    const before=C.hash(value);
    const reorder=structuredClone(data);
    reorder.zones.reverse();
    reorder.zones.forEach(t=>t.records.reverse());
    reorder.drift.faces.reverse();
    const altered={...w,groups:{...w.groups,seaRegions:[],climateBands:[],riverBasins:[],macroRoutes:[],
        validationReport:{ok:false},strategicRegions:[],coastalOpportunityMap:null}};
    assert.deepEqual(G.project(reorder,altered),value);
    const mutated=physical.indexOf(src)<2?corrupt(data,w):0;
    assert.equal(C.hash(G.project(data,w)),before);
    const failed=gate(groups,w.streams);
    const mesh=w.support.mesh;
    const K=C.owner('phase2/pressure/index.js','buildVolcanicZoneIndexByReliefRegion');
    const lookup=K.buildVolcanicZoneIndexByReliefRegion(volcanicZones);
    const byId=new Map(groups.reliefRegions.map(v=>[v.reliefRegionId,0]));
    for(const k of mesh.rock)byId.set('relief_'+k,byId.get('relief_'+k)+1);
    const observed={};
    for(const a of overlaps){
        if(!observed[a.relief])observed[a.relief]={ids:[],sites:0,kg:0};
        const d=observed[a.relief];
        d.ids.push(a.zone);
        d.sites+=a.ids.length;
        d.kg+=a.kg;
    }
    let linked=0,sum=0;
    assert.deepEqual(Object.keys(observed).sort(),Object.keys(lookup).sort());
    for(const [k,item] of Object.entries(observed)){
        assert.deepEqual(item.ids,lookup[k].map(a=>a.volcanicZoneId));
        assert(item.sites>0&&item.sites<=byId.get(k));
        linked+=byId.get(k);
        sum+=item.sites;
        item.areaCells=byId.get(k);
        item.coverage=item.sites/item.areaCells;
        item.areaLoad=item.kg/(data.areaM2*item.areaCells*data.mantle.referenceKgM2);
        item.siteLoad=item.kg/(data.areaM2*item.sites*data.mantle.referenceKgM2);
        assert(G.close(item.areaLoad,item.coverage*item.siteLoad));
    }
    assert.equal(sum,src.active);
    const packet={source:src.sha,version:G.version,value,observed};
    fs.writeFileSync(join(out,seed+'-geo-records.json'),JSON.stringify(packet));
    console.error(seed,plates.length,volcanicZones.length,linked,sum,mutated);
    return {seed,origin:src.origin,source:src.sha,records:before,binding:C.hash(packet),refs:ref,
        contactSites:value.sites,contactFaces:src.contacts,fullPlateCount:plates.length,
        metrics:Object.fromEntries(['upliftBias','compressionBias','fractureBias','arcFormationBias'].map(k=>[k,stats(plates,k)])),
        activity:stats(volcanicZones,'activityBias'),exposed:sum,linked,parts:overlaps.length,
        reliefGroups:Object.keys(observed).length,unresolvedByWeather:groups.reliefRegions.filter(r=>r.adjacentSeaRegionIds.length>0).length,
        tests,mutated,reordered:true,downstreamIgnored:true,restored:true,
        strict:{byCode:failed.byCode,first:failed.first,macroErrors:failed.macroErrors,intake:failed.intake}};
}

if(require.main===module){
    const [q,out,...ids]=process.argv.slice(2);
    cases();
    const roots=ids.length?ids.map(Number):physical.map(v=>v.seed);
    console.log(JSON.stringify(roots.map(s=>run(q,out,s)),null,1));
}
module.exports={run,witness,cases};
