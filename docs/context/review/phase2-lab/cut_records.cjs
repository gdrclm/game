'use strict';
// Preserve all rejected sections and report their exact failure categories.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const K=require('./cut_owner.cjs');
const {gate}=require('../atlas5/strict5.cjs');
const version='lab-sections-1';

function validate(c,p){
    const unique=new Set(),apertures=new Set();
    const coasts=C.index(c.g.coastalOpportunityMap,'coastalNodeId');
    const geo=C.index(c.coast.archipelagoGeometry,'archipelagoId');
    const corridors=C.index(p.corridors.macroCorridors,'corridorId');
    const lines=C.index(c.axes.routes,'id');
    const links=C.index(p.records.recordLinks,'sourceReferenceId');
    const features=C.index(p.records.chokepoints,'chokepointId');
    const decisions=C.index(p.decisions,'id');
    assert.equal(p.passages.length,links.size);
    assert.equal(links.size,corridors.size);
    assert.equal(features.size,corridors.size);
    assert.equal(decisions.size,c.shift.changes.length);
    assert.equal(p.decisions.filter(x=>x.why===null).length,p.passages.length);
    for(const a of p.passages){
        const d=decisions.get(a.passageId);
        assert.equal(d.why,null);
        const section=c.tides.sections.find(x=>x.id===a.passageId);
        assert(section&&section.open>0&&!section.removed.length&&section.block.includes(d.cell));
        assert.deepEqual(section.block,a.restrictedCellIndices);
        assert.equal(a.cellIndex,d.cell);
        const route=lines.get(d.line);
        assert.equal(route.legs[0].sea,section.sea);
        const rep=features.get(links.get(a.passageId).chokepointId);
        assert.equal(rep.type,a.type);
        assert.deepEqual(rep.adjacentRegions,a.seaRegionIds);
        assert(![...coasts.values()].some(q=>a.restrictedCellIndices.includes(q.waterCellIndex)));
        assert.equal(a.corridorIds.length,1);
        const q=corridors.get(a.corridorIds[0]);
        assert.equal(q.sourcePassageId,a.passageId);
        assert.equal(q.affectedRouteCount,a.routeIds.length);
        assert.deepEqual(q.supportingRouteIds,a.routeIds);
        assert.deepEqual(d.effects,q.dependenceSampleRows.filter(x=>x.blockedWithoutCorridor||
            x.relativeDetourPenalty>0).map(x=>x.routeId).sort());
        const stamp=d.effects.join(',');
        assert(stamp&&!unique.has(stamp));
        unique.add(stamp);
        if(a.type==='island_chain_lock'){
            const group=geo.get(a.islandGroupId);
            assert(group&&group.primarySeaRegionId===a.seaRegionIds[0]);
            const islands=section.bodies.filter(k=>!c.g.continents.some(z=>z.continentId==='body_'+k));
            assert(islands.length&&islands.every(k=>group.islandIds.includes('island_'+k)));
            const aperture=section.sea+'/'+section.bodies.slice().sort((x,y)=>x-y).join('/');
            assert(!apertures.has(aperture));
            apertures.add(aperture);
            assert(a.bypassTravelCells===null||(a.bypassTravelCells-a.travelCells)*c.tides.step>section.span);
        }else{
            assert.equal(a.type,'coastal_inlet');
            assert(section.cut&&section.bodies[0]===section.bodies[1]);
            assert(route.bodies.includes(section.bodies[0]));
            assert.equal(a.bypassTravelCells,null);
        }
        for(const y of q.dependenceSampleRows){
            assert(lines.has(y.routeId));
            assert.equal(y.blockedWithoutCorridor,y.alternativeRouteCost===null);
            if(!y.blockedWithoutCorridor){
                const before=K.net.roundMetric(lines.get(y.routeId).total);
                assert.equal(y.relativeDetourPenalty,K.net.roundValue((y.alternativeRouteCost-before)/before));
            }
        }
    }
    const candidate={...c.g,chokepoints:p.records.chokepoints};
    assert.deepEqual(C.m.validateMacroRecordCollections(candidate),[]);
    assert.deepEqual(K.quality.evaluateChokeValue({chokepointRows:candidate.chokepoints}),p.utility);
    return candidate;
}
function negative(c,p){
    const tested=[];
    function fail(name,act){
        const x=structuredClone(p);
        act(x);
        assert.throws(()=>validate(c,x));
        tested.push(name);
    }
    const first=p.passages.findIndex(x=>x.type==='island_chain_lock');
    if(first>=0)fail('geological ID as group',p=>p.passages[first].islandGroupId='other-substrate');
    if(p.passages.length){
        fail('missing crossing',p=>p.passages[0].restrictedCellIndices=[]);
        fail('wrong site',p=>p.passages[0].cellIndex=-1);
        fail('foreign basin',p=>p.records.chokepoints[0].adjacentRegions=['unknown']);
        fail('missing route',p=>p.corridors.macroCorridors[0].supportingRouteIds=[]);
        fail('duplicate',p=>p.passages.push(p.passages[0]));
        fail('invented impact',p=>p.corridors.macroCorridors[0].dependenceSampleRows[0].relativeDetourPenalty=-1);
        const c0=K.affected(c,c.shift.changes.findIndex(q=>q.id===p.passages[0].passageId));
        const retained=c0.rows.map(row=>({...row,alternative:row.route}));
        const restored=K.dependence(c,{...c0,rows:retained},c0.selected);
        assert.equal(restored.routeDependenceScore,0);
        assert(restored.dependenceSampleRows.every(k=>!k.blockedWithoutCorridor&&k.relativeDetourPenalty===0));
        const off=K.dependence(c,{...c0,rows:c0.rows.map(x=>({...x,alternative:null}))},c0.selected);
        assert(off.mandatoryCorridor&&off.blockedRouteCount===off.affectedRouteCount&&off.routeDependenceScore>0);
        tested.push('no disruption','synthetic disconnection');
    }
    assert.deepEqual(K.project({...c,coast:{...c.coast,groupsByOrigin:[]}},true),p);
    return tested;
}
function trial(out,i){
    return record(K.open(out,i),true);
}
function record(c,study=false){
    const i=c.u.i;
    const p=K.project(c);
    const g=validate(c,p);
    const tested=study?negative(c,p):undefined;
    const blocked=study?gate(g,c.v.w.streams):undefined;
    const missing=C.p.getPhase2RequiredMacroRootRecordKeys().filter(k=>!Object.hasOwn(g,k));
    if(study)assert.equal(blocked.issues,missing.length+1);
    const why={};
    for(const q of p.decisions)why[q.why||'confirmed']=(why[q.why||'confirmed']||0)+1;
    const tag={version,i,seed:c.u.seed,receipts:c.hashes,origin:c.u.origin,pressure:c.u.pressure};
    const bytes=Buffer.from(JSON.stringify({...tag,...p}));
    const path=join(c.v.prepared.directory,c.u.seed+'-sills.json');
    fs.writeFileSync(path,bytes);
    const metrics={...p.utility,minimum:K.quality.FAIL_THRESHOLD,provisional:true};
    const fields=p.passages.map((x,j)=>({id:x.passageId,type:x.type,km:x.widthCells*c.tides.step,
        count:x.routeIds.length,blocked:p.corridors.macroCorridors[j].blockedRouteCount,
        bypass:x.bypassTravelCells!==null,meanPenalty:p.corridors.macroCorridors[j].meanAlternativeDetourPenalty}));
    console.error(i,c.u.seed,why,p.utility.score,missing.length);
    return {...tag,sha:C.rawHash(bytes),records:C.hash(g),why,metrics,fields,tested,missing,issues:blocked?.byCode};
}
function load(out,i){
    return checked(K.open(out,i),require('./evidence/cut-records.json').find(t=>t.i===i));
}
function checked(c,proof){
    const raw=c.v.w.blob('sills');
    assert(proof.i===c.u.i&&proof.seed===c.u.seed);
    assert.equal(C.rawHash(raw),proof.sha);
    const p=JSON.parse(raw);
    assert.equal(p.version,version);
    assert.deepEqual(p.receipts,c.hashes);
    const g=validate(c,p);
    assert.equal(C.hash(g),proof.records);
    return {...c,g,p,proof};
}
if(require.main===module){
    const [out,...ids]=process.argv.slice(2);
    console.log(JSON.stringify((ids.length?ids.map(Number):[5,6,10,11]).map(j=>trial(out,j)),null,1));
}
module.exports={load,record,checked,validate,trial};
