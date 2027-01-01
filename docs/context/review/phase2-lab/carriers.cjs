'use strict';
// Exact macro-area intersections and immutable source binding. No Phase 2 admission decisions.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const {hash}=require('../atlas4/core.cjs');
const {systems,owner}=require('../atlas4/private-owner.cjs').session();
const {worldgenMacro:m,worldgenPhase2:p}=systems;
const rawHash=buffer=>createHash('sha256').update(buffer).digest('hex');
const read=f=>JSON.parse(fs.readFileSync(f));
function source(q,out,item) {
    const archival=new Map(require('../atlas5/evidence/ten.json').map(v=>[v.seed,v]));
    const {seed}=item;
    const {phase2:receipt,certificate}=archival.get(seed);
    assert.equal(item.origin,certificate.origin);
    const root=join(q,'projection','cosine-1',String(seed));
    const base=fs.readFileSync(root+'-input.json');
    const blob=fs.readFileSync(join(out,seed+'-water.json'));
    assert.equal(rawHash(base),receipt.input);
    assert.equal(rawHash(blob),item.support);
    const src=JSON.parse(base),support=JSON.parse(blob);
    const {groups,report}=read(root+'-result.json');
    assert.equal(hash(groups),receipt.groups);
    assert.equal(report.input,receipt.input);
    assert.equal(support.version,'water-fields-1');
    assert.equal(support.seed,seed);
    assert.equal(support.coordinates,receipt.coordinates);
    assert.equal(support.activity,certificate.access);
    assert.equal(support.physical,certificate.origin);
    assert.deepEqual(src.certificate,certificate);
    assert.equal(support.areaM2,item.areaM2);
    assert.equal(groups.macroSeed,src.streams.macroGeographySeed);
    assert.equal(support.steps,item.n);
    assert.equal(support.rows.length,item.regions);
    return {seed,receipt,certificate,groups,support,streams:src.streams,measured:src.water};
}

function index(rows,key) {
    assert(Array.isArray(rows)&&rows.length);
    const map=new Map();
    for(const row of rows) {
        const k=row[key];
        assert(typeof k==='string'&&k.length&&!map.has(k),'missing or duplicated '+key);
        map.set(k,row);
    }
    return map;
}

function ownership(g,mesh) {
    const n=g.worldBounds.width*g.worldBounds.height;
    const {rock,climate,body,drainage,sea}=mesh;
    assert.equal(n,32768);
    for(const a of [rock,climate,body,drainage,sea])assert(a.length===n&&a.every(k=>Number.isSafeInteger(k)&&k>=-1&&k<n));
    const keys={reliefRegions:'reliefRegionId',climateBands:'climateBandId',riverBasins:'riverBasinId'};
    const counts={version:1},sets={};
    for(const [key,name] of Object.entries(keys)) {
        const ids=[...index(g[key],name).keys()];
        sets[key]=new Map(ids.map(k=>[k,[]]));
        counts[key]=Object.fromEntries(ids.map(k=>[k,{landCellCount:0}]));
    }
    const add=(from,what,to)=>{
        const local=from[what]||={};
        local[to]=(local[to]||0)+1;
    };
    for(let i=0;i<n;++i) {
        const land=body[i]>=0;
        assert(land===(sea[i]<0)&&land===(drainage[i]>=0));
        const r='relief_'+rock[i],b='band_'+climate[i];
        assert(sets.reliefRegions.has(r)&&sets.climateBands.has(b),'rock or climate index');
        sets.reliefRegions.get(r).push(i);
        sets.climateBands.get(b).push(i);
        if(!land)continue;
        const id='drain_'+drainage[i];
        assert(sets.riverBasins.has(id),'drainage index');
        sets.riverBasins.get(id).push(i);
        const rockEntry=counts.reliefRegions[r],bandEntry=counts.climateBands[b];
        rockEntry.landCellCount++;
        bandEntry.landCellCount++;
        counts.riverBasins[id].landCellCount++;
        add(rockEntry,'climateBandCells',b);
        add(rockEntry,'riverBasinCells',id);
        add(bandEntry,'riverBasinCells',id);
    }
    const bodies=(k)=>Array.from(sets[k],([id,cellIndices])=>{
        assert(cellIndices.length,'empty physical region');
        return k==='riverBasins'?{recordDraft:{riverBasinId:id},cellIndices}:{[keys[k]]:id,cellIndices};
    });
    const exact=m.buildEnvironmentalCoverage({...g,mask:{values:body,threshold:0,width:g.worldBounds.width},
        reliefBodies:bodies('reliefRegions'),climateZones:bodies('climateBands'),watersheds:bodies('riverBasins')});
    // Distinct implementation uses the same addressed cells and must yield the entire table.
    assert.deepEqual(exact,counts);
    assert.deepEqual(m.validateEnvironmentalCoverage({...g,environmentalCoverage:exact}),[]);
    const check=record=>Object.values(record).reduce((a,v)=>a+v.landCellCount,0);
    const land=body.filter(k=>k>=0).length;
    assert([exact.reliefRegions,exact.climateBands,exact.riverBasins].every(v=>check(v)===land));
    for(const [k,map] of Object.entries(sets)) {
        for(const [id,list] of map) {
            const row=exact[k][id];
            if(row.landCellCount===0)assert(list.every(i=>sea[i]>=0));
            for(const field of k==='reliefRegions'?['climateBandCells','riverBasinCells']:k==='climateBands'?['riverBasinCells']:[])
                assert.equal(Object.values(row[field]||{}).reduce((u,v)=>u+v,0),row.landCellCount);
        }
    }
    return exact;
}
function confirm(g,mesh,candidate) {
    assert.deepEqual(ownership(g,mesh),candidate,'incorrect physical coverage');
}
module.exports={hash,rawHash,read,index,ownership,confirm,source,owner,m,p};
