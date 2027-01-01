'use strict';
// A single current physical source before any structural collections are constructed.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const core=require('../atlas4/core.cjs');
const {systems}=require('../atlas4/private-owner.cjs').session();
const ground=require('./ground.cjs');
const cadence=require('./cadence.cjs');
const dry=require('./dry.cjs');
const gate=require('../atlas5/strict5.cjs').gate;
const version='lab-spherical-environment-1';
const sortedHash=value=>C.hash(Object.fromEntries(Object.keys(value).sort().map(k=>[k,value[k]])));

function links(s,streams,certificate){
    assert.equal(s,certificate.seed);
    const fresh=core.input(systems,s);
    assert.deepEqual(fresh.streams,streams);
    assert.equal(sortedHash(streams),certificate.streams);
    assert.equal(sortedHash(fresh.W),certificate.W);
    assert.equal(Object.keys(streams).length,14);
}

function portsOfSea(row,e,n){
    assert.equal(e.seaRegionId,row.seaRegionId);
    assert.equal(row.stormPressure,null);
    assert(Number.isSafeInteger(e.cells)&&e.cells>0&&e.denominatorSteps===4*n*e.cells);
    for(const k of ['liquid','neighbor','cross']){
        assert(e[k].length===4&&e[k].every(v=>Number.isSafeInteger(v)&&v>=0&&v<=n*e.cells));
    }
    assert(e.neighbor.every((v,i)=>e.cross[i]<=v&&v<=e.liquid[i]));
    assert.equal(e.neighbor.reduce((a,b)=>a+b,0)/e.denominatorSteps,row.navigability);
    assert.equal(row.navigability,e.navigability);
}

function recordSource(out,item,groundProof){
    const {certificate:stamp,seed:s}=item;
    assert.equal(item.version,version);
    const base=join(out,stamp.mode,'bound');
    const blob=name=>fs.readFileSync(join(base,s+'-'+name+'.json'));
    const read=(name,expected)=>{
        const bytes=blob(name);
        assert.equal(C.rawHash(bytes),expected,'changed '+name);
        return JSON.parse(bytes);
    };
    const src=read('environment',item.input);
    const support=read('water',item.support);
    const {groups:g,streams,certificate}=src;
    assert.equal(src.version,version);
    assert.equal(g.version,version);
    assert.equal(src.seed,s);
    assert.deepEqual(certificate,stamp);
    assert.equal(src.physical,item.origin);
    assert.equal(item.origin,stamp.origin);
    assert.equal(src.coordinates,item.coordinates);
    assert.equal(src.local,item.local);
    assert.equal(src.coverage,g.worldBounds.width*g.worldBounds.height);
    assert.equal(support.version,'water-fields-1');
    assert.equal(support.seed,s);
    assert.equal(support.physical,src.physical);
    assert.equal(support.coordinates,src.coordinates);
    assert.equal(support.steps,stamp.steps);
    assert.equal(support.activity,stamp.access);
    assert.equal(g.macroSeed,streams.macroGeographySeed);
    links(s,streams,certificate);
    const prior=groundProof??require('./evidence/ground.json').find(v=>v.seed===s);
    assert.equal(prior.seed,s);
    assert.equal(prior.origin,certificate.stone);
    assert.equal(prior.sha,certificate.ground);
    assert.equal(prior.kinship,certificate.kinship);
    const input=fs.readFileSync(join(out,s+'-ground.json'));
    const {output}=ground.fromBlob(input,prior);
    const packet=JSON.parse(input);
    assert.deepEqual(src.axes,packet.axes);
    for(const k of Object.keys(output))assert.deepEqual(packet.layers[k],g[k]);
    Object.assign(g,output);
    for(const k of ['rock','body','sea'])assert.deepEqual(packet.mesh[k],support.mesh[k]);
    const seas=C.index(src.seas,'seaRegionId');
    const sizes=new Map();
    for(const k of support.mesh.sea)if(k>=0)sizes.set('sea_'+k,(sizes.get('sea_'+k)||0)+1);
    assert.equal(seas.size,g.seaRegions.length);
    assert.equal(sizes.size,seas.size);
    for(const r of g.seaRegions){
        const e=seas.get(r.seaRegionId);
        assert.equal(sizes.get(r.seaRegionId),e.cells);
        assert.equal(e.cells*support.areaM2,e.areaM2);
        portsOfSea(r,e,support.steps);
    }
    const coverage=g.environmentalCoverage=C.ownership(g,support.mesh);
    return {seed:s,receipt:item,certificate,groups:g,support,streams,measured:src.water,blob,coverage,src};
}

function supportAt(w,scope){
    const item=w.receipt;
    assert.equal(scope.origin,item.origin);
    assert.equal(scope.mode,w.certificate.mode);
    assert.equal(scope.seed,w.seed);
    const shared=cadence.fromSource(w.blob('intersections'),scope.pairs,item,w,w.coverage);
    const part=w.blob('exposure');
    assert.equal(scope.dry.support,scope.pairs.sha);
    assert.equal(C.rawHash(part),scope.dry.sha);
    const observed=JSON.parse(part);
    assert.equal(observed.support,scope.pairs.sha);
    assert.equal(observed.origin,item.origin);
    assert.equal(observed.seed,w.seed);
    assert.equal(observed.steps,w.support.steps);
    return {shared,areas:dry.bind(observed.table,shared,observed.steps)};
}

function checkGate(w){
    const {groups:g,streams}=w;
    const required=C.p.getPhase2RequiredMacroRootRecordKeys();
    const available=required.filter(k=>Object.hasOwn(g,k));
    const missing=required.filter(k=>!Object.hasOwn(g,k));
    assert.equal(required.length,13);
    const rejected=C.m.validateMacroRecordCollections(g);
    assert.equal(rejected.length,g.seaRegions.length);
    for(const [i,t] of rejected.entries()){
        assert(t.collection==='seaRegions'&&t.index===i&&t.message.includes('stormPressure'));
    }
    const block=gate(g,streams);
    assert.equal(block.byCode.missing_required_root_record_collection,missing.length);
    assert.equal(block.byCode.missing_required_root_support,1);
    assert.equal(block.byCode.invalid_macro_record,g.seaRegions.length);
    assert.equal(block.issues,missing.length+1+g.seaRegions.length);
    return {available,missing,blockingField:'seaRegions[].stormPressure',incomplete:g.seaRegions.length,
        accepted:available.filter(k=>!rejected.some(v=>v.collection===k)),block};
}

module.exports={recordSource,supportAt,checkGate,get items(){return require('./evidence/environments.json');},get scopes(){return require('./evidence/environments-scope.json');},portsOfSea,links};
