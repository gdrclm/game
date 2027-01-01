'use strict';
// A source-side audit, not a bypass for missing groups in the strict pipeline.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const S=require('./route_survey.cjs');
const M=require('./route_metric.cjs');
const L=require('./route_output.cjs');
const tag='lab-route-validation-1';

function faces(){
    const fine=Array(M.N).fill(true),coarse=Array(M.N).fill(false);
    const fineBox=(x,y)=>M.box(64*(Math.floor(x/8)+256*Math.floor(y/8))+x%8+8*(y%8),fine);
    let valid=0,invalid=0;
    for(let i=0;i<2048;++i){
        for(const y of [0,1023]){
            const a=fineBox(i,y),b=fineBox(2047-i,y);
            assert(M.linked(a,b)&&M.linked(b,a));
            const j=(i+16)%2048;
            assert(!M.linked(a,fineBox(j,y)));
            M.close(M.arc(a,b,6371),M.arc(b,a,6371));
            ++valid;++invalid;
        }
    }
    for(let y=0;y<1024;++y)for(const x of [0,1024]){
        const a=fineBox(x,y),b=fineBox((x+2047)%2048,y);
        assert(M.linked(a,b)&&M.linked(b,a));
        assert(!M.linked(a,fineBox((x+2047)%2048,(y+1)%1024)));
        ++valid;++invalid;
    }
    const a=M.box(-1,coarse);
    for(let i=0;i<8;++i){
        for(const b of [fineBox(8,i),fineBox(2047,i),fineBox(i,8),fineBox(2047-i,0)]){
            assert(M.linked(a,b)&&M.linked(b,a));
            valid++;
        }
    }
    for(const b of [fineBox(8,8),fineBox(9,4),fineBox(3,10),fineBox(2038,0)]){
        assert(!M.linked(a,b));
        invalid++;
    }
    return {valid,invalid};
}
function negative(x){
    const {c,m,p,g,validate}=x;
    const checks=[];
    const fields=[
        ['wrong format',a=>a.marineGeometryVersion=1],
        ['downgrade all',a=>{
            for(const k of ['marineGeometryVersion','marineRouteGeometry','marineRouteSurvey'])delete a[k];
            a.version='phase1-v1';
            a.macroSeed=(a.macroSeed+1)>>>0;
        }],
        ['removed survey',a=>delete a.marineRouteSurvey],
        ['wrong calendar',a=>a.marineRouteSurvey.origin.clock='other'],
        ['foreign chronology',a=>a.marineRouteGeometry[0].window.steps--],
        ['missing leg',a=>a.marineRouteGeometry[0].legs.pop()],
        ['duplicate route',a=>a.marineRouteGeometry[1]=a.marineRouteGeometry[0]],
        ['renamed route',a=>a.marineRouteGeometry[0].routeId='unknown'],
        ['lost route',a=>a.macroRoutes.pop()],
        ['different seed',a=>a.macroSeed=(a.macroSeed+1)>>>0],
        ['invented dry link',a=>a.macroRoutes[0].riverBasinIds.push('unknown')],
        ['missing basin',a=>a.macroRoutes[0].riverBasinIds.pop()],
        ['missing measured region',a=>a.macroRoutes[0].through.pop()],
        ['ignored outage',a=>a.macroRoutes[0].fragility=1-a.macroRoutes[0].fragility],
        ['invented service',a=>a.macroRoutes[0].redundancy=0.5],
        ['altered weight',a=>a.macroRoutes[0].historicalImportance=1],
        ['changed weather',a=>a.marineRouteSurvey.weatherByRoute[0].stormMean=0],
        ['dropped reference',a=>delete a.marineRouteSurvey.weatherByRoute[0].referenceStormMean],
        ['detached landing',a=>a.marineRouteGeometry[0].legs[0].fromLandToken--],
        ['reversed geometry',a=>a.marineRouteGeometry[0].tokens.reverse()],
        ['wrong extent',a=>a.worldBounds.width--],
        ['forged cost',a=>a.marineRouteGeometry[0].price=0]
    ];
    for(const [name,mutate] of fields){
        const q={...g};
        for(const k of ['marineRouteSurvey','marineRouteGeometry','macroRoutes','worldBounds'])q[k]=structuredClone(g[k]);
        mutate(q);
        assert(validate(q).length>0,name);
        assert(m.validateMacroGeographyPackage(q).errors.some(v=>v.includes('Spherical source')),name);
        const test=p.validatePhase2MacroGeographyPackageIntake({macroGeographyPackage:q});
        assert(test.issues.some(v=>v.code==='invalid_marine_route_geometry'),name);
        checks.push(name);
    }
    const q={...g,macroRoutes:g.macroRoutes.map(r=>({...r,through:[...r.through,...r.riverBasinIds]}))};
    const recorded=m.validateMacroRecordCollections(q);
    assert.equal(recorded.length,q.macroRoutes.reduce((n,r)=>n+r.riverBasinIds.length,0));
    assert(recorded.every(k=>k.collection==='macroRoutes'&&k.message.startsWith('"through" does not resolve: drain_')));
    const r=c.axes.routes[0],args=r.pair.map(k=>c.axes.terminals[k]);
    function reject(name,fn){assert.throws(fn);checks.push(name);}
    for(const [name,mutation] of [
        ['cycle',b=>b.tokens.splice(2,0,b.tokens[1])],
        ['short cut',b=>b.tokens.splice(1,b.tokens.length-2)],
        ['destination',b=>b.tokens.pop()],
        ['bank ID',b=>b.landfall[0]++],
        ['foreign profile',b=>b.profile[0]++],
        ['inverted resolution',b=>b.tokens[b.legs[0].begin]=-1-M.box(b.tokens[b.legs[0].begin],c.lanes.fine).m],
        ['charged twice',b=>b.priceTransition*=2],
        ['impossible date',b=>b.steps++]]){
        const b=structuredClone(r);
        mutation(b);
        reject(name,()=>M.trace(c,b,...args));
    }
    reject('blocked primary',()=>M.trace(c,r,...args,c.lanes.links[0][0].water));
    const clock0=structuredClone(r.window);
    clock0.windows.push([0,c.axes.ticks]);
    reject('overlapping windows',()=>M.readClock(clock0,c.axes.ticks));
    const forged=c.lanes.sign.slice();
    forged[0]*=-1;
    reject('changed medium',()=>M.prepare({...c,lanes:{...c.lanes,sign:forged}}));
    const change=c.cells.landings.slice();
    change[0]=[...change[0]];
    change[0][0]=change[0][1];
    reject('wet landing',()=>M.prepare({...c,cells:{...c.cells,landings:change}}));
    assert.deepEqual(validate(JSON.parse(JSON.stringify(g))),[]);
    assert.deepEqual(validate(m.createMacroGeographyPackageSkeleton(g)),[]);
    assert(C.m.validateMarineRouteGeometry(g).length>0);
    return {tests:checks,wrongThrough:recorded.length};
}

function report(out,i){
    return record(S.project(out,i),true);
}
function record(x,study=false){
    const {g,c,b}=x,i=c.u.i;
    const strict=study?S.gate(x):undefined;
    const checked=study?negative(x):undefined;
    const rev=L.build(c,true);
    for(const field of ['reuse','details','macroRoutes'])assert.deepEqual(rev[field],b[field]);
    const weather=g.marineRouteSurvey.weatherByRoute;
    const rows=b.details.map((d,k)=>{
        const r=g.macroRoutes[k],w=weather[k];
        assert(d.routeId===r.routeId&&w.routeId===d.routeId);
        return {id:d.routeId,passes:d.impact.filter(h=>h.effect>0).map(h=>h.chokeId),
            fragility:r.fragility,service:r.redundancy,price:r.baseCost,share:b.reuse.values[k].shared,
            potential:r.historicalImportance,available:d.window.steps,reachable:d.reachable.steps,
            wet:d.legs[0].km,km:d.km,storm:w.stormMean,reference:w.referenceStormMean,season:w.seasonalityMean,
            basins:r.riverBasinIds.length,transitions:d.changes,folds:d.fold,hops:b.reuse.values[k].count,
            alternatives:d.reserves.map(z=>[z.cell,z.overlap,z.ratio,z.any])};
    });
    const data={tag,seed:c.u.seed,i,roots:c.receipt.sha,definition:b.definition,weather:C.hash(weather),
        records:C.hash(g),owner:C.hash(b),ticks:c.axes.ticks};
    const path=join(c.v.prepared.directory,c.u.seed+'-route-packet.json');
    const blob=Buffer.from(JSON.stringify({...data,geometry:g.marineRouteGeometry,survey:g.marineRouteSurvey,
        routeRecords:g.macroRoutes,details:b.details,reuse:b.reuse}));
    fs.writeFileSync(path,blob);
    if(study)console.error(i,c.u.seed,checked.tests.length,checked.wrongThrough,b.reuse.n,b.reuse.reused);
    return {...data,strict,checked,sha:C.rawHash(blob),total:b.reuse.n,reused:b.reuse.reused,rows};
}
function load(out,i){
    const x=S.project(out,i);
    const frame=require('./evidence/route-guard.json').worlds.find(j=>j.i===i);
    const blob=x.c.v.w.blob('route-packet');
    assert.equal(C.rawHash(blob),frame.sha);
    assert.equal(C.hash(x.g),frame.records);
    assert.equal(C.hash(x.b),frame.owner);
    return x;
}
if(require.main===module){
    const [out,...ids]=process.argv.slice(2);
    console.log(JSON.stringify({fold:faces(),worlds:(ids.length?ids.map(Number):[5,6,10,11]).map(k=>report(out,k))},null,1));
}
module.exports={load,record,report,faces};
