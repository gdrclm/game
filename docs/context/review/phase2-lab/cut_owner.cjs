'use strict';
// Project each authenticated pairwise answer independently. A path from
// another time window cannot supply a shortcut between two terminals.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const E=require('./axis_endpoints.cjs');
const net=C.owner('macro/connectivity-graph-builder.js','analyzeCorridorDependence,roundMetric,roundValue');
const analyzer=C.owner('macro/chokepoint-analyzer.js','buildMeasuredPassageCandidates,materializeChokepointRecordOutput');
const quality=C.owner('macro/macro-validation-and-rebalance.js','evaluateChokeValue,FAIL_THRESHOLD');
const keys={'prices':'axis-price','routes':'axis-routes','sill-clock':'cut-clock','detours':'cut-routes',
    'detour-check':'cut-verify'};
const id=x=>x.id;
const parent=t=>t<0?-1-t:Math.floor(t/64);
function open(out,i){
    return measured(E.source(out,i),name=>require('./evidence/'+name+'.json').find(k=>k.i===i),E.archivedCores);
}
function measured(source,receipt,determine=E.coreInputs){
    const i=source.u.i;
    const {v,u,item}=source;
    const hashes={};
    function read(name){
        const q=receipt(keys[name]);
        assert.equal(q.i,i);
        const bytes=v.w.blob(name);
        const blob=JSON.parse(bytes);
        assert.equal(C.rawHash(bytes),q.sha);
        assert.equal(q.seed,u.seed);
        assert.equal(blob.seed,u.seed);
        assert.equal(blob.i,i);
        assert.equal(blob.version,q.version);
        hashes[name]=q.sha;
        return blob;
    }
    const price=read('prices'),axes=read('routes'),tides=read('sill-clock'),shift=read('detours'),verify=read('detour-check');
    assert.equal(price.source,item.sha);
    assert.equal(price.pressure,u.pressure);
    assert.equal(axes.source,hashes.prices);
    assert.equal(axes.clock,u.clock);
    assert.equal(axes.origin,u.origin);
    assert.equal(axes.active,u.active);
    assert.equal(tides.route,hashes.routes);
    assert.equal(tides.support,u.bank);
    assert.equal(tides.clock,u.clock);
    assert.equal(shift.route,hashes.routes);
    assert.equal(shift.clock,hashes['sill-clock']);
    assert.equal(shift.support,hashes.prices);
    assert.equal(shift.tides,tides.tides);
    assert.equal(verify.source,hashes.detours);
    assert.equal(verify.paths,shift.paths);
    assert.deepEqual(axes.terminals,price.ends);
    assert.deepEqual(E.targets(source,determine(source)).ends,price.ends);
    const coast=JSON.parse(v.w.blob('coast'));
    assert.equal(C.rawHash(v.w.blob('coast')),u.bank);
    assert.deepEqual(axes.routes.map(id),shift.fixed.map(id));
    assert.deepEqual(shift.changes.map(k=>k.index),verify.changes.map(k=>k.index));
    return {...source,hashes,price,axes,tides,shift,verify,coast};
}

function affected(c,k){
    const {tides,verify,shift,axes,v}=c;
    const record=shift.changes[k];
    const inspected=verify.changes[k];
    const section=tides.sections[record.index];
    assert.equal(inspected.index,record.index);
    assert.equal(record.id,section.id);
    assert.deepEqual(inspected.lines.map(h=>h.k),section.hit);
    assert.deepEqual(record.variants.map(h=>h.k),section.hit);
    const forbidden=new Set(section.block);
    assert(forbidden.size&&forbidden.size===section.block.length);
    const mesh=v.w.support.mesh;
    assert(section.block.every(k=>mesh.sea[k]===section.sea));
    assert.deepEqual(section.banks.map(k=>mesh.body[k]),section.bodies);
    const rows=record.variants.map((entry,j)=>{
        const {aligned,cell}=inspected.lines[j];
        const route=axes.routes[entry.k];
        assert.equal(route.legs.length,1);
        assert.equal(route.legs[0].sea,section.sea);
        assert.equal(route.tokens.map(parent).find(k=>forbidden.has(k)),cell);
        assert(aligned>=0&&aligned<=Math.min(route.steps,section.open));
        const {selectedKm,shortest}=shift.fixed[entry.k];
        assert(selectedKm>=shortest.km-1e-8);
        const detour=entry.fixed?.km??null;
        if(detour!==null)assert(detour>=shortest.km-1e-8);
        const alt=entry.alternative;
        if(alt)assert(alt.total>=route.total-1e-12&&alt.steps>0);
        const severe=detour===null||detour-selectedKm>section.span;
        const inlet=section.type==='coastal_inlet'&&section.cut&&detour===null&&route.bodies.includes(section.bodies[0]);
        // Separate basin identity is still required by the existing strait family.
        const allowed=aligned>0&&(inlet||(severe&&section.type==='island_chain_lock'&&section.group!==null));
        return {route,cell,selectedKm,alternative:alt,detour,severe,allowed,aligned};
    });
    assert(rows.length);
    const can=rows.filter(x=>x.allowed&&x.selectedKm>0);
    const extra=q=>q.detour===null?Infinity:q.detour/q.selectedKm;
    const selected=can.slice().sort((a,b)=>extra(b)-extra(a)||a.route.id.localeCompare(b.route.id))[0];
    let why=null;
    if(record.obstructed.length)why='sampled terminal';
    else if(inspected.primary.length)why='primary approach';
    else if(!section.type)why='no geographic family';
    else if(section.type==='narrow_strait')why='unproven basin division';
    else if(!selected)why='no qualifying disruption';
    return {section,rows,selected,why};
}

function dependence(c,cross,select){
    const {section,rows}=cross;
    const {axes}=c;
    const majorRouteEndpoints=[],edges=[],candidateRoutes=[],blockedEdgeIds=new Set(),affectedEdgeIds=new Set();
    for(const x of rows){
        const route=x.route,edgeId=route.id;
        // Scope the endpoint occurrence to this measured OD pair. Keep the original ID with the receipt.
        const [a,b]=route.pair.map(j=>{
            const row=axes.terminals[j],key='/'+route.id;
            return {...row,sourceEndpoint:row.endpointId,endpointId:row.endpointId+key,nodeId:row.nodeId+key};
        });
        majorRouteEndpoints.push(a,b);
        candidateRoutes.push({routeId:route.id,fromEndpointId:a.endpointId,toEndpointId:b.endpointId,
            edgePathIds:[edgeId],totalRouteCost:net.roundMetric(route.total)});
        if(!x.alternative)blockedEdgeIds.add(edgeId);
        else edges.push({edgeId,fromNodeId:a.nodeId,toNodeId:b.nodeId,traversalCost:x.alternative.total});
        affectedEdgeIds.add(edgeId);
    }
    const {route}=select;
    const leg=route.legs[0];
    const nodes=[route.tokens[leg.begin],route.tokens[leg.end-1]].map(t=>'wet_'+t);
    const corridorId='corridor_'+section.id;
    const memberId='lane_'+route.id;
    const item={corridorId,corridorEdgeIds:[memberId],edgeCount:1,corridorNodeIds:nodes,anchorNodeIds:nodes,
        transitionEdgeCount:0,routeMode:'sea_only',peakEdgeRouteCost:net.roundValue(leg.lengthPrice)};
    const dep=net.analyzeCorridorDependence(item,{candidateRoutes,majorRouteEndpoints},
                     {edges},{edgeCosts:edges},{blockedEdgeIds,affectedEdgeIds,detourCosts:new Map()});
    assert.equal(dep.affectedRouteCount,rows.length);
    for(const [j,y] of dep.dependenceSampleRows.entries()){
        const x=rows[j];
        assert.equal(y.routeId,x.route.id);
        assert.equal(y.alternativeRouteCost,x.alternative?net.roundMetric(x.alternative.total):null);
        assert.equal(y.blockedWithoutCorridor,!x.alternative);
        if(x.alternative)assert.deepEqual(y.alternativeEdgePathIds,[x.route.id]);
    }
    return {...item,sourcePassageId:section.id,supportingRouteIds:rows.map(x=>x.route.id),...dep};
}

function project(c,reverse=false){
    const {g,tides,shift}=c;
    const {step}=tides;
    const seen=new Set(),mouth=new Set();
    const crossings=shift.changes.map((_,k)=>affected(c,k));
    if(reverse)crossings.reverse();
    crossings.sort((a,b)=>a.section.km-b.section.km||a.section.id.localeCompare(b.section.id));
    const all=[],passages=[],decisions=[];
    for(const q of crossings){
        const {section:p,rows,selected}=q;
        const sample=selected||rows[0];
        const dep=dependence(c,q,sample);
        const effects=dep.dependenceSampleRows.filter(x=>x.blockedWithoutCorridor||x.relativeDetourPenalty>0)
            .map(v=>v.routeId).sort();
        const stamp=effects.join(',');
        const pair=p.type==='island_chain_lock'?[p.sea,...p.bodies.slice().sort((a,b)=>a-b)].join('/') : null;
        const why=q.why||(!stamp?'no independent impact':null)||(seen.has(stamp)?'same affected routes':null)
            ||(pair&&mouth.has(pair)?'same opening':null);
        decisions.push({id:p.id,why,cell:sample.cell,line:sample.route.id,effects,dependency:dep.routeDependenceScore,
                        detour:dep.meanAlternativeDetourPenalty,affected:rows.length});
        if(why)continue;
        assert(selected&&effects.length);
        seen.add(stamp);
        if(pair)mouth.add(pair);
        all.push(dep);
        passages.push({passageId:p.id,type:p.type,surveyMode:'active_route_transect',
            cellIndex:selected.cell,restrictedCellIndices:p.block,widthCells:p.km/step,travelCells:selected.selectedKm/step,
            bypassTravelCells:selected.detour===null?null:selected.detour/step,routeIds:dep.supportingRouteIds,
            corridorIds:[dep.corridorId],seaEdgeId:'lane_'+selected.route.id,seaRegionIds:['sea_'+p.sea],
            ...(p.type==='island_chain_lock'?{islandGroupId:p.group}:{})});
    }
    const corridors={macroCorridors:all};
    const bounds={width:256,height:128};
    const measure=type=>analyzer.buildMeasuredPassageCandidates(passages.filter(v=>v.type===type),corridors,bounds,type);
    const {chokepointRecordOutput:records}=analyzer.materializeChokepointRecordOutput(
        {macroSeed:g.macroSeed,worldBounds:bounds},{candidates:measure('coastal_inlet')},
        {candidates:measure('island_chain_lock')});
    assert.deepEqual(records.deferredChokepointDrafts,[]);
    assert.deepEqual(records.recordLinks.map(x=>x.sourceReferenceId).sort(),passages.map(r=>r.passageId).sort());
    const u=quality.evaluateChokeValue({chokepointRows:records.chokepoints});
    assert.equal(quality.FAIL_THRESHOLD,.30);
    return {passages,records,corridors,decisions,utility:u};
}
module.exports={open,measured,affected,dependence,project,quality,net,parent};
