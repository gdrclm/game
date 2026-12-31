'use strict';
// Preserve the material frame and derive the decision support after all route closures.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const E=require('./axis_endpoints.cjs');
const L=require('./archipelago_links.cjs');
const M=require('./route_metric.cjs');
const C=require('./carriers.cjs');
const {sum}=require('./site_binding.cjs');
const W=require('./weather_records.cjs');
const source=file=>fs.readFileSync(join(__dirname,'../../../../js/worldgen/macro',file+'.js'),'utf8');
const profile=source('coastal-opportunity-analyzer');
const lo=profile.indexOf('const thresholdSelectedProfiles =');
const hi=profile.indexOf('const exceptionalCoastalNodes = selectedProfiles.map',lo);
assert(hi>lo&&lo>0);
const selector=profile.slice(lo,hi);
const choose=compileFunction('"use strict";\n'+selector+'return {selectedProfiles,fallbackSelectionApplied};',['clusterProfiles']);
const unique=a=>[...new Set(a)].sort();
const by=L.byKey;

function banks(x){
    const {c,g}=x;
    const projected=W.banks(c.v,c.v.t.storm,c.data.decay);
    assert.deepEqual(projected.rows,g.coastalOpportunityMap);
    const catalog=c.price.coast;
    const available=new Map();
    const rows=g.coastalOpportunityMap.map((r,j)=>{
        const port=catalog[j];
        const high=['harborQualityScore','landingEaseScore','fishingPotentialScore','shoreDefenseScore','inlandLinkBonusScore'];
        assert(high.every(k=>M.unit(r[k]))&&M.unit(r.exceptionalityScore)&&M.unit(r.coastalOpportunityScore));
        assert.equal(port.id,r.coastalNodeId);
        assert.equal(port.access,r.accessComponent);
        const row={...r,seaRegionClusterId:r.seaRegionId,
            highSupportDriverCount:high.filter(k=>r[k]>=.58).length};
        if(port.pick!==null){
            const a=c.u.contacts[port.pick];
            assert(a.ticks[3]>0&&a.profile===j&&port.interval>0);
            available.set(port.id,{...row,transferSteps:a.ticks[3],sourceContact:port.pick});
        }
        return row;
    });
    const clusterProfiles=rows.filter(q=>available.has(q.coastalNodeId)).sort((a,b)=>
        b.exceptionalityScore-a.exceptionalityScore||b.coastalOpportunityScore-a.coastalOpportunityScore||
        a.seaRegionClusterId.localeCompare(b.seaRegionClusterId)||a.coastalNodeId.localeCompare(b.coastalNodeId));
    const {selectedProfiles,fallbackSelectionApplied}=choose(clusterProfiles);
    const exceptionalCoastalNodes=selectedProfiles.map((r,j)=>({...r,nodeRank:j+1,
        selectionMode:fallbackSelectionApplied?'fallback_best_available':'threshold_selected'}));
    return {coastalOpportunityProfile:{outputId:'coastalOpportunityProfile',clusterProfiles},
        exceptionalCoastalNodes:{outputId:'exceptionalCoastalNodes',exceptionalCoastalNodes,fallbackSelectionApplied},
        coastalAccessTopology:{outputId:'coastalAccessTopology',ports:[...available.values()].sort(by('coastalNodeId'))}};
}

function costProof(roads,sites,table){
    const used=new Map();
    for(const a of roads){
        for(let j=a.leg.begin;j<a.leg.end-1;j++){
            if(!sites.includes(a.scan.m[j])&&!sites.includes(a.scan.m[j+1]))continue;
            const key=a.edges[j],item=table.get(key);
            const cost=item.edgeCost.coarseRouteCost;
            assert(item.routeIds.includes(a.id)&&M.unit(cost)&&cost>0);
            const entry={key,km:a.scan.edges[j],score:item.supportScore,cost};
            if(used.has(key))M.close(used.get(key).km,entry.km);
            else used.set(key,entry);
        }
    }
    const parts=[...used.values()].sort(by('key'));
    const {km,edges,sha,score}=L.support(roads,sites,table);
    assert.equal(edges,parts.length);
    assert.equal(sha,C.hash(parts.map(({cost,...q})=>q)));
    const mean=sum(parts.map(v=>v.cost*v.km))/km;
    const peak=Math.max(...parts.map(v=>v.cost));
    assert(M.unit(mean)&&M.unit(peak)&&mean<=peak+1.e-12);
    return {km,edges,score,sha,mean,peak,footprint:parts.map(v=>v.key)};
}

function transport(x,topology){
    const {h,c,g}=x;
    const {routes,lookup}=L.lines(x);
    const edges=C.index(routes,'id'),lines=C.index(c.axes.routes,'id');
    const active=C.index(h.links.coverage.summaries,'id');
    const sites=C.index(x.isolation.rows,'nodeId');
    const banks=C.index(topology.ports,'coastalNodeId');
    const routesById=new Map();
    for(const r of routes){
        const address=active.get(r.id);
        assert.equal(address.usable.steps,r.usable.steps);
        if(!address.usable.steps)continue;
        const segment=id=>sites.get(id).sourceRegionalSegmentId;
        const fromRegionalSegmentId=segment(address.from),toRegionalSegmentId=segment(address.to);
        for(const [j,l] of r.banks.entries()){
            const v=banks.get(l.id);
            assert(v&&v.accessComponent===c.u.cores[c.axes.terminals[lines.get(r.id).pair[j]].index].access);
            assert(v.seaRegionId==='sea_'+r.leg.sea);
        }
        assert(fromRegionalSegmentId&&toRegionalSegmentId&&fromRegionalSegmentId!==toRegionalSegmentId);
        routesById.set(r.id,{...r.row,fromRegionalSegmentId,toRegionalSegmentId,serviceSteps:address.usable.steps});
    }
    const records=C.index(c.p.records.recordLinks,'sourceReferenceId');
    const corridors=C.index(c.p.corridors.macroCorridors,'sourcePassageId');
    const chokes=C.index(g.chokepoints,'chokepointId');
    assert.deepEqual(c.p.records.chokepoints,g.chokepoints);
    const catalog=[],evidence=[];
    const owners=C.index(x.incidence.cuts,'source');
    for(const p of c.p.passages.slice().sort(by('passageId'))){
        const id=p.passageId;
        const q=corridors.get(id),record=records.get(id),choke=chokes.get(record.chokepointId);
        assert.equal(choke.type,p.type);
        assert.deepEqual(p.routeIds,q.supportingRouteIds);
        assert.deepEqual(p.corridorIds,[q.corridorId]);
        assert.equal(p.seaRegionIds.length,1);
        assert.deepEqual(p.seaRegionIds,choke.adjacentRegions);
        const hits=[],zero=[];
        for(const row of q.dependenceSampleRows){
            const r=edges.get(row.routeId);
            const obs=r.impact.find(t=>t.chokeId===choke.chokepointId);
            assert.equal(obs.effect,row.blockedWithoutCorridor?1:row.relativeDetourPenalty);
            assert.deepEqual(obs.sites,p.restrictedCellIndices);
            assert.equal(p.seaRegionIds[0],'sea_'+r.leg.sea);
            if(!obs.effect||!r.usable.steps)zero.push(r.id);
            else hits.push(r);
        }
        assert.deepEqual(unique(hits.map(r=>r.id).concat(zero)),p.routeIds.slice().sort());
        const ids=hits.map(r=>r.id).sort();
        const ports=unique(hits.flatMap(r=>r.banks.map(v=>v.id)));
        assert(ports.every(id=>banks.has(id)));
        const link={id,passage:p.type,choke:choke.chokepointId,corridor:q.corridorId,zero,ids,ports,
            sea:p.seaRegionIds[0],owners:[],address:p.restrictedCellIndices};
        evidence.push(link);
        if(!hits.length)continue;
        const audit=costProof(hits,p.restrictedCellIndices,lookup);
        if(p.type==='island_chain_lock'){
            const owner=owners.get(id);
            assert.equal(owner.receipt.sha,audit.sha);
            assert.deepEqual(ids,owner.effects.map(v=>v.routeId));
            link.owners.push(owner.group);
        }else assert.equal(p.type,'coastal_inlet');
        link.prices=audit;
        assert(q.routeMode==='sea_only'&&q.transitionEdgeCount===0);
        const part={corridorId:q.corridorId,sourcePassageId:id,routeMode:q.routeMode,transitionEdgeCount:q.transitionEdgeCount,
            corridorEdgeIds:audit.footprint,edgeCount:audit.edges,sourceCoastalNodeIds:ports,
            supportingRouteIds:ids,sampledRouteCount:ids.length,meanEdgeRouteCost:audit.mean,
            peakEdgeRouteCost:audit.peak,supportScore:audit.score,sourceChokepointIds:[link.choke],
            sourceSeaRegionIds:p.seaRegionIds.slice(),structureFragilityScore:q.structureFragilityScore,
            routeDependenceScore:q.routeDependenceScore,alternativeSupportScore:q.alternativeSupportScore,
            mandatoryCorridor:q.mandatoryCorridor,redundantCorridor:q.redundantCorridor,brittleCorridor:q.brittleCorridor};
        for(const k of ['structureFragilityScore','routeDependenceScore','alternativeSupportScore'])assert(M.unit(part[k]));
        catalog.push(part);
    }
    assert.equal(evidence.length,chokes.size);
    return {evidence,macroRoutes:{outputId:'macroRoutes',candidateRoutes:[...routesById.values()].sort(by('routeId'))},
        macroCorridors:{outputId:'macroCorridors',macroCorridors:catalog.sort(by('corridorId'))}};
}
function macroZones(x){
    const clusters=x.islandSource.peripheryClusters.clusters;
    const macroZones=x.archipelago.evidence.map(q=>{
        const linkedIsolatedZoneIds=q.n.linkedIsolatedZones.slice().sort();
        const linkedPeripheryClusterIds=clusters.filter(z=>z.isolatedZoneIds.some(k=>linkedIsolatedZoneIds.includes(k)))
            .map(r=>r.clusterId).sort();
        return {...q.m,...q.row,macroCorridorIds:unique(q.sections.map(s=>s.corridorId)),
            linkedChokepointIds:q.row.chokepointIds.slice(),linkedIsolatedZoneIds,linkedPeripheryClusterIds,
            roleSeedHints:q.hint};
    });
    return {outputId:'archipelagoMacroZones',macroZones:macroZones.sort(by('archipelagoId'))};
}
function sourceContext(x){
    const {g,c}=x;
    const coast=banks(x);
    const {evidence,...routes}=transport(x,coast.coastalAccessTopology);
    const {work}=E.substrate(c);
    const continentSummaries=g.continents.map(t=>{
        const k=+t.continentId.slice('body_'.length);
        const q=work.get(k);
        assert(q&&c.u.bodies[k].isMain);
        return {continentId:t.continentId,cellCount:c.u.bodies[k].area,...q.continentClimateSummary};
    }).sort(by('continentId'));
    const seaRegionClusters=g.seaRegions.map(r=>{
        const m=c.v.t.basins.find(t=>'sea_'+t.anchor===r.seaRegionId);
        assert(m&&m.cells>0);
        return {...r,cellCount:m.cells};
    }).sort(by('seaRegionId'));
    return {worldBounds:g.worldBounds,evidence,intermediateOutputs:{
        ...x.continental.inputs,...coast,...routes,chokepointRecords:c.p.records,...x.islandSource,
        archipelagoMacroZones:macroZones(x),
        regionalClimateSummaries:{outputId:'regionalClimateSummaries',continentSummaries},
        seaRegionClusters:{outputId:'seaRegionClusters',seaRegionClusters}}};
}
module.exports={sourceContext,banks,macroZones,transport,source,costProof,unique,by,choose};
