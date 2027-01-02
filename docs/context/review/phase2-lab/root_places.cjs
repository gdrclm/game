'use strict';
// A dependent index over verified Phase 2 addresses. Only physical membership is projected.
// Semantic summaries and indirect dependencies never create a second footprint.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const {idKeys}=require('./profile_space.cjs');
const version='lab-sphere-locations-1';

function addresses(w,view,space){
    assert.deepEqual(space.receipt,w.profiles);
    assert.deepEqual(view.footprints,w.profiles);
    const p=w.phase2.pressureFieldPackage,r=w.phase2.environmentalRhythmPackage;
    function positions(pkg){
        return new Map(pkg.regionalProfiles.map(({profileId},i)=>[profileId,i]));
    }
    const a=positions(p),b=positions(r);
    const locations=[];
    for(const [kind,id]of Object.entries(idKeys)){
        const rows=w.phase1[kind];
        assert.equal(space.cells[kind].size,rows.length);
        for(const [j,row]of rows.entries()){
            const name=row[id];
            const key=kind+':'+name;
            const cells=space.cells[kind].get(name);
            assert(cells?.length&&cells.every(n=>Number.isSafeInteger(n)&&n>=0&&n<M.N),'unresolved physical area '+key);
            assert.equal(new Set(cells).size,cells.length,'duplicate placement '+key);
            assert(a.has(key)&&b.has(key));
            locations.push([key,j,a.get(key),b.get(key),cells]);
        }
    }
    assert.deepEqual(locations.map(q=>q[0]).sort(),view.recordBindingProfileIds);
    const lanes=w.phase1.marineRouteGeometry.map(({routeId,tokens})=>{
        const route=space.routes.get(routeId);
        assert(route&&route.row.id===routeId);
        assert.deepEqual(route.row.tokens,tokens);
        return [routeId,tokens];
    });
    assert.equal(new Set(lanes.map(q=>q[0])).size,space.routes.size);
    return {locations,lanes};
}

function index(model,view,space,root,stamp){
    const w=model.world;
    assert.equal(root.sha256,C.hash(w));
    assert.equal(stamp.sha256,C.hash(view));
    assert.equal(root.physical,C.hash(w.physical));
    assert.deepEqual(stamp.root,view.root);
    assert.equal(view.root.physical,root.physical);
    const {locations,lanes}=addresses(w,view,space);
    return {version,root,view:stamp,files:w.physical.files,profiles:w.profiles,projection:w.projection,
        frames:{width:256,height:128,span:8},keys:idKeys,locations,lanes};
}

function write(model,view,space,root,stamp,out){
    const result=index(model,view,space,root,stamp);
    const bytes=Buffer.from(JSON.stringify(result));
    fs.writeFileSync(join(out,'places.json'),bytes,{flag:'wx'});
    return {version,sha256:C.rawHash(bytes),bytes:bytes.length};
}
module.exports={version,addresses,index,write};
