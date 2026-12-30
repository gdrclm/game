'use strict';
// Preserve route geometry before assembling strategic fields. Add explicit drainage references only to the versioned lab packet.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const macro='macro/connectivity-graph-builder.js';
const {buildMacroRouteRecords}=C.owner('macro/macro-geography-package-builder.js','buildMacroRouteRecords');
const net=C.owner(macro,'roundMetric,roundValue,classifySampledRouteMode,buildLookupById,clampUnitInterval,normalizeString,normalizeNumber,getNestedValue');
const sum=a=>a.reduce((x,y)=>x+y,0);
const norm=x=>{
    assert(M.positive(x));
    return x/(1+x);
};
const source=fs.readFileSync(join(__dirname,'../../../../js/worldgen',macro),'utf8');
const begin=source.indexOf('const candidateRoutes =',source.indexOf('function buildMacroCorridors('));
const end=source.indexOf('.filter(edgeSupport => passagesByEdgeId.has(',begin);
assert(begin>0&&end>begin);
const script=source.slice(begin,end);
const definition=C.hash(script);
// Reuse the exact edge support expression before filtering for the corridor survey.
const support=compileFunction('"use strict";\n'+script+';return qualifyingEdges;',
    [...Object.keys(net),'macroRoutes','hybridConnectivityGraph','routeCostSurface','islandPassages'],
    {filename:macro+'#measured-route-support'});

function edges(c,scans,reverse=false,inspect){
    const map=new Map();
    const rows=c.axes.routes.map((r,j)=>{
        const v=scans[j];
        const legs=v.movement.map(norm).concat(v.tolls);
        assert(legs.every(M.unit));
        const edgePathIds=[];
        const transfers=new Map(v.exits.map((a,k)=>[a,v.tolls[k]]));
        for(let l=0;l<v.edges.length;++l){
            const a=r.tokens[l],b=r.tokens[l+1];
            const edgeId=Math.min(a,b)+'/'+Math.max(a,b);
            const coarseRouteCost=transfers.get(l)??norm(
                (c.price.movement[v.m[l]]+c.price.movement[v.m[l+1]])*.5);
            const item={edgeId,coarseRouteCost};
            if(map.has(edgeId))assert.deepEqual(map.get(edgeId),item);
            map.set(edgeId,item);
            edgePathIds.push(edgeId);
        }
        assert.equal(edgePathIds.length,new Set(edgePathIds).size);
        return {routeId:r.id,edgePathIds,meanEdgeRouteCost:net.roundValue(sum(legs)/legs.length)};
    });
    const data=Array.from(map.values());
    const input=reverse?rows.slice().reverse().map(v=>({...v,edgePathIds:v.edgePathIds.slice().reverse()})):rows;
    const table=support(...Object.values(net),{candidateRoutes:input},{edges:reverse?data.reverse():data},{edgeCosts:data},[]);
    const id=C.index(table,'edgeId');
    assert.equal(id.size,data.length);
    if(inspect)inspect(id,rows);
    const values=rows.map(({routeId,edgePathIds,meanEdgeRouteCost},j)=>{
        const row=scans[j];
        let shared=0,total=0;
        for(const [k,e] of edgePathIds.entries()){
            const v=id.get(e);
            assert(v.routeIds.includes(routeId)&&v.usageCount===v.routeIds.length);
            assert(M.unit(v.supportScore));
            if(v.usageCount>1)shared+=row.edges[k];
            total+=row.edges[k]*v.supportScore;
        }
        return {routeId,meanEdgeRouteCost,count:edgePathIds.length,shared:shared/c.axes.routes[j].km,
            historicalImportance:total/c.axes.routes[j].km};
    });
    return {n:data.length,reused:table.filter(r=>r.usageCount>1).length,values};
}

function verify(c,j){
    const {axes,lanes,cells}=c;
    const r=axes.routes[j];
    const [a,b]=r.pair.map(k=>axes.terminals[k]);
    const v=M.trace(c,r,a,b);
    assert.deepEqual(v.window,r.window);
    M.contained(v.window,r.direct,axes.ticks);
    M.contained(r.direct,r.reachable,axes.ticks);
    assert.deepEqual(v.exits,r.passageAt);
    const h=lanes.legs[j];
    assert.equal(h.id,r.id);
    for(const [k,x] of [['movement',v.movement],['weights',v.mass],['km',v.edges],['toll',v.tolls]]){
        assert.equal(x.length,h[k].length);
        h[k].forEach((value,k)=>M.close(x[k],value));
    }
    assert.equal(v.legs.length,1,'a multi-transfer projection requires its own segment record');
    assert.equal(r.legs.length,1);
    const leg=v.legs[0];
    for(const k of ['begin','end','cells','sea'])assert.equal(leg[k],r.legs[0][k]);
    for(const k of ['km','storm','peak','lengthPrice'])M.close(leg[k],r.legs[0][k]);
    M.close(leg.season,h.season);
    M.close(leg.storm,h.mean);
    M.close(leg.peak,h.peak);
    const failures=lanes.links[j];
    const expected=[...new Set([v.m[leg.begin],v.m[leg.end-1]])].sort((a,b)=>a-b);
    assert.deepEqual(failures.map(x=>x.water),expected);
    const bits=M.readClock(v.window,cells.ticks);
    const reserves=failures.map(x=>{
        M.contained(x.live,r.reachable,cells.ticks);
        const t=x.alternative;
        if(!t){
            assert.equal(x.live.steps,0);
            return {cell:x.water,any:0,ratio:0,overlap:0,availability:0};
        }
        const alt=M.trace(c,t,a,b,x.water);
        M.contained(alt.window,x.live,cells.ticks);
        assert.notDeepEqual(t.landfall,r.landfall);
        const common=M.readClock(alt.window,cells.ticks).map((w,k)=>w&bits[k]);
        const overlap=M.clock(common,cells.ticks).steps;
        assert(t.total>=r.total-1e-12&&overlap<=r.steps);
        const ratio=Math.min(1,r.total/t.total);
        return {cell:x.water,any:x.live.steps,ratio,overlap,availability:overlap/r.steps*ratio,
             km:t.km,steps:t.steps,alternative:C.hash(t.tokens)};
    });
    return {...v,reserves};
}

function regions(c,v){
    const {mesh}=c;
    const {begin,end}=v.legs[0];
    const rows=new Map();
    const insert=(name,pos)=>{if(!rows.has(name))rows.set(name,pos);};
    for(const [k,m] of v.m.entries()){
        if(k>=begin&&k<end){
            insert('sea_'+mesh.sea[m],1+(k-begin+1)/(end-begin+1));
        }else{
            const pos=k<begin?k/begin:2+(k-end+1)/(v.m.length-end);
            assert(mesh.body[m]>=0&&mesh.rock[m]>=0&&mesh.drainage[m]>=0);
            insert('relief_'+mesh.rock[m],pos);
        }
    }
    return [...rows];
}

function effects(c,id) {
    const links=C.index(c.p.records.recordLinks,'sourceReferenceId');
    const passages=C.index(c.p.passages,'passageId');
    const rows=[];
    for(const q of c.p.corridors.macroCorridors){
        const relevant=q.dependenceSampleRows.filter(a=>a.routeId===id);
        assert(relevant.length===Number(q.supportingRouteIds.includes(id)));
        if(!relevant.length)continue;
        const row=relevant[0];
        const linked=links.get(q.sourcePassageId);
        const sites=passages.get(q.sourcePassageId).restrictedCellIndices;
        const effect=row.blockedWithoutCorridor?1:row.relativeDetourPenalty;
        assert(M.unit(effect)&&linked);
        rows.push({chokeId:linked.chokepointId,effect,sites});
    }
    return rows;
}
function build(c,reverse=false){
    const {axes,p}=c;
    const scans=axes.routes.map((r,j)=>verify(c,j));
    const reuse=edges(c,scans,reverse);
    const graph=[],details=[];
    const candidateRoutes=axes.routes.map((r,j)=>{
        const [a,b]=r.pair.map(k=>axes.terminals[k]);
        const v=scans[j];
        const {begin,end}=v.legs[0];
        const nodePathIds=[a.nodeId,'wet_'+r.tokens[begin],'wet_'+r.tokens[end-1],b.nodeId];
        const edgePathIds=['out_'+r.id,'lane_'+r.id,'in_'+r.id];
        const wet=v.m.slice(begin,end);
        graph.push({edgeId:edgePathIds[1],fromNodeId:nodePathIds[reverse?2:1],toNodeId:nodePathIds[reverse?1:2],
              waterMacroFootprint:reverse?wet.slice().reverse():wet});
        const reg=regions(c,v),impact=effects(c,r.id);
        const loss=1-r.steps/axes.ticks;
        const fragility=Math.max(loss,...impact.map(x=>x.effect));
        const redundancy=Math.min(...v.reserves.map(z=>z.availability));
        const {historicalImportance,meanEdgeRouteCost}=reuse.values[j];
        assert([fragility,redundancy,historicalImportance].every(M.unit)&&historicalImportance>0);
        const routeMode=net.classifySampledRouteMode(2,1,2);
        details.push({routeId:r.id,mode:routeMode,reserves:v.reserves,loss,impact,legs:v.legs,fold:v.fold,
            changes:v.flips,passageAt:v.exits,profile:r.profile,landfall:r.landfall,window:v.window,
            reachable:r.reachable,price:r.total,wetKm:r.wetKm,km:r.km});
        return {routeId:r.id,fromEndpointId:a.endpointId,toEndpointId:b.endpointId,fromNodeId:a.nodeId,toNodeId:b.nodeId,
            fromReliefRegionId:a.reliefRegionId,toReliefRegionId:b.reliefRegionId,fromContinentId:a.continentId,
            toContinentId:b.continentId,fromIslandGroupId:a.islandGroupId,toIslandGroupId:b.islandGroupId,
            nodePathIds,edgePathIds,regionPathPositions:reg,regionPathIds:reg.map(x=>x[0]),
            intermediateCoastalNodeIds:[...new Set(r.profile.map(k=>c.price.coast[k].id))],
            totalRouteCost:r.total,routeMode,meanEdgeRouteCost,fragility,redundancy,historicalImportance};
    });
    const water={islandPassages:p.passages.filter(v=>v.type==='island_chain_lock'),
        coastalInletPassages:p.passages.filter(v=>v.type==='coastal_inlet')};
    const outputs={macroRoutes:{candidateRoutes,majorRouteEndpoints:axes.terminals},macroCorridors:p.corridors,
        chokepointRecords:p.records,coastalAccessTopology:water,hybridConnectivityGraph:{edges:graph}};
    const basins=C.index(c.g.riverBasins,'riverBasinId');
    const macroRoutes=buildMacroRouteRecords({intermediateOutputs:outputs}).map((row,j)=>{
        // Through accepts spatial waypoints only. Binding also reads explicit hydrology carriers.
        const cells=scans[j].m.filter(k=>c.mesh.body[k]>=0);
        const riverBasinIds=[...new Set(cells.map(k=>'drain_'+c.mesh.drainage[k]))];
        assert(riverBasinIds.length&&riverBasinIds.every(k=>basins.has(k)));
        return {...row,riverBasinIds};
    });
    assert.equal(macroRoutes.length,axes.routes.length);
    for(let j=0;j<macroRoutes.length;++j){
        const r=macroRoutes[j],v=candidateRoutes[j];
        assert.equal(r.routeId,v.routeId);
        assert.equal(r.type,v.routeMode);
        assert.equal(r.fromRegion,v.fromContinentId||v.fromReliefRegionId);
        assert.equal(r.toRegion,v.toContinentId||v.toReliefRegionId);
        assert.notEqual(r.fromRegion,r.toRegion);
        assert.equal(r.baseCost,norm(v.totalRouteCost));
        for(const k of ['historicalImportance','fragility','redundancy'])assert.equal(r[k],v[k]);
        const order=v.regionPathPositions.slice();
        for(const {chokeId,effect,sites} of details[j].impact){
            const leg=details[j].legs[0];
            const location=scans[j].m.slice(leg.begin,leg.end).findIndex(k=>sites.includes(k));
            assert(location>=0);
            if(effect>0)order.push([chokeId,1+(location+1)/(leg.end-leg.begin+1)]);
        }
        assert.deepEqual(r.through,order.sort((a,b)=>a[1]-b[1]).map(a=>a[0]));
    }
    assert.deepEqual(C.m.validateMacroRecordCollections({...c.g,macroRoutes}),[]);
    return {definition,reuse,details,outputs,macroRoutes};
}
module.exports={build,effects,verify,edges,regions,norm};
