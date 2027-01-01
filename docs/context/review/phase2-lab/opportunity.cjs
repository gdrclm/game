'use strict';
// A sea-facing watershed attaches at its measured mouth. A coarser sea ID cannot make
// every bank of the same sea a river entry.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const R=require('./environment_records.cjs');
const O=require('./opportunity_owner.cjs');
const {gate}=require('../atlas5/strict5.cjs');
const sum=a=>a.reduce((x,y)=>x+y,0);
const ratio=(x,n)=>n?O.metric(x/n,'scaled hydrograph'):0;
const cap=x=>O.round(Math.min(x,1));
const version='lab-physical-opportunity-1';
const keys=['harborQualityScore','landingEaseScore','fishingPotentialScore','shoreDefenseScore',
    'inlandLinkBonusScore','coastalOpportunityScore','exceptionalityScore'];

function source(out,i,env=R.items[i],e=require('./evidence/coast-physics.json')[i],
        r=require('./evidence/coast-outlets.json')[i],groundProof){
    const world=R.recordSource(out,env,groundProof),s=env.seed,mode=env.certificate.mode;
    const directory=join(out,mode,'bound');
    function read(name,q){
        assert(q.seed===s&&q.mode===mode&&q.origin===env.origin&&q.input===env.input);
        const blob=fs.readFileSync(join(directory,s+'-'+name+'.json'));
        assert.equal(C.rawHash(blob),q.sha);
        const b=JSON.parse(blob);
        for(const [k,v] of Object.entries(b))if(!['mouths','entries'].includes(k))assert.deepEqual(q[k],v);
        return b;
    }
    const a=read('physics',e),b=read('mouth',r);
    assert.equal(a.mouth,r.sha);
    assert.equal(a.clock,b.clock);
    assert.equal(a.coast,b.coast);
    assert.equal(a.version,'lab-spherical-approach-1');
    assert.equal(b.version,'lab-coastal-mouth-1');
    assert.equal(a.steps,b.steps);
    assert.equal(a.steps,env.certificate.steps);
    assert.equal(a.entries.length,e.records);
    assert.equal(b.mouths.length,r.mouths);
    assert.equal(sum(a.entries.map(x=>x.ports)),e.pairs);
    return {world,profiles:a.entries,mouths:b.mouths,e,r,directory};
}

function prepare(input){
    const {world,profiles,mouths,e}=input;
    const mesh=world.support.mesh;
    const groups=C.index(world.groups.riverBasins,'riverBasinId');
    const source=C.index(world.measured,'id');
    const rows=C.index(profiles,'coastalNodeId');
    const areas=new Map(),lines=new Map(),seen=new Set();
    const dry=mesh.body.filter(k=>k>=0).length;
    assert.equal(sum(world.measured.map(r=>r.cells)),dry);
    let largestFlow=0,largestArea=0,largestDrop=0;
    for(const entry of mouths){
        const {coast,basin,bank,water,area,km,dropKm}=entry;
        assert(!seen.has(bank));
        seen.add(bank);
        assert(rows.has(coast)&&groups.has(basin)&&source.has(basin));
        const shape=rows.get(coast);
        assert.equal(entry.sea,shape.seaRegionId);
        assert.equal('sea_'+mesh.sea[water],entry.sea);
        assert.equal('drain_'+mesh.drainage[bank],basin);
        assert.equal(mesh.body[bank],shape.area);
        assert.equal(source.get(basin).outlet,water);
        assert.deepEqual(groups.get(basin).terminalSeaRegionIds,[entry.sea]);
        assert(Number.isSafeInteger(area)&&area>0);
        assert(Number.isFinite(km)&&km>=0&&Number.isFinite(dropKm)&&dropKm>=0);
        assert.equal(area>1,km>0&&dropKm>0);
        for(const field of ['kg','warmKg','renewalKg','newOpen','newFlow','open']){
            const a=entry[field];
            assert(a.length===4&&a.every(k=>Number.isFinite(k)&&k>=0));
        }
        for(let q=0;q<4;q++){
            assert(entry.renewalKg[q]<=entry.warmKg[q]&&entry.warmKg[q]<=entry.kg[q]*(1+3e-12));
            assert(entry.newOpen[q]<=Math.min(entry.newFlow[q],entry.open[q]));
            assert(entry.open[q]<=e.steps&&entry.newFlow[q]<=e.steps);
        }
        const flux=sum(entry.kg);
        const t=areas.get(basin)||{total:0,volume:0};
        t.total+=area;
        t.volume+=flux;
        areas.set(basin,t);
        largestFlow=Math.max(largestFlow,flux);
        largestArea=Math.max(largestArea,area);
        largestDrop=Math.max(largestDrop,dropKm);
        if(!lines.has(coast))lines.set(coast,[]);
        lines.get(coast).push(entry);
    }
    for(const [k,d] of groups){
        if(!d.terminalSeaRegionIds.length){
            assert(!areas.has(k));
            continue;
        }
        const actual=areas.get(k),measured=source.get(k);
        assert(actual&&actual.total===measured.cells);
        assert(Math.abs(actual.volume-measured.outletKg)<=3e-12*measured.outletKg);
    }
    return {dry,groups,source,lines,largestFlow,largestArea,largestDrop,n:e.steps};
}

function interior(row,context){
    const {dry,groups,lines,largestFlow,largestArea,largestDrop,n}=context;
    const members=lines.get(row.coastalNodeId)||[];
    const basins=[...new Set(members.map(r=>r.basin))].sort();
    const area=sum(members.map(r=>r.area));
    // The local contact itself does not establish a connection into the interior.
    const paths=members.filter(r=>r.km>0&&sum(r.newOpen)>0);
    const average=f=>O.round(ratio(sum(paths.map(f)),paths.length));
    const weighted=f=>O.round(ratio(sum(members.map(r=>r.area*f(r))),area));
    const inputs={
        candidateCountSupport:cap(paths.length/3),watershedCountSupport:cap(basins.length/4),
        meanDischarge:average(r=>ratio(sum(r.kg),largestFlow)),
        meanCandidateScore:average(r=>ratio(sum(r.newOpen),4*n)),
        meanMouthAccumulation:average(r=>ratio(r.area,largestArea)),
        normalizedWatershedArea:O.round(ratio(area,dry)),
        meanBasinContinuity:weighted(r=>groups.get(r.basin).basinContinuity),
        meanHeadwaterScore:weighted(r=>ratio(r.dropKm,largestDrop)),
        meanContinentalCohesion:ratio(row.accessibleCount,row.landCount),meanInteriorPassability:row.values.toCore};
    return {inputs,basins,area,mouths:members.map(r=>r.bank),connected:paths.map(r=>r.bank),
        fluxKg:sum(members.map(r=>sum(r.kg)))};
}

function bind(row,world){
    const {area,bank,continentId,islandId,seaRegionId,values,km}=row;
    const {body,sea,rock}=world.support.mesh;
    assert(body[bank.land]===area&&'sea_'+sea[bank.water]===seaRegionId);
    assert.equal(row.reliefRegionId,'relief_'+rock[bank.land]);
    assert(row.isMain?continentId==='body_'+area&&islandId===null:!!islandId&&continentId===null);
    assert(row.ports>0&&km>0&&Number.isFinite(km)&&bank.tokens.length===2);
    assert.equal(Math.floor(bank.tokens[0]/64),bank.land);
    assert.equal(Math.floor(bank.tokens[1]/64),bank.water);
    for(const [k,v] of Object.entries(values)){
        if(['slope','depthKm','groundKm'].includes(k))assert(Number.isFinite(v)&&v>=0);
        else O.metric(v,k);
    }
    assert(values.toCore<=values.open+1e-12&&values.otherBody<=values.open+1e-12);
    for(const scenario of Object.values(row.shelf)){
        assert.equal(scenario.edge,0,'coasts outside analyzer support must be reconciled');
        assert.equal(scenario.ratios.length,3);
        assert(scenario.ratios.every(x=>Number.isFinite(x)&&x>=0&&x<=1+1e-12));
        assert(scenario.mean>0&&scenario.mean<=1+1e-12);
    }
}

function anchor(row){
    const {coastalNodeId,continentId,seaRegionId,reliefRegionId,islandId,bank}=row;
    const land=bank.land,water=bank.water;
    return {coastalNodeId,continentId,seaRegionId,reliefRegionId,islandId,
        selectionMode:'observed_interface',anchorCellIndex:land,landCellIndex:land,waterCellIndex:water,
        anchorPoint:{x:land%256,y:Math.floor(land/256)},landingTokens:bank.tokens,
        accessComponent:row.access,geographicGroupId:row.local,nearestPeerId:row.islandGroupId};
}

function record(row,score){
    for(const k of keys)O.metric(score[k],k);
    return {...anchor(row),...Object.fromEntries(keys.map(k=>[k,score[k]]))};
}

function apply(input){
    const context=prepare(input);
    return input.profiles.map(row=>{
        bind(row,input.world);
        const land=interior(row,context);
        const values=O.settings(row,land.inputs,200);
        const {low,high}=O.limits(values);
        return {id:row.coastalNodeId,land,values,lower:record(row,low),upper:record(row,high)};
    });
}

function trial(out,id,prepared){
    const a=prepared??source(out,id);
    const w=a.world;
    const before=R.checkGate(w);
    const hash=C.hash(w.groups);
    const bounds=apply(a);
    const signature=C.hash(bounds);
    assert.equal(hash,C.hash(w.groups));
    const changes={};
    for(const key of ['lower','upper']){
        const g={...w.groups,coastalOpportunityMap:bounds.map(t=>t[key])};
        const issue=C.m.validateMacroRecordCollections(g);
        assert(issue.every(v=>v.collection==='seaRegions'&&v.message.includes('stormPressure')));
        assert.equal(issue.length,g.seaRegions.length);
        const now=R.checkGate({...w,groups:g});
        assert.equal(now.block.issues,before.block.issues-1);
        assert.equal(now.block.byCode.missing_required_root_record_collection,before.block.byCode.missing_required_root_record_collection-1);
        const direct=gate(g,w.streams);
        assert.equal(direct.issues,now.block.issues);
        changes[key]={packet:C.hash(g.coastalOpportunityMap),issues:direct.byCode};
    }
    const receipt={version,seed:w.seed,origin:a.e.origin,source:a.e.sha,owner:O.owner,blocks:O.blocks,
        mode:a.e.mode,signature};
    const blob=JSON.stringify({...receipt,bounds});
    fs.writeFileSync(join(a.directory,w.seed+'-opportunity-limits.json'),blob);
    const n=bounds.length;
    const scores={};
    for(const k of keys){
        const lows=bounds.map(r=>r.lower[k]),highs=bounds.map(r=>r.upper[k]);
        const diffs=lows.map((v,j)=>highs[j]-v);
        scores[k]={low:Math.min(...lows),high:Math.max(...highs),meanLow:sum(lows)/n,
            meanHigh:sum(highs)/n,different:diffs.filter(v=>v!==0).length,range:Math.max(...diffs)};
    }
    const withRiver=bounds.filter(b=>b.land.connected.length>0).length;
    console.error(w.seed,a.e.mode,n,withRiver,before.block.issues,changes.lower.issues);
    return {...receipt,sha:C.rawHash(Buffer.from(blob)),records:n,withRiver,scores,changes,before:before.block.byCode};
}
if(require.main===module){
    const indices=process.argv.slice(3).map(Number);
    console.log(JSON.stringify((indices.length?indices:require('./evidence/coast-physics.json').map((_,i)=>i)).map(j=>trial(process.argv[2],j)),null,1));
}
module.exports={source,prepare,apply,anchor,keys,record,bind,interior,trial,get measures(){return require('./evidence/coast-physics.json');}};
