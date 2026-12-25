'use strict';
// Four real collections before the climate-dependent construction. No world admission here.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const G=require('./geological.cjs');
const {summarizeSpineOrientation:orient}=C.owner('macro/tectonic-skeleton-generator.js','summarizeSpineOrientation');

function records(raw,proof){
    const {observed,layers:groups,axes,mesh,kinship}=raw;
    assert.equal(kinship,proof.kinship);
    assert.equal(observed.origin,proof.origin);
    assert.equal(observed.seed,proof.seed);
    assert.equal(observed.areaKeys,proof.source);
    assert.equal(observed.paired,true);
    const n=mesh.rock.length;
    assert.equal(mesh.body.length,n);
    assert.equal(mesh.sea.length,n);
    for(let i=0;i<n;i++)assert([mesh.rock[i],mesh.body[i],mesh.sea[i]].every(k=>Number.isSafeInteger(k)&&k<n&&k>=-1)
        &&mesh.rock[i]>=0&&((mesh.body[i]>=0)!==(mesh.sea[i]>=0)));
    const w={support:{mesh,areaM2:observed.areaM2},groups,receipt:{coordinates:proof.source},
        certificate:{origin:proof.origin},seed:proof.seed};
    const projection=G.project(observed,w);
    const {plates,volcanicZones}=projection;
    const mountainSystems=groups.mountainSystems.map(t=>{
        const a=axes[t.mountainSystemId];
        const [x,y]=a.direction;
        assert.equal(t.spineOrientation,null);
        assert(Number.isFinite(x+y)&&Math.hypot(x,y)>0&&a.distanceKm>0&&a.totalKm>=a.distanceKm*(1-1e-12));
        assert(G.close(t.ridgeContinuity,a.distanceKm/a.totalKm));
        return {...t,spineOrientation:orient({x,y})};
    });
    const reliefRegions=groups.reliefRegions;
    const output={plates,volcanicZones,mountainSystems,reliefRegions};
    const ids={};
    for(const [key,name] of Object.entries({plates:'Plate',volcanicZones:'VolcanicZone',
            mountainSystems:'MountainSystem',reliefRegions:'ReliefRegion'})){
        const id=name[0].toLowerCase()+name.slice(1)+'Id';
        const rows=output[key];
        ids[id+'s']=rows.length?C.index(rows,id):new Map();
        for(const row of rows)assert(C.m['validate'+name+'Record'](row).isValid,key);
    }
    const sea=new Set(mesh.sea.filter(k=>k>=0).map(k=>'sea_'+k));
    const bodies=new Set(mesh.body.filter(k=>k>=0).map(k=>'body_'+k));
    for(const list of Object.values(output))for(const item of list){
        for(const field of Object.keys(ids))for(const ref of item[field]||[])assert(ids[field].has(ref));
        for(const ref of item.adjacentSeaRegionIds||[])assert(sea.has(ref));
        for(const ref of item.continentIds||[])assert(bodies.has(ref));
    }
    for(const r of mesh.rock)assert(ids.reliefRegionIds.has('relief_'+r));
    return {output,projection};
}

function fromBlob(blob,proof){
    assert.equal(C.rawHash(blob),proof.sha);
    return records(JSON.parse(blob),proof);
}

function run(out,proof){
    const {seed}=proof;
    const blob=fs.readFileSync(join(out,seed+'-ground.json'));
    const a=fromBlob(blob,proof);
    assert.throws(()=>fromBlob(blob.subarray(0,-1),proof));
    const rejected=[
        v=>v.observed.paired=false,v=>v.kinship='wrong',v=>v.observed.drift.faces[0].pop(),
        v=>v.observed.drift.faces[0][10]=.123456789,v=>v.observed.zones[0].records[0][4]=0,
        v=>v.layers.reliefRegions[0].plateIds=['plate_bad'],
        v=>v.layers.mountainSystems[0].reliefRegionIds=['relief_bad']
    ];
    for(const change of rejected){
        const bad=JSON.parse(blob);
        change(bad);
        assert.throws(()=>records(bad,proof),assert.AssertionError);
    }
    const restored=fromBlob(blob,proof);
    assert.deepEqual(restored,a);
    const {output:g}=a;
    const zones=new Set(g.volcanicZones.map(t=>t.volcanicZoneId));
    assert.equal(zones.size,proof.measured.zones);
    assert.equal(g.mountainSystems.length,proof.measured.mountains);
    const parts=a.projection.overlaps;
    const sites=new Set(parts.flatMap(t=>t.ids));
    assert.equal(sites.size,proof.measured.sites);
    const result={version:'ground-collections-2',source:proof.sha,seed,origin:proof.origin,kinship:proof.kinship,
        records:g,measurement:a.projection};
    const hash=C.hash(result);
    fs.writeFileSync(join(out,seed+'-ground-records.json'),JSON.stringify(result));
    console.error(seed,hash.slice(0,8),sites.size);
    return {seed,origin:proof.origin,source:proof.sha,hash,parts:parts.length,
        sites:sites.size,counts:Object.fromEntries(Object.entries(g).map(([k,v])=>[k,v.length])),
        rejected:rejected.length+1,restore:true};
}

if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    const extra=args[0]==='--reserved-pair';
    const cases=extra?require('./evidence/ground-hold.json'):require('./evidence/ground.json');
    const selected=!extra&&args.length?args.map(a=>cases.find(v=>v.seed===+a)):cases;
    console.log(JSON.stringify(selected.map(row=>run(out,row)),null,1));
}
module.exports={records,fromBlob,run};
