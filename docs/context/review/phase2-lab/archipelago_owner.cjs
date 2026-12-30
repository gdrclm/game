'use strict';
// A lab-only projection of measured geography. None of the production owners are replaced.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const core=require('../atlas4/core.cjs');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const {sum}=require('./site_binding.cjs');
const L=require('./archipelago_links.cjs');
const path='macro/archipelago-significance-generator.js';
const version='lab-archipelago-significance-1';
const owner=C.owner(path,'buildArchipelagoRoleSeedHints,computeLinkedIsolationSignals,computeArchipelagoSignificanceMetrics,roundValue');
const fns=C.owner(path,'clampUnitInterval,uniqueStrings,roundValue,normalizeString,computeAverageUnit,selectTopWeightIds');
const {buildArchipelagoRegionRecords}=C.owner('macro/macro-geography-package-builder.js','buildArchipelagoRegionRecords');
const source=fs.readFileSync(join(__dirname,'../../../../js/worldgen',path),'utf8');
const start=source.indexOf('function computeArchipelagoSignificanceMetrics(');
const end=source.indexOf('function buildArchipelagoRoleSeedHints(',start);
assert(start>0&&end>start);
const base=source.slice(start,end);
const before='roundValue(1 - computeAverageUnit(routeRows.map((routeRow) => routeRow.meanEdgeRouteCost), 0))';
const observe='clampUnitInterval(macroZone.detectionConfidence, 0)';
assert.equal(base.split(before).length,2);
assert.equal(base.split(observe).length,2);
const script=base.replace(before,'roundValue(supportContext.directService)')
    .replace(observe,'supportContext.localWater');
const definition=C.hash([script,source]);
const compute=compileFunction('"use strict";\n'+script+'return computeArchipelagoSignificanceMetrics;',
    Object.keys(fns),{filename:path+'#measured-islands'})(...Object.values(fns));

const unique=a=>[...new Set(a)].sort();
const meanMeasures=['weatherAdjustedIsolation','lossInCollapseLikelihood','peripheryScore','autonomousSurvivalScore'];
function nodes(d,g){
    const members=new Set(g.members);
    const cores=d.cores.filter(u=>members.has(u.body)).sort((a,b)=>a.index-b.index);
    assert.deepEqual(new Set(cores.map(u=>u.body)),members,'missing bank origin on member');
    const ids=new Set(cores.map(v=>v.index));
    assert(ids.size===cores.length&&cores.length>0);
    const items=cores.map(u=>{
        const entry=d.nodes[u.index];
        assert(entry.projectable&&entry.sourceRegionalSegmentId==='access_'+u.access&&u.cellTime>0);
        assert(meanMeasures.every(k=>M.unit(entry[k])));
        return {id:entry.nodeId,body:u.body,weight:u.cellTime,entry};
    });
    const total=sum(items.map(t=>t.weight));
    const measured=Object.fromEntries(meanMeasures.map(k=>[k,sum(items.map(v=>v.weight*v.entry[k]))/total]));
    const linkedIsolatedZones=d.zones.filter(z=>z.ks.some(k=>ids.has(k))).map(z=>z.id).sort();
    assert.equal(unique(linkedIsolatedZones).length,linkedIsolatedZones.length);
    // Area-time is counted once. Zones and clusters summarize these same cells.
    const isolation=owner.computeLinkedIsolationSignals({linkedNodeRows:[measured]});
    return {linkedIsolatedZones,isolation,origins:items.map(({id,body,weight})=>({id,body,weight})),total};
}
function transport(d,g){
    const routes=d.routes.length?C.index(d.routes,'id'):new Map();
    const cuts=d.cuts.filter(q=>q.group===g.id).sort(L.byKey('source'));
    const direct=[],sections=[];
    for(const r of routes.values()){
        assert.equal(r.id,r.row.routeId);
        assert.equal(r.banks.length,2);
        for(const z of r.banks){
            const measured=g.sea===r.sea&&g.members.includes(z.body);
            assert.equal(z.group===g.id,measured,'wrong sea or island');
            if(measured&&r.steps){
                assert(r.row.intermediateCoastalNodeIds.includes(z.id));
                direct.push({routeId:r.id,bank:z.id,landfall:z.landfall,contact:z.contact,steps:r.steps});
            }
        }
    }
    direct.sort((a,b)=>L.byKey('routeId')(a,b)||a.landfall-b.landfall);
    for(const q of cuts){
        const {owners,receipt,choke,corridor,effects}=q;
        assert(owners.length>0&&owners.every(k=>g.members.includes(k)));
        assert(choke.type==='island_chain_lock'&&choke.adjacentRegions.includes(g.physical.primarySeaRegionId));
        assert(corridor.sourcePassageId===q.source&&corridor.supportScore===receipt.score);
        assert(receipt.km>0&&receipt.edges>0&&M.unit(receipt.score));
        const affected=effects.map(t=>{
            const r=routes.get(t.routeId);
            assert(r&&r.steps>0&&r.steps===t.steps&&r.sea===g.sea&&t.dependence>0&&M.unit(t.dependence));
            const test=corridor.dependenceSampleRows.find(v=>v.routeId===r.id);
            assert.equal(test.blockedWithoutCorridor?1:test.relativeDetourPenalty,t.dependence);
            return r.id;
        });
        assert(affected.length>0&&unique(affected).length===affected.length);
        sections.push({id:q.source,chokeId:choke.chokepointId,corridorId:corridor.corridorId,owners,
            affected:unique(affected),edges:receipt});
    }
    assert.equal(unique(sections.map(v=>v.id)).length,sections.length);
    const routeIds=unique(direct.map(t=>t.routeId).concat(sections.flatMap(v=>v.affected)));
    const chokeIds=unique(sections.map(v=>v.chokeId));
    assert.equal(chokeIds.length,cuts.length);
    const routeRows=routeIds.map(id=>routes.get(id).row);
    assert(routeRows.every(r=>M.unit(r.meanEdgeRouteCost)&&['marine_assisted','coastal_transfer','sea_only'].includes(r.routeMode)));
    const inputs={routeRows,corridorRows:cuts.map(v=>v.corridor),linkedChokepointRows:cuts.map(v=>v.choke),
                  linkedChokepointIds:chokeIds};
    return {direct,sections,routeIds,chokeIds,inputs};
}

function project(g,t,n,maritime){
    assert(M.unit(maritime));
    const {physical:h,evidence:e}=g;
    M.close(e.active,e.possible*e.windows);
    assert([e.localQuality,e.continuous,e.windows,e.renewed,e.renewedLongest,e.withinWindow,e.contact,e.water,e.whenDry].every(M.unit));
    assert(e.localQuality<=e.windows&&e.continuous<=e.windows&&e.water<=e.whenDry);
    assert(e.renewedLongest<=e.withinWindow&&e.withinWindow<=e.renewed&&e.renewed<=e.contact&&e.contact<=e.windows&&e.withinWindow<=e.continuous);
    const macro={seaRegionIds:h.seaRegionIds,projectedIslandSegmentCount:g.members.length};
    const context={...t.inputs,directService:e.localQuality,localWater:e.water,linkedIsolatedZones:n.linkedIsolatedZones};
    const m=compute(macro,context,n.isolation,maritime);
    const hint=owner.buildArchipelagoRoleSeedHints(macro,context,m);
    const row={archipelagoId:g.id,morphologyType:h.adjacency,roleProfile:hint.primaryRoleSeed,
        seaRegionIds:h.seaRegionIds,climateBandIds:h.climateBandIds,primarySeaRegionId:h.primarySeaRegionId,
        primaryClimateBandId:h.primaryClimateBandId,macroRouteIds:t.routeIds,chokepointIds:t.chokeIds,
        strategicRegionIds:[],connectiveValue:m.connectiveValue,fragility:m.fragility,colonizationAppeal:m.colonizationAppeal,
        longTermSustainability:e.withinWindow,historicalVolatility:m.collapseSusceptibility};
    const previous=owner.computeArchipelagoSignificanceMetrics({...macro,detectionConfidence:e.water},context,n.isolation,maritime);
    // Hold the water observation fixed in this local control to isolate route quality.
    assert.equal(m.routeQuality,owner.roundValue(e.localQuality));
    if(!t.routeIds.length)assert.equal(previous.routeQuality,1);
    assert.equal(m.routeSupport,previous.routeSupport);
    assert.equal(m.corridorSupport,previous.corridorSupport);
    assert(hint.historicalInterpretationDeferred);
    return {row,m,hint,former:previous.routeQuality};
}

function evaluate(d,maritime){
    const groups=C.index(d.groups,'id');
    for(const q of d.cuts)assert(groups.has(q.group));
    for(const r of d.routes)for(const z of r.banks)if(z.group!==null)assert(groups.has(z.group));
    const evidence=d.groups.slice().sort(L.byKey('id')).map(g=>{
        const n=nodes(d,g);
        const t=transport(d,g);
        const {row,m,hint,former}=project(g,t,n,maritime);
        const {direct,sections}=t;
        return {id:g.id,physical:g.physical,measure:g.evidence,n,direct,sections,m,hint,former,row};
    });
    const rows=evidence.map(v=>v.row);
    const pack=buildArchipelagoRegionRecords({records:{archipelagoRegions:rows}});
    assert.deepEqual(pack,rows);
    return {evidence,pack};
}

function demand(x){
    const row=core.input(x.systems,x.c.u.seed);
    const observation=C.read(join(x.c.v.prepared.directory,"..",x.c.u.seed+".json"));
    assert.deepEqual(observation.W,row.W);
    assert.deepEqual(observation.streams,row.streams);
    assert.deepEqual(row.streams,x.c.v.w.streams);
    assert.equal(row.macroSeed,x.g.macroSeed);
    assert(M.unit(row.axes.maritimeDependence));
    return row.axes.maritimeDependence;
}
function build(x){
    const d=L.collect(x);
    const maritime=demand(x);
    const a=evaluate(d,maritime);
    const g={...x.g,archipelagoRegions:a.pack};
    assert.deepEqual(x.m.validateMacroRecordCollections(g),[]);
    return {...x,g,archipelago:{...a,maritime},incidence:d};
}
module.exports={version,definition,compute,demand,nodes,transport,project,evaluate,build};
