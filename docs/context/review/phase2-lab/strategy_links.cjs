'use strict';
// A sea section has a direct incidence matrix. Sharing an island family is
// insufficient. The untouched joint states and closure prices live upstream.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const F=require('./strategy_context.cjs');
const {unique,by}=F;
const sets={
    continentalCohesionSummaries:{continentSummaries:'continentId'},
    corePotentialAnalysis:{continentSummaries:'continentId',segmentPotentials:'regionalSegmentId'},
    fracturedPeripheryAnalysis:{continentSummaries:'continentId',segmentPeripheries:'regionalSegmentId'},
    regionalClimateSummaries:{continentSummaries:'continentId'},
    seaRegionClusters:{seaRegionClusters:'seaRegionId'},
    coastalAccessTopology:{ports:'coastalNodeId'},
    coastalOpportunityProfile:{clusterProfiles:'coastalNodeId'},
    exceptionalCoastalNodes:{exceptionalCoastalNodes:'coastalNodeId'},
    macroRoutes:{candidateRoutes:'routeId'},
    macroCorridors:{macroCorridors:'corridorId'},
    chokepointRecords:{chokepoints:'chokepointId',recordLinks:'chokepointId'},
    archipelagoMacroZones:{macroZones:'archipelagoId'},
    isolatedZones:{zones:'zoneId'},peripheryClusters:{clusters:'clusterId'}
};
function canonical(input){
    const u={...input.intermediateOutputs};
    for(const [packet,fields] of Object.entries(sets)){
        const part=u[packet]={...u[packet]};
        for(const [field,key] of Object.entries(fields)){
            const rows=part[field];
            assert(Array.isArray(rows));
            if(rows.length)C.index(rows,key);
            part[field]=rows.slice().sort(by(key));
        }
    }
    return {...input,evidence:input.evidence.slice().sort(by('id')),intermediateOutputs:u};
}
function direct(input) {
    const u=input.intermediateOutputs;
    const intervals=C.index(input.evidence,'choke');
    const routes=C.index(u.macroRoutes.candidateRoutes,'routeId');
    const ports=C.index(u.coastalAccessTopology.ports,'coastalNodeId');
    const corridors=new Map(u.macroCorridors.macroCorridors.map(v=>[v.corridorId,v]));
    const points=C.index(u.chokepointRecords.chokepoints,'chokepointId');
    assert.equal(points.size,intervals.size);
    assert.equal(points.size,u.chokepointRecords.recordLinks.length);
    const recordLinks=u.chokepointRecords.recordLinks.map(q=>{
        const w=intervals.get(q.chokepointId);
        assert(w&&w.id===q.sourceReferenceId&&w.passage===q.type);
        const point=points.get(q.chokepointId);
        assert.equal(point.type,w.passage);
        assert.deepEqual(point.adjacentRegions,[w.sea]);
        assert.deepEqual(w.ids,unique(w.ids));
        assert(w.ids.every(id=>!w.zero.includes(id)&&routes.get(id)?.serviceSteps>0));
        assert.deepEqual(w.owners,unique(u.archipelagoMacroZones.macroZones.filter(
            z=>z.linkedChokepointIds.includes(w.choke)).map(z=>z.archipelagoId)));
        const edge=corridors.get(w.corridor);
        if(w.ids.length){
            assert(edge&&edge.sourcePassageId===w.id&&w.address.length);
            assert.deepEqual(edge.sourceChokepointIds,[w.choke]);
            assert.deepEqual(edge.sourceSeaRegionIds,[w.sea]);
            assert.deepEqual(edge.sourceCoastalNodeIds,w.ports);
            assert(w.ports.length>=2&&w.ports.every(id=>ports.get(id)?.transferSteps>0));
            assert.deepEqual(edge.supportingRouteIds,w.ids);
            assert.equal(edge.sampledRouteCount,w.ids.length);
            assert.equal(edge.edgeCount,w.prices.edges);
            assert.deepEqual(edge.corridorEdgeIds,w.prices.footprint);
            assert.equal(edge.supportScore,w.prices.score);
            assert.equal(edge.meanEdgeRouteCost,w.prices.mean);
            assert.equal(edge.peakEdgeRouteCost,w.prices.peak);
            corridors.delete(w.corridor);
        }else assert(!edge&&!w.ports.length&&!w.prices);
        return {...q,measuredRouteIds:w.ids,measuredCorridorIds:edge?[w.corridor]:[]};
    });
    assert.equal(corridors.size,0);
    return {...input,intermediateOutputs:{...u,chokepointRecords:{...u.chokepointRecords,recordLinks}}};
}
module.exports={sets,canonical,direct};
