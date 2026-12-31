'use strict';
// A separate certificate binds the archival 12-collection projection to the
// candidates. The route projection and all 14 original streams retain their IDs.
const assert=require('node:assert/strict');
const {isDeepStrictEqual:same}=require('node:util');
const C=require('./carriers.cjs');
const S=require('./strategy_owner.cjs');
const F=require('./strategy_context.cjs');
const H=require('./strategy_support.cjs');
const {canonical}=require('./strategy_links.cjs');
const {buildArchipelagoRegionRecords}=C.owner('macro/macro-geography-package-builder.js','buildArchipelagoRegionRecords');
const collections=['plates','continents','reliefRegions','seaRegions','mountainSystems','volcanicZones',
    'climateBands','riverBasins','coastalOpportunityMap','chokepoints','macroRoutes','isolatedZones','archipelagoRegions',
    'strategicRegions'];
function references(x,t){
    const {g}=x,u=t.outputs;
    const addresses={
        Continent:C.index(g.continents,'continentId'),
        RegionalSegment:new Set([...x.isolation.rows.map(r=>r.sourceRegionalSegmentId),
            ...x.continental.segments.map(r=>r.segment)]),
        SeaRegion:C.index(g.seaRegions,'seaRegionId'),
        Route:C.index(g.macroRoutes,'routeId'),
        Corridor:new Set(u.macroCorridors.macroCorridors.map(r=>r.corridorId)),
        Chokepoint:C.index(g.chokepoints,'chokepointId'),
        IsolatedZone:new Set(u.isolatedZones.zones.map(r=>r.zoneId)),
        PeripheryCluster:new Set(u.peripheryClusters.clusters.map(r=>r.clusterId)),
        Archipelago:C.index(g.archipelagoRegions,'archipelagoId')
    };
    for(const v of t.records)for(const [k,space] of Object.entries(addresses)){
        const ids=v['source'+k+'Ids'];
        assert.equal(new Set(ids).size,ids.length);
        for(const id of ids)assert(space.has(id),v.strategicCandidateId+' '+k+' '+id);
    }
    const regionMap=new Map(t.selected.map(v=>[v.recordDraftHints.regionId,v]));
    assert.equal(regionMap.size,t.pack.length);
    return t.pack.map(pack=>{
        const v=regionMap.get(pack.regionId);
        assert.deepEqual(pack,v.recordDraftHints);
        const {strategicCandidateId,candidateScore,dominantDriverIds}=v;
        return {regionId:pack.regionId,strategicCandidateId,candidateScore,dominantDriverIds,
            ...Object.fromEntries(Object.keys(addresses).map(k=>[k,v['source'+k+'Ids']]))};
    });
}
function assemble(x){
    const {c}=x;
    assert.equal(C.hash(x.g),x.edgeReceipt.package);
    const input=canonical(F.sourceContext(x));
    const t=S.run(input);
    const ledger=references(x,t);
    const rows=x.g.archipelagoRegions.map(q=>{
        assert.deepEqual(q.strategicRegionIds,[]);
        const strategicRegionIds=ledger.filter(v=>v.Archipelago.includes(q.archipelagoId)).map(v=>v.regionId).sort();
        return {...q,strategicRegionIds};
    });
    const archipelagoRegions=buildArchipelagoRegionRecords({records:{archipelagoRegions:rows}});
    assert.deepEqual(rows,archipelagoRegions);
    const g={...x.g,archipelagoRegions,strategicRegions:t.pack,validationReport:t.result.validationReport};
    const counts=Object.fromEntries(collections.map(k=>[k,g[k].length]));
    const header={seed:c.u.seed,i:c.u.i,version:S.version,definition:S.definition,
        origin:c.u.origin,W:c.v.w.src.certificate.W,streams:c.v.w.src.certificate.streams,
        parent:x.edgeReceipt.package,edge:C.hash(x.edgeReceipt),continental:C.hash(x.continental.inputs),
        shoreRule:C.hash(F.choose.toString()),input:C.hash(input),all:C.hash(t.records),selected:C.hash(t.selected),
        report:C.hash(t.result),counts,packet:C.hash(g)};
    const proof={...header,ledger,incidence:input.evidence,predicates:t.result.predicateEvidence};
    return {x,input,t,g,proof,header};
}
function verdict(x,g){
    const collections=x.m.validateMacroRecordCollections(g);
    const semantic=x.m.validateMacroGeographyPackage(g,{requireSemanticCompleteness:true});
    const intake=x.p.validatePhase2MacroGeographyPackageIntake({macroGeographyPackage:g});
    return {collections,semantic,intake:{isValid:intake.isValid,issues:intake.issues}};
}
// Compare to a reconstruction from the independent source. A self-supplied digest is not a seal.
function gate(bound){
    const {x}=bound;
    const signed=structuredClone(bound.proof);
    const ref=structuredClone(bound.g);
    return (g,proof)=>{
        assert(same(proof,signed),'wrong strategic origin');
        assert.equal(C.hash(g),signed.packet,'altered macro package');
        assert(same(g,ref),'inexact record');
        const v=verdict(x,g);
        assert.deepEqual(v.collections,[]);
        assert(v.semantic.requireSemanticCompleteness);
        assert.deepEqual(v.semantic.errors,[]);
        assert(v.semantic.isValid);
        assert.deepEqual(v.intake.issues,[]);
        assert(v.intake.isValid&&g.validationReport.isValid);
        return v;
    };
}
function load(out,i){
    const b=assemble(H.load(out,i));
    const receipt=require('./evidence/strategy.json').find(v=>v.i===i);
    assert.deepEqual(b.header,receipt.header);
    assert.equal(C.hash(b.proof),receipt.sha);
    gate(b)(b.g,b.proof);
    return b;
}
module.exports={assemble,references,verdict,gate,load};
