'use strict';
// Pair dry wear and wet pressure on the same shoreline before any route selection.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const P=require('./opportunity.cjs');
const B=require('./bearing_cost.cjs');
const O=require('./opportunity_owner.cjs');
const W=require('./weather_owner.cjs');
const {gate}=require('../atlas5/strict5.cjs');
const version='lab-spherical-weather-1';
const keys=['version','seed','origin','mode','bearing','ground','clock','state','coordinates','observations',
    'wind','context','law','statistics','parent'];
const sum=x=>x.reduce((a,b)=>a+b,0);
const input=q=>Object.fromEntries(keys.map(k=>[k,q[k]]));
function bind(q,t,w,seal){
    for(const k of keys)assert.equal(q[k],t[k],k);
    assert.equal(q.version,version);
    assert.equal(q.seed,w.seed);
    assert.equal(q.origin,w.receipt.origin);
    assert.equal(q.state,w.receipt.input);
    assert.equal(q.coordinates,w.receipt.coordinates);
    assert.equal(q.observations,w.receipt.local);
    assert.equal(q.mode,w.certificate.mode);
    assert.equal(q.ground,w.certificate.stone);
    assert.equal(q.bearing,seal.sha);
    assert.equal(q.clock,seal.clock);
    assert.equal(q.wind,q.support.stormReference);
    assert.equal(q.parent,q.support.support);
    const mesh=w.support.mesh;
    const addresses=mesh.sea.map((k,i)=>k<0?i:-1).filter(k=>k>=0);
    assert.deepEqual(t.land.map(v=>v[0]),addresses);
    assert.equal(t.storm.length,W.N);
    for(const v of t.storm)O.metric(v,'storm');
    assert.equal(t.bounds.length,q.support.sites);
    const risk=new Set();
    for(const [j,l,h] of t.bounds){
        assert(!risk.has(j)&&Number.isSafeInteger(j)&&j>=0&&j<W.N);
        risk.add(j);
        assert(0<=l&&l<=t.storm[j]+1e-12&&h>=t.storm[j]-1e-12&&h<=1);
    }
    assert.equal(t.basins.length,w.groups.seaRegions.length);
    assert.equal(t.contacts.length,q.faces);
}
function supply(out,q,chain,groundProof){
    const s=q.i,seal=chain?chain.bearing:B.seals[s];
    const a=chain?P.source(out,s,chain.environment,chain.physics,chain.mouth,groundProof):B.source(out,s);
    const {prepared}=B.get(a,seal);
    const raw=a.world.blob('weather');
    assert.equal(C.rawHash(raw),q.sha);
    const t=JSON.parse(raw);
    bind(q,t,a.world,seal);
    const bounds=P.apply(prepared);
    const {groups:g}=a.world;
    const clay=W.control(t.land,g.macroSeed);
    return {q,seal,prepared,w:a.world,t,bounds,clay};
}

function verify(v){
    const {t,w,prepared}=v;
    const {sea,body}=w.support.mesh;
    const byId=C.index(t.basins.map(r=>({...r,id:'sea_'+r.anchor})),'id');
    const cells=new Map([...byId.keys()].map(id=>[id,[]]));
    for(const [i,k] of sea.entries()){
        if(k>=0){
            assert(cells.has('sea_'+k)&&body[i]<0);
            cells.get('sea_'+k).push(i);
        }else assert(body[i]>=0);
    }
    let edges=0,km=0;
    const basin=w.groups.seaRegions.map(d=>{
        const id=d.seaRegionId,x=byId.get(id);
        const addresses=cells.get(id);
        assert(x&&x.cells===addresses.length&&x.anchor===addresses[0]);
        assert.equal(d.basinType,x.open?'open_component':'inland_component');
        assert.equal(x.open,v.q.profile.main===x.anchor);
        assert(x.boundary>0&&Number.isSafeInteger(x.boundary)&&x.boundary<=4*x.cells);
        assert(x.samples.length===3&&x.samples.every(t=>Number.isFinite(t)&&t>=1));
        assert(Math.abs(x.areaKm2-x.cells*w.support.areaM2/1e6)<1e-6);
        assert(x.lengthKm>0&&x.lengthKm<=x.sidesKm+1e-9);
        assert.equal(x.lengthKm/x.sidesKm,x.enclosure);
        O.metric(x.compactness,'compactness');
        O.metric(x.enclosure,'enclosure');
        edges+=x.boundary;
        km+=x.lengthKm;
        return {cells:addresses,body:x,d,signals:W.hazard(x,w.groups.macroSeed)};
    });
    assert.equal(v.q.profile.edges,edges);
    assert(Math.abs(v.q.profile.km-km)<=1e-6);
    let used=0;
    assert.equal(prepared.profiles.length,t.contacts.length);
    const support=new Map();
    for(const [j,entry] of t.contacts.entries()){
        const row=prepared.profiles[j];
        assert.equal(row.coastalNodeId,entry.id);
        assert(entry.faces.length);
        const bucket=new Map();
        for(const [x,y,km] of entry.faces){
            assert(km>0&&Number.isFinite(km));
            assert(Number.isSafeInteger(x)&&Number.isSafeInteger(y)&&sea[x]<0&&body[x]===row.area);
            assert.equal('sea_'+sea[y],row.seaRegionId);
            assert(!bucket.has(x*W.N+y));
            bucket.set(x*W.N+y,km);
            support.set(row.seaRegionId,(support.get(row.seaRegionId)||0)+km);
        }
        assert(bucket.has(row.bank.land*W.N+row.bank.water));
        const total=sum([...bucket.values()]);
        assert(Math.abs(total-row.km)<1e-7);
        used+=total;
    }
    assert(Math.abs(used-km)<1e-6);
    for(const z of basin)assert(Math.abs(support.get(z.d.seaRegionId)-z.body.lengthKm)<1e-6);
    return basin;
}

function seas(world,plan,storm){
    const clusters=plan.map(({d,signals,cells})=>({recordDraft:{...d,stormPressure:signals.rough},cellIndices:cells}));
    const records=W.recordSea(clusters,storm);
    assert.equal(records.length,plan.length);
    const traces=plan.map(({cells,d,signals,body},i)=>{
        const mean=sum(cells.map(k=>O.metric(storm[k],'basin')))/cells.length;
        const values={...d,stormPressure:.7*mean+.3*signals.rough};
        assert.deepEqual(records[i],values);
        return {id:d.seaRegionId,mean,real:signals.real,residual:signals.residual,hazard:signals.rough,
            pressure:values.stormPressure,navigability:d.navigability,terms:signals.terms,
            refinement:W.hazard(body,world.groups.macroSeed,1).rough-signals.rough};
    });
    return {records,traces};
}

function banks(v,storm,wear){
    const {bounds,t,prepared}=v;
    const trace=[];
    const rows=t.contacts.map((entry,j)=>{
        const norm=sum(entry.faces.map(a=>a[2])),row=prepared.profiles[j];
        const pressure=sum(entry.faces.map(([x,y,d])=>d*O.metric(storm[y],'approach')))/norm;
        const burden=sum(entry.faces.map(([x,y,d])=>d*O.metric(wear[x],'wear')))/norm;
        const b=bounds[j];
        assert.equal(entry.id,b.id);
        const value=P.record(row,O.profile(b.values,pressure,burden));
        for(const key of P.keys)assert(value[key]>=b.lower[key]&&value[key]<=b.upper[key],key);
        trace.push({id:b.id,pressure,burden,km:norm});
        return value;
    });
    return {rows,trace};
}
function linked(v,plan,storm,inspect=false){
    const {w,clay}=v;
    const fields=clay.climateFields(storm,inspect);
    const sea=seas(w,plan,storm);
    const landing=banks(v,storm,fields.decay);
    const g={...w.groups,seaRegions:sea.records,coastalOpportunityMap:landing.rows};
    return {g,fields,storm,water:sea.traces,coast:landing.trace};
}
function strict(w,g){
    assert.deepEqual(C.m.validateMacroRecordCollections(g),[]);
    const required=C.p.getPhase2RequiredMacroRootRecordKeys();
    const available=required.filter(k=>Object.hasOwn(g,k));
    const missing=required.filter(k=>!Object.hasOwn(g,k));
    const block=gate(g,w.streams);
    assert.equal(block.byCode.missing_required_root_record_collection,missing.length);
    assert.equal(block.byCode.missing_required_root_support,1);
    assert.equal(block.issues,missing.length+1);
    assert.equal(available.length,8);
    return {available,missing,issues:block.issues,byCode:block.byCode,strict:block.intake,run:block.failure.name};
}
function store(v,data){
    const {fields,g,water,coast}=data;
    const spec={...input(v.q),source:v.q.sha,operator:C.hash(W.digest)};
    const {seaRegions,coastalOpportunityMap}=g;
    const pack={...spec,seaRegions,coastalOpportunityMap,water,coast,decay:fields.decay,stress:fields.stress,
        type:v.clay.biomeEnvelopeClassification};
    const bytes=Buffer.from(JSON.stringify(pack));
    const file=join(v.prepared.directory,v.q.seed+'-weather-records.json');
    fs.writeFileSync(file,bytes);
    return {...spec,sha:C.rawHash(bytes),records:C.hash(g),water:C.hash(water),coast:C.hash(coast)};
}
module.exports={bind,supply,verify,seas,banks,linked,strict,store,version,input};
