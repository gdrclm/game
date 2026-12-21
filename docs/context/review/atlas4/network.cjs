'use strict';
// Length-only intervention using existing route and choke owners. Operational
// costs remain null without complete independent climate/shore source fields.
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {session}=require('./private-owner.cjs');
const {owner}=session();
const net=owner('macro/connectivity-graph-builder.js',
    'computeHybridEdgeRouteCost,analyzeCorridorDependence,buildHybridAdjacency,sampleRouteBetweenEndpoints,MAX_MAJOR_ROUTE_ENDPOINTS');
const analyzer=owner('macro/chokepoint-analyzer.js','buildMeasuredPassageCandidates,materializeChokepointRecordOutput');
const validation=owner('macro/macro-validation-and-rebalance.js','evaluateChokeValue,FAIL_THRESHOLD');
const marine=owner('macro/marine-route-geometry.js','measureMarinePathWeather');
const {physical,ports,endpoints:ids,closures=[],step,sea,macroSeed}=JSON.parse(readFileSync(0,'utf8'));
assert(ids.length<=net.MAX_MAJOR_ROUTE_ENDPOINTS);
const portById=new Map(ports.map(r=>[r.id,r]));
assert.equal(portById.size,ports.length);
const seen=new Set();
const diagonal=step*Math.hypot(256,128);
const edges=physical.map(({id,a,b,kind,km})=>{
    assert(!seen.has(id)&&a!==b&&km>0&&Number.isFinite(km));
    seen.add(id);
    const lane=kind==='sea';
    const transitionEdge=kind==='landing';
    const land=kind==='land';
    assert(lane||transitionEdge||land);
    return {edgeId:id,fromNodeId:a,toNodeId:b,km,edgeType:lane?'navigable_sea_lane':
        transitionEdge?'land_sea_transition':'coastal_terminal_attachment',
        seaGraphEdge:lane,landGraphEdge:land,transitionEdge};
});
const byEdge=new Map(edges.map(v=>[v.edgeId,v]));
function neutral(edge,km=edge.km) {
    const distanceRatio=km/diagonal;
    const cost=net.computeHybridEdgeRouteCost({...edge,distanceRatio,
        coarseConnectivityStrength:Math.max(0,1-distanceRatio)});
    assert(Number.isFinite(cost.coarseRouteCost));
    if(edge.seaGraphEdge)assert(Number.isFinite(cost.traversalCost));
    return cost;
}
const majorRouteEndpoints=ids.map(nodeId=>({endpointId:nodeId,nodeId}));
const edgeCosts=edges.map(e=>neutral(e));
const adjacency=net.buildHybridAdjacency({edges},{edgeCosts});
const candidateRoutes=[];
for(const [i,from] of majorRouteEndpoints.entries()){
    for(const to of majorRouteEndpoints.slice(i+1)){
        const route=net.sampleRouteBetweenEndpoints(from,to,adjacency);
        if(!route)continue;
        const {edgePathIds:path,nodePathIds:nodes}=route;
        assert.equal(path.length+1,nodes.length);
        const movements=path.map((id,j)=>{
            const edge=byEdge.get(id);
            assert([nodes[j],nodes[j+1]].every(k=>k===edge.fromNodeId||k===edge.toNodeId));
            return edge;
        });
        const land=movements.filter(r=>r.landGraphEdge).length;
        const seaCount=movements.filter(r=>r.seaGraphEdge).length;
        const changes=movements.filter(r=>r.transitionEdge).length;
        if(seaCount)assert(changes>=2&&changes%2===0);
        candidateRoutes.push({...route,routeId:'route_'+from.nodeId+'_'+to.nodeId,
            land,changes,sea:seaCount,km:movements.reduce((s,v)=>s+v.km,0)});
    }
}
const macroCorridors=[];
const surveys={island_chain_lock:[],coastal_inlet:[],narrow_strait:[]};
const diagnostics=[];
const effectsSeen=new Set();
for(const closure of closures) {
    const affectedEdgeIds=new Set(),blockedEdgeIds=new Set(),detourCosts=new Map();
    for(const [id,km] of Object.entries(closure.edges)){
        const edge=byEdge.get(id);
        assert(edge.seaGraphEdge);
        if(km!==null){
            assert(Number.isFinite(km)&&km>=edge.km-1e-8);
            detourCosts.set(id,neutral(edge,km));
        }else blockedEdgeIds.add(id);
        affectedEdgeIds.add(id);
    }
    const edge=byEdge.get(closure.edge);
    assert(edge.seaGraphEdge&&affectedEdgeIds.has(edge.edgeId));
    const nodes=[edge.fromNodeId,edge.toNodeId];
    const corridorId='corridor_'+closure.id;
    const corridor={corridorId,corridorEdgeIds:[edge.edgeId],edgeCount:1,
        corridorNodeIds:nodes,anchorNodeIds:nodes,routeMode:'sea_only',transitionEdgeCount:0,
        peakEdgeRouteCost:neutral(edge).coarseRouteCost};
    const dep=net.analyzeCorridorDependence(corridor,{candidateRoutes,majorRouteEndpoints},
        {edges},{edgeCosts},{blockedEdgeIds,affectedEdgeIds,detourCosts});
    const affected=candidateRoutes.filter(q=>q.edgePathIds.some(k=>affectedEdgeIds.has(k)));
    assert.equal(dep.affectedRouteCount,affected.length);
    assert(affected.length>0);
    // Compare route price and physical length after closure. A different port
    // remains an option; a lost lane need not imply loss of its hybrid route.
    const rows=dep.dependenceSampleRows.map(sample=>{
        const old=affected.find(v=>v.routeId===sample.routeId);
        assert(old);
        const path=sample.alternativeEdgePathIds;
        assert.equal(sample.blockedWithoutCorridor,!path);
        const distance=path?.reduce((sum,k)=>{
            assert(!blockedEdgeIds.has(k));
            return sum+(closure.edges[k]??byEdge.get(k).km);
        },0);
        return {route:sample.routeId,before:old.totalRouteCost,after:sample.alternativeRouteCost,
            km:old.km,alternativeKm:distance??null,
            otherPath:path?JSON.stringify(old.edgePathIds)!==JSON.stringify(path):null};
    });
    const effects=rows.filter(v=>v.after===null||v.after>v.before).map(v=>v.route).sort();
    const key=effects.join(',');
    const independent=closure.permitted&&key.length>0&&!effectsSeen.has(key);
    diagnostics.push({id:closure.id,independent,rows});
    if(!independent)continue;
    effectsSeen.add(key);
    macroCorridors.push({corridorId,sourcePassageId:closure.id,...dep});
    const survey=surveys[closure.type];
    assert(survey);
    survey.push({passageId:closure.id,surveyMode:'active_route_transect',
        cellIndex:closure.cell,widthCells:closure.width/step,travelCells:edge.km/step,
        bypassTravelCells:blockedEdgeIds.has(edge.edgeId)?null:closure.edges[edge.edgeId]/step,
        routeIds:affected.map(v=>v.routeId),corridorIds:[corridorId],seaEdgeId:edge.edgeId,
        seaRegionIds:['sea_'+sea],...(closure.family&&{islandGroupId:closure.family})});
}
const measure=type=>analyzer.buildMeasuredPassageCandidates(surveys[type],
    {macroCorridors},{width:256,height:128},type);
const {chokepointRecordOutput:out}=analyzer.materializeChokepointRecordOutput(
    {macroSeed,worldBounds:{width:256,height:128}},
    {candidates:[...measure('coastal_inlet'),...measure('narrow_strait')]},
    {candidates:measure('island_chain_lock')});
assert.deepEqual(out.deferredChokepointDrafts,[]);
assert.deepEqual(out.recordLinks.map(x=>x.sourceReferenceId).sort(),
    diagnostics.filter(r=>r.independent).map(r=>r.id).sort());
const result=validation.evaluateChokeValue({chokepointRows:out.chokepoints});
assert.equal(validation.FAIL_THRESHOLD,.3);
assert.throws(()=>marine.measureMarinePathWeather([],[-1],{}),/requires aligned/);
process.stdout.write(JSON.stringify({candidateRoutes,diagnostics,macroCorridors,
    links:out.recordLinks.map(r=>[r.chokepointId,r.sourceReferenceId]),chokepoints:out.chokepoints,
    costs:edgeCosts.map(c=>[c.edgeId,c.traversalCost??c.coarseRouteCost]),
    usefulness:{...result,minimum:validation.FAIL_THRESHOLD,
        passes:result.score>=validation.FAIL_THRESHOLD,strict:null,
        scope:'conditional length-only intervention, no weather or disputed-region inference'},
    measuredWeatherRejected:true,operationalCost:null}));
