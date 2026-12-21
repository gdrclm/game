'use strict';
// A 1-macrocell window, with read-only ghost faces. Corners are never read.
const {load,hash}=require('./core.cjs');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {forEachCardinalNeighbor}=load().worldgenMacro;
const {windows,expected,manifest}=JSON.parse(readFileSync(0,'utf8'));
const step=[1,-1,10,-10];
const deposits=new Map(),edges=new Map();
let shore=0,ghost=0,twice=0,views=0;
function enter(k,z) {
    assert(Number.isInteger(k)&&k>=0&&k<32768*64&&Number.isFinite(z));
    if(deposits.has(k))assert.equal(deposits.get(k),z);
    else deposits.set(k,z);
}
for (const {key,heights,halo} of windows) {
    const keys=new Int32Array(100).fill(-1);
    const surface=new Float64Array(100).fill(NaN);
    for(let i=0;i<64;i++){
        const s=(1+(i>>3))*10+(1+(i%8));
        keys[s]=key*64+i;
        surface[s]=heights[i];
        enter(keys[s],surface[s]);
        assert(surface[s]>0);
    }
    for (let d=0;d<4;d++)for(let j=0;j<8;j++){
        const s=11+(d<2?10*j:j)+step[d]*(d%2?1:8);
        assert.equal(keys[s],-1);
        const [id,z]=halo[8*d+j];
        keys[s]=id;
        surface[s]=z;
        enter(id,z);
        ghost++;
    }
    for(let i=0;i<64;i++) {
        const s=(1+(i>>3))*10+(1+(i%8)),v=keys[s];
        assert(!edges.has(v));
        const neighbors=[];
        let slope=0;
        forEachCardinalNeighbor(s,10,100,u=>{
            const d=step.indexOf(u-s);
            assert(d>=0&&keys[u]>=0&&Number.isFinite(surface[u]));
            neighbors[d]=keys[u];
            if(surface[u]<=0)shore++;
            slope=Math.max(slope,Math.abs(surface[s]-surface[u])*8);
        });
        assert.equal(neighbors.filter(Number.isInteger).length,4);
        if(new Set(neighbors).size<4)twice++;
        edges.set(v,{neighbors,slope});
        views++;
    }
}
const land=[...edges.keys()].sort((a,b)=>a-b);
const seen=new Set(),pending=[land[0]];
let integral=0;
while(pending.length){
    const v=pending.pop();
    if(seen.has(v))continue;
    seen.add(v);
    const row=edges.get(v);
    integral+=row.slope;
    for(const n of row.neighbors){
        if(deposits.get(n)>0) {
            assert(edges.has(n)&&edges.get(n).neighbors.includes(v));
            pending.push(n);
        }
    }
}
assert.equal(seen.size,expected.cells);
assert.equal(land.length,views);
assert.equal(views,expected.cells);
assert.equal(twice,expected.doubled.length);
assert.equal(shore,expected.shore);
assert(Math.abs(integral/land.length-expected.meanSlope)<1e-10);
const collision=land.find(k=>new Set(edges.get(k).neighbors).size<4);
assert(collision!==undefined);
assert.throws(()=>enter(collision,deposits.get(collision)+1));
process.stdout.write(JSON.stringify({manifest,windows:windows.length,views,ghost,shore,twice,
    checksum:hash(land.map(v=>[v,edges.get(v).neighbors,deposits.get(v)])),
    alteredGhostRejected:true,flatComponent:false}));
