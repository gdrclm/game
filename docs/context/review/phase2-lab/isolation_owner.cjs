'use strict';
// Preserve the isolation owner's functions. Substitute a verified temporal search for the static graph.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const P=require('./axis_price.cjs');
const A=require('./supply_keys.cjs');
const L=require('./supply_binding.cjs');
const F=require('./isolation_access.cjs');
const S=require('./route_survey.cjs');

const path='macro/isolation-periphery-analyzer.js';
const fns=C.owner(path,'normalizeString,getHybridNodeAnchorPoint,resolveNodeCorePotential,clampUnitInterval,normalizeNumber,normalizeInteger,roundValue,getNestedValue,sampleScalarFieldAtNormalizedPoint,selectDominantDriverIds,classifyIsolationScore,uniqueStrings');
const owner=C.owner(path,'buildRouteCoverageLookup,buildCorridorExposureLookup,buildChokepointExposureLookup,buildIsolatedZonesOutput,buildPeripheryClustersOutput');
const packaging=C.owner('macro/macro-geography-package-builder.js','buildIsolatedZonePackageLayer');
const text=fs.readFileSync(join(__dirname,'../../../../js/worldgen',path),'utf8');
const begin=text.indexOf('const nodeRows = hybridNodes.map(',text.indexOf('function buildNodeIsolationRows('));
const end=text.indexOf('const projectableAdjacency =',begin);
assert(begin>=0&&end>begin);
const script=text.slice(begin,end);
const definition=C.hash(script);
const compute=compileFunction('"use strict";\n'+script+'return nodeRows;',
    [...Object.keys(fns),'hybridNodes','nodePressureLookup','corridorExposureLookup','chokepointExposureLookup',
     'corePotentialLookup','rawDistances','normalizedDistanceDenominator','climateStressField','stormCorridorField',
     'coastalDecayBurdenField','routeCoverageLookup','routeCoverageMax','coreAnchorNodeIds'],{filename:path+'#measured-core'});
const version='lab-spherical-isolation-1';

function link(x){
    const {c,b}=x;
    const hybridNodes=A.nodes(c);
    // An actual contact in the anchor cell is required. Retain every measured bank separately.
    const banks=new Map();
    for(const q of c.u.contacts){
        assert(q.ticks.length===4);
        const t=M.clock(F.both(F.live(c,q.land),F.live(c,q.water)),c.cells.ticks).steps;
        if(!t)continue;
        const dst=c.price.coast[q.profile];
        const list=banks.get(q.land)||new Map();
        const key=dst.id;
        list.set(key,{id:key,access:dst.access,km:(list.get(key)?.km||0)+q.width,sea:dst.sea});
        banks.set(q.land,list);
    }
    const contacts=hybridNodes.map((q,k)=>{
        const u=c.u.cores[k];
        const sites=[...(banks.get(u.cell)||new Map()).values()].filter(a=>a.access===u.access)
            .sort((a,b)=>b.km-a.km||a.id.localeCompare(b.id));
        if(sites.length)q.sourceCoastalNodeId=sites[0].id;
        assert(q.reliefRegionId==='relief_'+u.rock&&c.mesh.rock[u.cell]===u.rock);
        return sites;
    });
    const coverage=F.lines(x);
    const routes=C.index(coverage.summaries,'id');
    const passages=C.index(c.p.records.recordLinks,'sourceReferenceId');
    const corridors=C.index(c.p.corridors.macroCorridors,'sourcePassageId');
    const links=C.index(b.details,'routeId');
    const segments=C.index(hybridNodes,'nodeId');
    const corridorData=[],recordLinks=[],evidence=[];
    for(const v of c.p.passages){
        const ch=passages.get(v.passageId);
        const q=corridors.get(v.passageId);
        assert(ch&&q&&v.corridorIds.includes(q.corridorId));
        const affected=new Set();
        for(const row of q.dependenceSampleRows){
            const r=routes.get(row.routeId);
            const effect=links.get(row.routeId).impact.find(p=>p.chokeId===ch.chokepointId);
            assert(r&&effect&&M.unit(effect.effect));
            assert.equal(effect.effect,row.blockedWithoutCorridor?1:row.relativeDetourPenalty);
            if(effect.effect===0||!r.usable.steps)continue;
            for(const id of [r.from,r.to]){
                assert(segments.has(id));
                affected.add(id);
                evidence.push({nodeId:id,routeId:r.routeId,chokepointId:ch.chokepointId,
                    corridorId:q.corridorId,penalty:effect.effect});
            }
        }
        // Incidence for the isolation consumer only. The physical locations remain at sea.
        if(!affected.size)continue;
        const corridorNodeIds=[...affected].sort();
        for(const key of ['routeDependenceScore','alternativeSupportScore','structureFragilityScore'])assert(M.unit(q[key]));
        for(const key of ['controlValue','tradeDependency','bypassDifficulty','collapseSensitivity'])
            assert(M.unit(ch.sourceCandidateMetrics[key]));
        corridorData.push({...q,corridorNodeIds});
        recordLinks.push({...ch,adjacentRegions:corridorNodeIds.map(k=>segments.get(k).sourceRegionalSegmentId)});
    }
    const adjacency=new Map();
    const nodesByAccess=new Map(c.u.cores.map(u=>[u.access,u]));
    for(const q of c.u.cores){
        const peers=q.adjacent.map(k=>{
            const v=nodesByAccess.get(k);
            assert(v&&v.body===q.body&&v.adjacent.includes(q.access));
            return hybridNodes[v.index].nodeId;
        });
        adjacency.set(hybridNodes[q.index].nodeId,peers.sort());
    }
    return {coverage,hybridNodes,contacts,adjacency,evidence,corridorData,recordLinks};
}
function bundle(x){
    const {c,b}=x;
    const {row:places}=P.inputs(c);
    const links=link(x);
    const {hybridNodes,corridorData,recordLinks}=links;
    const coverage=owner.buildRouteCoverageLookup({candidateRoutes:links.coverage.projections});
    const corridors=owner.buildCorridorExposureLookup({macroCorridors:corridorData});
    const chokes=owner.buildChokepointExposureLookup({recordLinks});
    const field=values=>({width:256,height:128,size:M.N,values});
    const climate=field(places.map(z=>z.wet?null:z.thermal));
    const wear=field(c.data.decay);
    const wind=field(c.v.t.storm);
    const pressure=new Map();
    for(const [k,q] of hybridNodes.entries()){
        const {cell}=c.u.cores[k];
        const v=places[cell];
        assert(!v.wet&&[v.thermal,v.storm,v.wear,q.corePotentialScore,q.meanInteriorPassability].every(M.unit));
        const a=fns.getHybridNodeAnchorPoint(q);
        assert.equal(Math.round(a.x*255)+256*Math.round(a.y*127),cell);
        const p=P.pressure(v,q);
        assert(M.unit(p.routePressureScore)&&p.nodeId===q.nodeId);
        pressure.set(q.nodeId,p);
    }
    return {links,coverage,corridors,chokes,climate,wear,wind,pressure};
}
function project(x,h,mode='annual',observe){
    assert(['annual','instant','best','noIncidence','paired','withdrawal'].includes(mode));
    const {c,g,delivery:d}=x;
    const {links,coverage,corridors,chokes,climate,wind,wear,pressure}=h;
    const {hybridNodes,adjacency,contacts}=links;
    const xs=mode==='withdrawal'?d.withdrawalRows:mode==='paired'?d.baseline:d.results;
    const den=['withdrawal','paired'].includes(mode)?
        Math.max(d.summary.denominator,d.summary.withdrawalDenominator):d.summary.denominator;
    const index=['instant','best'].includes(mode)?mode:'equivalent';
    const distances=new Map();
    for(const [k,n] of hybridNodes.entries()){
        const a=xs[k];
        assert(M.unit(a[index]));
        distances.set(n.nodeId,a.amount===null?Infinity:den*a[index]);
    }
    const ids=d.rows.goals.filter(k=>mode!=='withdrawal'||k!==d.rows.withdrawal).map(k=>hybridNodes[k].nodeId);
    const local=mode==='noIncidence';
    const rows=compute(...Object.values(fns),hybridNodes,pressure,local?new Map():corridors,
        local?new Map():chokes,new Map(),distances,den,climate,wind,wear,coverage,Math.max(1,coverage.maxCount),ids);
    assert.equal(rows.length,xs.length);
    for(const [k,v] of rows.entries()){
        const u=c.u.cores[k];
        assert([climate,wear,wind].every(field=>field.size===M.N&&field.values.length===M.N&&M.unit(field.values[u.cell])));
        assert.equal(v.nodeId,c.price.cores[k].id);
        assert.equal(v.climateStress,fns.roundValue(climate.values[u.cell]));
        assert.equal(v.coastalDecayBurden,fns.roundValue(wear.values[u.cell]));
        assert.equal(v.stormExposure,fns.roundValue(wind.values[u.cell]));
        assert.equal(v.distanceFromCore,fns.roundValue(xs[k][index]));
        assert.equal(v.routePressureScore,fns.roundValue(pressure.get(v.nodeId).routePressureScore));
        assert(v.projectable);
        // Keep physical prices apart from the integrated index (unreachable instants have no price).
        v.coreTravelCost=xs[k].amount;
        v.availableSteps=xs[k].clock.steps;
        v.exposureSteps=c.cells.ticks;
        if(!local){
            const hits=links.evidence.filter(q=>q.nodeId===v.nodeId);
            assert.deepEqual(new Set(v.supportingCorridorIds),new Set(hits.map(a=>a.corridorId)));
            assert.deepEqual(new Set(v.supportingChokepointIds),new Set(hits.map(a=>a.chokepointId)));
        }
    }
    const context={nodeRows:rows,projectableAdjacency:adjacency,worldBounds:g.worldBounds};
    const sources=['macroRoutes','macroCorridors','chokepointRecords','corePotentialAnalysis','climateStressField',
                  'stormCorridorField','coastalDecayBurdenField','simultaneousAccess'];
    const flags=Object.fromEntries(sources.map(k=>[k,true]));
    const out=owner.buildIsolatedZonesOutput(context,sources,flags);
    const clusters=owner.buildPeripheryClustersOutput(context,out,sources,flags);
    // The historical singleton fallback is not evidence that a spherical zone qualifies.
    if(out.output.summary.fallbackUsed||clusters.summary.fallbackUsed)
        return {rows,insufficient:true,isolatedZones:[],clusters:[],mapping:[]};
    if(observe)observe({isolatedZones:out.output,peripheryClusters:clusters});
    const packet=packaging.buildIsolatedZonePackageLayer({intermediateOutputs:{
        isolatedZones:out.output,hybridConnectivityGraph:{nodes:hybridNodes}}});
    const byId=new Map(rows.map((q,k)=>[q.nodeId,k]));
    const relief=C.index(g.reliefRegions,'reliefRegionId');
    const sea=C.index(g.seaRegions,'seaRegionId');
    const mapping=[];
    for(const z of packet){
        const ks=z.nodeIds.map(id=>byId.get(id));
        const regions=ks.map(k=>c.u.cores[k].cells);
        const cells=[...new Set(regions.flat())].sort((a,b)=>a-b);
        const direct=[...new Set(ks.flatMap(k=>contacts[k].map(a=>a.sea)))].sort();
        const rocky=[...new Set(cells.map(j=>'relief_'+c.mesh.rock[j]))].sort();
        assert(z.reliefRegionIds.every(r=>rocky.includes(r)));
        for(const id of rocky)assert(relief.has(id));
        for(const id of direct)assert(sea.has(id));
        z.seaRegionIds=direct;
        z.reliefRegionIds=rocky;
        mapping.push({id:z.zoneId,ks,cells});
    }
    return {rows,insufficient:false,isolatedZones:packet,clusters:clusters.clusters,mapping};
}
function build(x,observe){
    const h=bundle(x);
    const a=project(x,h,'annual',observe);
    assert(!a.insufficient,'no measured threshold crossing');
    const g={...x.g,isolatedZones:a.isolatedZones};
    return {...x,g,isolation:a,h};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    for(const i of (args.length?args.map(Number):[5,6,10,11])){
        const x=build(L.load(out,i)),{isolation:a,h}=x;
        console.log(i,a.rows.length,a.isolatedZones.length,a.clusters.length,h.links.evidence.length,S.gate(x).missing);
    }
}
module.exports={build,project,bundle,link,definition,version};
