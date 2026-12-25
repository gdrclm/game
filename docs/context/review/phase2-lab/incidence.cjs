'use strict';
// A water neighborhood is not a route. A geological family is not a coastal service.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const A=C.owner('macro/archipelago-significance-generator.js',
    'buildArchipelagoSupportContext,buildRouteContextLookups,computeArchipelagoSignificanceMetrics');
const count=x=>Number.isSafeInteger(x)&&x>=0;
const prob=x=>Number.isFinite(x)&&x>=0&&x<=1;
const total=x=>x.reduce((a,b)=>a+b,0);
const sorted=x=>[...new Set(x)].sort();
const key=(h,a)=>h+'/'+a;

function sea(w,data) {
    assert.equal(data.version,'measured-corridor-incidence-1');
    assert.equal(data.seed,w.seed);
    assert.equal(data.physical,w.certificate.origin);
    assert.equal(data.address,w.receipt.coordinates);
    assert.equal(data.clock,w.certificate.ledger);
    assert.equal(data.n,w.support.steps);
    assert.equal(data.dt,90*86400/data.n);
    const rows=C.index(data.seas,'seaRegionId');
    const seen=C.index(w.groups.seaRegions,'seaRegionId');
    const bands=C.index(w.groups.climateBands,'climateBandId');
    assert.deepEqual([...rows.keys()].sort(),[...seen.keys()].sort());
    const sizes=new Map();
    for(const k of w.support.mesh.sea){
        if(k<0)continue;
        const id='sea_'+k;
        sizes.set(id,(sizes.get(id)||0)+1);
    }
    assert.equal(rows.size,sizes.size);
    return w.groups.seaRegions.map(s=>{
        const a=rows.get(s.seaRegionId);
        assert.equal(a.cells,sizes.get(s.seaRegionId));
        assert(a.cells>0 && a.areaM2===a.cells*w.support.areaM2);
        assert.equal(a.denominatorSteps,a.cells*data.n*4);
        for(const v of [a.liquid,a.neighbor,a.cross])assert(v.length===4&&v.every(count));
        for(let i=0;i<4;i++)assert(a.cross[i]<=a.neighbor[i]&&a.neighbor[i]<=a.liquid[i]&&
            a.liquid[i]<=data.n*a.cells);
        const navigability=total(a.neighbor)/a.denominatorSteps;
        assert(prob(navigability)&&navigability===a.navigability);
        assert(s.climateBandIds.includes(s.primaryClimateBandId)&&s.climateBandIds.every(k=>bands.has(k)));
        assert.equal(s.navigability,null);
        assert.equal(s.stormPressure,null);
        return {...s,navigability};
    });
}

function carriers(w,data,mode){
    const preweather=sea(w,data);
    const water=C.index(preweather,'seaRegionId');
    const {mesh}=w.support;
    const continents=new Set(w.groups.continents.map(v=>v.continentId));
    const bands=C.index(w.groups.climateBands,'climateBandId');
    const groups=C.index(data.groups,'id'),members=new Map();
    const counts=new Map();
    for(const g of data.groups){
        const h=g.primarySeaRegionId;
        assert(g.id===g.archipelagoId&&water.has(h)&&g.members.length>1);
        assert.deepEqual(g.islandIds,g.members.map(k=>'island_'+k));
        assert.deepEqual(g.seaRegionIds,[h]);
        assert.equal(g.primaryClimateBandId,g.climateBandIds[0]);
        assert.equal(g.bandCells.length,g.climateBandIds.length);
        assert(g.climateBandIds.every(u=>bands.has(u)));
        for(const a of g.members){
            assert(count(a)&&mesh.body[a]===a&&!continents.has('body_'+a));
            assert(!members.has(key(h,a)));
            members.set(key(h,a),g.id);
            const list=counts.get(a)||[];
            list.push(g.id);
            counts.set(a,list);
        }
    }
    const surfaces=new Map(data.groups.map(g=>[g.id,new Map()]));
    for(const [i,a] of mesh.body.entries())for(const id of counts.get(a)||[]){
        const v=surfaces.get(id),k='band_'+mesh.climate[i];
        v.set(k,(v.get(k)||0)+1);
    }
    for(const g of data.groups){
        const v=surfaces.get(g.id);
        assert.equal(v.size,g.climateBandIds.length);
        assert.deepEqual(g.bandCells,g.climateBandIds.map(k=>v.get(k)));
        assert.equal(total(g.bandCells),g.cells);
    }
    const {cuts,rows}=data.samples[mode];
    const byId=rows.length?C.index(rows,'routeId'):new Map();
    const points=cuts.length?C.index(cuts,'id'):new Map();
    const universe=new Set([...w.groups.riverBasins.map(t=>t.riverBasinId),
        ...w.groups.reliefRegions.map(t=>t.reliefRegionId),...water.keys(),...points.keys()]);
    const effects=new Map();
    for(const cut of cuts){
        const h='sea_'+cut.sea;
        assert(water.has(h)&&cut.passage.length&&cut.passage.every(i=>mesh.sea[i]===cut.sea));
        assert(cut.banks.length===2&&cut.area.every(a=>a>=0));
        assert.deepEqual(cut.area,cut.banks.map(i=>mesh.body[i]));
        assert.deepEqual(cut.local,sorted(cut.area.map(a=>members.get(key(h,a))).filter(Boolean)));
        assert(cut.affected.length&&new Set(cut.affected).size===cut.affected.length);
        for(const id of cut.affected){
            assert(byId.has(id));
            const list=effects.get(id)||[];
            list.push(cut);
            effects.set(id,list);
        }
    }
    for(const t of rows){
        assert(count(t.steps)&&t.steps<=4*data.n&&t.addresses>=2&&t.km>0);
        const keys=Object.keys(t.firstVisit);
        assert(keys.every(k=>universe.has(k)&&count(t.firstVisit[k])&&t.firstVisit[k]<t.addresses));
        assert(t.bands.length&&t.bands.every(k=>bands.has(k)));
        assert(t.landings.every(k=>groups.has(k))&&t.ports.length===t.coastalNodeIds.length);
        const h=keys.find(k=>water.has(k));
        if(h){
            const set=sorted(t.ends.map(k=>members.get(key(h,k))).filter(Boolean));
            assert(set.every(id=>t.landings.includes(id)));
        }
        const used=effects.get(t.routeId)||[];
        assert.deepEqual(t.passages,sorted(used.flatMap(v=>v.local)));
        assert.deepEqual(t.chokes,sorted(used.map(v=>v.id)));
        assert.deepEqual(t.chokes,sorted(keys.filter(k=>points.has(k))));
    }
    const lookup=A.buildRouteContextLookups({candidateRoutes:rows},{});
    const groupMap=data.groups.map(g=>{
        const links=rows.filter(t=>t.landings.includes(g.id)||t.passages.includes(g.id));
        const active=links.filter(t=>t.steps>0);
        const line=active.map(t=>t.routeId);
        const coupled=cuts.filter(v=>v.local.includes(g.id)).map(v=>v.id);
        const support={archipelagoId:g.id,morphologyType:g.adjacency,seaRegionIds:g.seaRegionIds,
            primarySeaRegionId:g.primarySeaRegionId,climateBandIds:g.climateBandIds,
            primaryClimateBandId:g.primaryClimateBandId,macroRouteIds:line,chokepointIds:coupled};
        const context=A.buildArchipelagoSupportContext(support,lookup);
        assert.deepEqual(context.routeRows.map(v=>v.routeId),line);
        return {support,potential:links.map(v=>v.routeId),unobserved:line.length===0};
    });
    return {preweather,groupMap,sampleStatus:rows.length?'measured':'no_route_in_sample'};
}

// Never call the operational score owner without all of its inputs.
function quality(routes){
    const rows=routes.map(t=>{
        assert(prob(t.meanEdgeRouteCost),'missing qualified route cost');
        return t.meanEdgeRouteCost;
    });
    return rows.length?1-total(rows)/rows.length:null;
}

function read(w,out,row){
    const raw=fs.readFileSync(join(out,w.seed+'-incidence.json'));
    assert.equal(C.rawHash(raw),row.sha);
    return JSON.parse(raw);
}

function test(w,out,proof){
    const data=read(w,out,proof);
    const stable=carriers(w,data,'expanded');
    const sparse=carriers(w,data,'linked');
    assert.deepEqual(stable.preweather,sparse.preweather);
    const negatives=[
        d=>d.seas[0].cells++,d=>d.seas[0].neighbor[1]=-1,d=>d.seas[0].navigability+=.1,
        d=>d.physical='stale',d=>d.address='other',d=>d.clock='different',
        d=>d.groups[0].members.push(d.groups[0].members[0]),d=>d.groups[0].bandCells[0]++,
        d=>d.samples.expanded.rows[0].chokes.push('absent'),
        d=>d.samples.expanded.rows[0].firstVisit.foreign=5,
        d=>d.samples.expanded.rows[0].landings.push('unknown')
    ];
    for(const mutate of negatives){
        const t=structuredClone(data);
        mutate(t);
        assert.throws(()=>carriers(w,t,'expanded'),assert.AssertionError);
    }
    const geology={...data,ancestry:[]};
    assert.deepEqual(carriers(w,geology,'expanded'),stable);
    const without={...data,samples:{...data.samples,expanded:{rows:data.samples.expanded.rows.map(
        v=>({...v,steps:0})),cuts:data.samples.expanded.cuts}}};
    const lost=carriers(w,without,'expanded');
    assert(lost.groupMap.every(v=>v.unobserved));
    assert.deepEqual(lost.preweather,stable.preweather);
    assert.deepEqual(carriers(w,data,'expanded'),stable);
    const incomplete=stable.preweather.map(v=>C.m.validateSeaRegionRecord(v));
    assert(incomplete.every(v=>!v.isValid));
    assert.equal(quality([]),null);
    assert.throws(()=>quality([{}]),assert.AssertionError);
    const old=A.computeArchipelagoSignificanceMetrics({},{routeRows:[]});
    const example=A.computeArchipelagoSignificanceMetrics({},{routeRows:[{meanEdgeRouteCost:.6}]});
    assert(old.routeQuality===1&&example.routeQuality===.4&&quality([{meanEdgeRouteCost:.6}])===.4);
    const output=JSON.stringify(stable);
    fs.writeFileSync(join(out,w.seed+'-structural.json'),output);
    return {seed:w.seed,origin:w.certificate.origin,sha:C.rawHash(output),seas:stable.preweather.length,
        missingStorm:incomplete.length,groups:stable.groupMap.length,
        absentSparse:sparse.groupMap.filter(v=>v.unobserved).length,
        absentExpanded:stable.groupMap.filter(v=>v.unobserved).length,
        withoutTime:lost.groupMap.filter(v=>v.unobserved).length,
        oldNoRoute:old.routeQuality,oldCost06:example.routeQuality,noMeasurement:quality([]),
        negatives:negatives.length+1};
}
if(require.main===module){
    const [q,out,...ids]=process.argv.slice(2);
    const evidence=require('./evidence/incidence.json');
    const rows=require('./evidence/water-physical.json');
    console.log(JSON.stringify(ids.map(Number).map(s=>test(C.source(q,out,rows.find(r=>r.seed===s)),
        out,evidence.find(r=>r.seed===s))),null,1));
}
module.exports={sea,carriers,read,quality};
