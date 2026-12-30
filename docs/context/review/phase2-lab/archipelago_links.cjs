'use strict';
// A retained route can serve an island bank or physically depend on a section it controls.
// Sharing a sea, passing near an island or belonging to its substratum gives no incidence.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const W=require('./archipelago_window.cjs');
const L=require('./route_output.cjs');
const {sum}=require('./site_binding.cjs');

const order=(a,b)=>a-b;
const byKey=k=>(a,b)=>a[k].localeCompare(b[k]);

function geography(x){
    const {c}=x;
    const all=C.index(c.coast.groups,'id');
    const surveyed=C.index(c.coast.archipelagoGeometry,'archipelagoId');
    const supply=C.index(x.site.islands,'id');
    const direct=C.index(x.communication.groups,'id');
    const bands=C.index(x.g.climateBands,'climateBandId');
    const seas=C.index(x.g.seaRegions,'seaRegionId');
    const ids=new Map();
    for(const [cell,k] of c.mesh.body.entries()){
        if(k<0)continue;
        if(!ids.has(k))ids.set(k,[]);
        ids.get(k).push(cell);
    }
    assert(all.size===surveyed.size&&all.size===supply.size&&all.size===direct.size);
    const groups=[];
    for(const a of all.values()){
        const {id,sea,members}=a;
        assert(members.length>=2&&new Set(members).size===members.length);
        const row=surveyed.get(id),site=supply.get(id),comm=direct.get(id);
        assert(row&&site&&comm&&comm.sea===sea);
        const cells=members.flatMap(k=>{
            assert(Number.isSafeInteger(k)&&!c.u.bodies[k].isMain&&ids.has(k));
            return ids.get(k);
        }).sort(order);
        assert.equal(C.hash(cells),site.addresses);
        assert.equal(cells.length,site.cells);
        const counts=new Map();
        for(const cell of cells){
            const lat=c.mesh.climate[cell];
            assert(bands.has('band_'+lat));
            counts.set(lat,(counts.get(lat)||0)+1);
        }
        const rank=Array.from(counts.keys()).sort((a,b)=>counts.get(b)-counts.get(a)||a-b);
        const closest=c.coast.rows.filter(t=>t.sea===sea&&members.includes(t.a)&&members.includes(t.b));
        const links=new Set(closest.map(v=>[v.a,v.b].sort(order).join('/')));
        const degree=members.map(k=>[...links].filter(t=>t.split('/').includes(String(k))).length);
        assert(degree.every(t=>t>0)&&seas.has('sea_'+sea));
        const adjacency=members.length===2?'pair':Math.max(...degree)>2?'branched':degree.includes(1)?'chain':'ring';
        const physical={archipelagoId:id,islandIds:members.map(k=>'island_'+k),seaRegionIds:['sea_'+sea],
            primarySeaRegionId:'sea_'+sea,climateBandIds:rank.map(k=>'band_'+k),primaryClimateBandId:'band_'+rank[0],
            cells:cells.length,bandCells:rank.map(k=>counts.get(k)),adjacency,links:links.size,
            longestNearestKm:Math.max(...closest.map(t=>t.km))};
        assert.deepEqual(row,physical,'unconfirmed group morphology or band');
        assert.deepEqual(comm.members,members);
        assert(comm.possible===c.cells.ticks*members.length*(members.length-1)/2);
        const longest=sum(comm.pairs.map(v=>v.renewal.longest));
        assert(longest<=sum(comm.pairs.map(v=>v.windows.longest)));
        M.close(comm.service,sum(comm.pairs.map(v=>v.quality))/comm.possible);
        M.close(comm.contact,sum(comm.pairs.map(v=>v.contacts.steps))/comm.possible);
        M.close(comm.renewal,sum(comm.pairs.map(v=>v.renewal.steps))/comm.possible);
        M.close(site.all.contact,site.all.measure.locallyBacked/site.all.measure.dry);
        const evidence={area:site.addresses,km:comm.meanKm,active:comm.active,possible:comm.possible,
            localQuality:comm.service,continuous:comm.continuous,windows:comm.simultaneous,contact:comm.contact,
            renewed:comm.renewal,renewedLongest:longest/comm.possible,
            withinWindow:W.service(comm,c.cells.ticks),whenDry:site.all.contact,water:site.all.measure.locallyBacked/site.all.ticks};
        assert([evidence.localQuality,evidence.water,evidence.renewedLongest].every(M.unit));
        groups.push({...a,physical,evidence});
    }
    return groups.sort(byKey('id'));
}

function lines(x){
    const {c,b}=x;
    let lookup,roads;
    const scans=c.axes.routes.map((r,j)=>L.verify(c,j));
    const reuse=L.edges(c,scans,false,(id,rows)=>{lookup=id;roads=rows;});
    assert.deepEqual(reuse,b.reuse);
    const observed=C.index(x.h.links.coverage.summaries,'id');
    const traces=C.index(b.outputs.macroRoutes.candidateRoutes,'routeId');
    const details=C.index(b.details,'routeId');
    const groups=C.index(c.coast.groups,'id');
    const routes=c.axes.routes.map((r,j)=>{
        const id=r.id;
        const row=traces.get(id),d=details.get(id),contact=observed.get(id);
        assert(id===roads[j].routeId&&row&&d&&contact);
        assert.deepEqual(r.profile,d.profile);
        assert.deepEqual(r.landfall,d.landfall);
        M.contained(contact.usable,r.window,c.cells.ticks);
        const banks=r.profile.map((k,pos)=>{
            const shore=c.price.coast[k];
            const [land,water,contact,profile]=c.cells.landings[r.landfall[pos]];
            const port=c.ports.get(land+'/'+water);
            assert.deepEqual(port,{bank:r.landfall[pos],profile:k,contact});
            const f=c.u.contacts[contact];
            assert(f&&profile===k);
            const sea=r.legs[0].sea;
            assert.equal(shore.area,r.bodies[pos]);
            assert.equal(f.profile,k);
            assert.equal(shore.sea,'sea_'+sea);
            assert.equal(c.mesh.body[f.land],shore.area);
            assert.equal(c.mesh.sea[f.water],sea);
            assert(row.intermediateCoastalNodeIds.includes(shore.id));
            const match=[...groups.values()].filter(g=>g.sea===sea&&g.members.includes(shore.area));
            assert(match.length<=1);
            assert.equal(match[0]?.id??null,shore.group);
            return {id:shore.id,profile:k,landfall:r.landfall[pos],contact,body:shore.area,group:shore.group};
        });
        return {id,row,usable:contact.usable,leg:r.legs[0],banks,impact:d.impact,scan:scans[j],edges:roads[j].edgePathIds};
    });
    return {routes,lookup};
}

function support(affected,sites,lookup){
    const used=new Map();
    for(const row of affected){
        const {leg,scan,edges}=row;
        for(let j=leg.begin;j<leg.end-1;++j){
            if(!sites.includes(scan.m[j])&&!sites.includes(scan.m[j+1]))continue;
            const key=edges[j];
            const q=lookup.get(key);
            assert(q&&q.routeIds.includes(row.id)&&M.positive(scan.edges[j])&&M.unit(q.supportScore));
            if(used.has(key))M.close(used.get(key).km,scan.edges[j]);
            else used.set(key,{key,km:scan.edges[j],score:q.supportScore});
        }
    }
    const parts=Array.from(used.values()).sort(byKey('key'));
    assert(parts.length,'no measured marine crossing edge');
    const km=sum(parts.map(x=>x.km));
    const score=sum(parts.map(x=>x.km*x.score))/km;
    assert(M.unit(score));
    return {km,edges:parts.length,sha:C.hash(parts),score};
}

function sections(x,physical,network){
    const {c}=x;
    const groups=C.index(physical,'id');
    const paths=C.index(network.routes,'id');
    const links=C.index(c.p.records.recordLinks,'sourceReferenceId');
    const cuts=C.index(x.g.chokepoints,'chokepointId');
    const corridors=C.index(c.p.corridors.macroCorridors,'sourcePassageId');
    const entries=[];
    for(const p of c.p.passages){
        if(p.type!=='island_chain_lock'){
            assert(!p.islandGroupId);
            continue;
        }
        const g=groups.get(p.islandGroupId);
        assert(g&&p.seaRegionIds[0]===g.physical.primarySeaRegionId);
        const section=c.tides.sections.find(v=>v.id===p.passageId);
        assert(section&&section.sea===g.sea&&section.group===g.id);
        const owners=section.bodies.filter(k=>!c.u.bodies[k].isMain);
        assert(owners.length&&owners.every(k=>g.members.includes(k)));
        const link=links.get(p.passageId),corridor=corridors.get(p.passageId);
        const choke=cuts.get(link.chokepointId);
        assert(choke&&corridor&&choke.type===p.type);
        assert.deepEqual(section.block,p.restrictedCellIndices);
        assert.deepEqual(corridor.supportingRouteIds,p.routeIds);
        assert([corridor.routeDependenceScore,corridor.structureFragilityScore,
            choke.bypassDifficulty,choke.tradeDependency,choke.controlValue,choke.collapseSensitivity].every(M.unit));
        assert.equal(typeof corridor.brittleCorridor,'boolean');
        const effects=[];
        for(const t of corridor.dependenceSampleRows){
            const row=paths.get(t.routeId);
            const ref=row.impact.find(v=>v.chokeId===choke.chokepointId);
            assert.equal(ref.effect,t.blockedWithoutCorridor?1:t.relativeDetourPenalty);
            assert.deepEqual(ref.sites,p.restrictedCellIndices);
            assert.equal(row.leg.sea,g.sea);
            if(!ref.effect||!row.usable.steps)continue;
            effects.push({routeId:t.routeId,steps:row.usable.steps,dependence:ref.effect});
        }
        assert.equal(new Set(effects.map(t=>t.routeId)).size,effects.length);
        if(!effects.length)continue;
        effects.sort(byKey('routeId'));
        const receipt=support(effects.map(t=>paths.get(t.routeId)),section.block,network.lookup);
        entries.push({group:g.id,choke,source:section.id,owners,effects,receipt,
            corridor:{...corridor,supportScore:receipt.score}});
    }
    return entries.sort(byKey('source'));
}

function collect(x){
    const groups=geography(x);
    const network=lines(x);
    const cuts=sections(x,groups,network);
    return {groups,cuts,routes:network.routes.map(({id,row,usable,banks,leg})=>({id,row,steps:usable.steps,banks,sea:leg.sea})),
        nodes:x.isolation.rows,cores:x.c.u.cores,zones:x.isolation.mapping};
}
module.exports={geography,lines,support,sections,collect,byKey};
