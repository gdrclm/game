'use strict';
// A test-only adapter for the existing Paths client. No client file is a dependency of WorldGen.
const fs=require('node:fs');
const {join,resolve}=require('node:path');
const assert=require('node:assert/strict');
const {compileFunction}=require('node:vm');
const {createHash}=require('node:crypto');
const root=resolve(__dirname,'../../../../js');
const source=file=>fs.readFileSync(join(root,file+'.js'),'utf8');
const env=source('config');
assert.match(env,/^const gameConfig = /);
const config=compileFunction(env.slice(0,env.indexOf('const colors ='))+'\nreturn gameConfig;')();
const {chunkSize}=config;
const width=2048,height=1024;
const hash=raw=>createHash('sha256').update(raw).digest('hex');
function game(){
    const Game={config,systems:{},canvas:{width:config.canvasWidth,height:config.canvasHeight},
        camera:{offset:{x:0,y:0}},state:{loadedChunks:{},loadedChunkCount:0}};
    for(const file of ['utils','render/camera-system','world/chunk-store'])
        compileFunction(source(file),['window'],{filename:file})({Game});
    assert.equal(Game.systems.generateChunk,undefined);
    return Game;
}

function read(bytes,manifest,digest){
    assert.equal(hash(manifest),digest);
    const m=JSON.parse(manifest);
    assert.equal(m.version,'lab-sphere-locations-1');
    assert.equal(bytes.length,width*height*4);
    assert.equal(hash(bytes),m.raster);
    const fine=new Set(m.fine);
    const map=new Map();
    for(const [x,y,a,b] of m.samples){
        const id=a.token,k=a.parent;
        const key=y*width+x;
        assert(x>=0&&x<width&&y>=0&&y<height);
        assert.equal(bytes.readInt32LE(key*4),id);
        assert.equal(k,b.parent);
        assert.equal(a.id,m.root+'/'+id);
        assert(b.profileIds.length>=3&&!map.has(key));
        assert(a.areaShare===(fine.has(k)?1/64:1));
        assert.equal(a.areaM2,b.areaM2*a.areaShare);
        assert.equal(a.zV>0,b.terrain.z>0);
        const [u,v,n]=a.box;
        assert(u<=x&&x<u+n&&v<=y&&y<v+n);
        assert.equal(n**2/64,a.areaShare);
        map.set(key,Object.freeze({id:a.id,parent:k,token:id,height:a.zV,area:a.areaM2,
            directions:a.faces,links:a.links,lines:a.linePositions,source:b.terrain.major,
            profileIds:b.profileIds,signals:b.localSignals,season:b.season,water:b.water,
            clock:b.state,wind:b.realizedWind,windDuringStep:b.windDuringStep}));
    }
    const seen=new Set();
    for(let i=0;i<width*height;i++){
        const x=i%width,y=Math.floor(i/width),k=Math.floor(y/8)*256+Math.floor(x/8);
        const id=bytes.readInt32LE(i*4);
        assert.equal(id,fine.has(k)?k*64+y%8*8+x%8:-1-k);
        seen.add(id);
    }
    assert.equal(seen.size,m.physical);
    return {map,meta:m};
}
function pass(points,zoom,ox,oy,startX,startY){
    const g=game(),{utils,camera,worldChunkStore:store}=g.systems;
    g.camera.offset={x:ox,y:oy};
    assert.equal(camera.setZoom(zoom),zoom);
    const cw=config.canvasWidth/2,ch=config.canvasHeight/2;
    let err=0,negative=0,border=0;
    const retained=[];
    for(let i=0;i<width*height;i++){
        const x=i%width-startX,y=Math.floor(i/width)-startY;
        const screen=camera.isoToScreen(x,y);
        const local=utils.screenToIso(cw+zoom*(screen.x-cw),ch+zoom*(screen.y-ch),ox,oy);
        const X=Math.round(local.x),Y=Math.round(local.y);
        assert(X===x&&Y===y);
        err=Math.max(err,Math.abs(local.x-X),Math.abs(local.y-Y));
        const {chunkX:u,chunkY:v}=store.getChunkCoordinatesForWorld(X,Y);
        const {localX:a,localY:b}=store.getLocalCoordinatesForWorld(X,Y);
        assert(u*chunkSize+a===x&&v*chunkSize+b===y&&a>=0&&b>=0&&a<chunkSize&&b<chunkSize);
        if(x<0||y<0)negative++;
        if(a*b===0||a===chunkSize-1||b===chunkSize-1)border++;
        if(!points.has(i))continue;
        let chunk=store.getChunk(u,v,{generateIfMissing:false});
        if(!chunk)chunk=store.storeChunk({x:u,y:v,bindings:new Map()});
        const cell=a+b*chunkSize;
        assert(!chunk.bindings.has(cell));
        chunk.bindings.set(cell,points.get(i));
        retained.push([u,v,cell,i]);
    }
    assert(err<1e-8&&negative&&border&&retained.length===points.size);
    const digest=createHash('sha256');
    for(const [u,v,cell,i] of retained){
        const row=store.getChunk(u,v,{generateIfMissing:false}).bindings.get(cell);
        assert.equal(row,points.get(i));
        digest.update(JSON.stringify(row));
    }
    const stored=g.state.loadedChunkCount;
    for(const {x,y}of Object.values(g.state.loadedChunks)){
        assert(store.unloadChunk(x,y));
        assert.equal(store.getChunk(x,y,{generateIfMissing:false}),null);
    }
    assert.equal(g.state.loadedChunkCount,0);
    return {zoom,error:err,negative,border,stored,digest:digest.digest('hex')};
}

function test(bytes,manifest,pin){
    const {map,meta}=read(bytes,manifest,pin);
    const checks=[pass(map,config.cameraZoomMin,31.25,-67.75,1024,512),
        pass(map,1,-300,242,1,1),pass(map,config.cameraZoomMax,-102.875,900.25,2047,1023)];
    assert.equal(new Set(checks.map(q=>q.zoom)).size,3);
    assert.equal(new Set(checks.map(q=>q.digest)).size,1);
    assert.throws(()=>read(bytes.subarray(4),manifest,pin));
    assert.throws(()=>read(bytes,manifest.subarray(1),pin));
    const bad=structuredClone(meta);
    bad.samples[0][2].parent=-1;
    const wrong=Buffer.from(JSON.stringify(bad));
    assert.throws(()=>read(bytes,wrong,hash(wrong)));
    assert.equal(hash(bytes),meta.raster);
    assert.equal(hash(manifest),pin);
    return {root:meta.root,pin:meta.pin,raster:meta.raster,positions:width*height,physical:meta.physical,
        sampled:map.size,chunkSize,checks,negative:3};
}
if(require.main===module)console.log(JSON.stringify(test(fs.readFileSync(process.argv[2]),
    fs.readFileSync(0),process.argv[3]),null,1));
module.exports={test};
