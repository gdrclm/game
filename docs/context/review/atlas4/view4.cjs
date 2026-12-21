'use strict';
// A separate consumer. No clock, scene, canvas, document, player or renderer in the producer.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join,resolve}=require('node:path');
const {compileFunction}=require('node:vm');
const {createHash}=require('node:crypto');
const path=resolve(__dirname,'../../../../js');
const source=file=>fs.readFileSync(join(path,file+'.js'),'utf8');
const env=source('config');
assert.match(env,/^const gameConfig = /);
const config=compileFunction(env.slice(0,env.indexOf('const colors ='))+'\nreturn gameConfig;')();
const {tileWidth,tileHeight,chunkSize}=config;
assert(tileWidth>0&&tileHeight>0&&chunkSize>1);
function view() {
    const Game={config,systems:{},canvas:{width:config.canvasWidth,height:config.canvasHeight},
        camera:{offset:{x:0,y:0}},state:{loadedChunks:{},loadedChunkCount:0}};
    for(const file of ['utils','render/camera-system','world/chunk-store']) {
        compileFunction(source(file),['window'],{filename:file})({Game});
    }
    assert.equal(Game.systems.generateChunk,undefined);
    return Game;
}
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const [file,manifest,expected]=process.argv.slice(2);
const bytes=fs.readFileSync(file);
const meta=JSON.parse(manifest);
const {size,version,seed,hash,subdivision:scale,width,height,mesh}=meta;
function certify(buffer,header) {
    if(header.subdivision!==8||header.width!==256||header.height!==128||
        header.size*40!==buffer.byteLength||hash!==header.hash||
        digest(Buffer.concat([Buffer.from(JSON.stringify(header)),buffer]))!==expected)
        throw new RangeError('unbound representation');
}
certify(bytes,meta);
assert.equal(version,'worldgen-v1-06a2m-atlas-4');
assert.equal(mesh.length,64);
assert.equal(hash.length,64);
assert.throws(()=>certify(bytes,{...meta,subdivision:scale*2}),RangeError);
assert.throws(()=>certify(bytes,{...meta,seed:seed+1}),RangeError);
const foreign=Buffer.from(bytes);
foreign[0]^=1;
assert.throws(()=>certify(foreign,meta),RangeError);
const w=width*scale,h=height*scale;
function roundtrip(factor,origin,offsetX,offsetY) {
    const v=view();
    const {utils:u,camera:c,worldChunkStore:s}=v.systems;
    v.camera.offset={x:offsetX,y:offsetY};
    const zoom=c.setZoom(factor);
    const cw=v.canvas.width/2,ch=v.canvas.height/2;
    const loc=(x,y)=>{
        const {chunkX,chunkY}=s.getChunkCoordinatesForWorld(x,y);
        const {localX,localY}=s.getLocalCoordinatesForWorld(x,y);
        if(localX<0||localY<0||localX>=chunkSize||localY>=chunkSize||
            chunkX*chunkSize+localX!==x||chunkY*chunkSize+localY!==y)
            throw new RangeError('chunk mismatch');
        return [chunkX,chunkY,localX,localY];
    };
    let maxError=0,negative=0,border=0,stored=0;
    const tiles=new Set();
    for(let i=0;i<size;i++){
        const token=bytes.readInt32LE(i*40);
        const parent=bytes.readInt32LE(i*40+4);
        const anchor=bytes.readInt32LE(i*40+8);
        const sea=bytes.readInt32LE(i*40+12);
        const z=bytes.readDoubleLE(i*40+16);
        const q=bytes.readDoubleLE(i*40+24);
        const temperature=bytes.readDoubleLE(i*40+32);
        if(tiles.has(token)||!Number.isFinite(z+q+temperature)||!(q>=0&&q<=1&&temperature>0)||
           !Number.isInteger(anchor)||anchor<0||anchor>=width*height||(sea>=0)!==(z<=0)||
           parent!==(token<0?-token-1:Math.floor(token/64)))throw new Error('address');
        tiles.add(token);
        // One representative of an uncovered cell, not 64 invented measurements.
        const x=scale*(parent%width)+(token>=0?token%scale:0)-origin[0];
        const y=scale*Math.floor(parent/width)+(token>=0?Math.floor(token%64/scale):0)-origin[1];
        const point=c.isoToScreen(x,y);
        const recovered=u.screenToIso(cw+zoom*(point.x-cw),ch+zoom*(point.y-ch),offsetX,offsetY);
        maxError=Math.max(maxError,Math.abs(recovered.x-x),Math.abs(recovered.y-y));
        const X=Math.round(recovered.x),Y=Math.round(recovered.y);
        if(X!==x||Y!==y)throw new Error('projection changed position');
        const [cx,cy,lx,ly]=loc(X,Y);
        if(x<0||y<0)negative++;
        if(lx*ly===0||lx===chunkSize-1||ly===chunkSize-1)border++;
        if(i%997===0||i===size-1) {
            const name=lx+','+ly;
            let block=s.getChunk(cx,cy,{generateIfMissing:false});
            if(!block)block=s.storeChunk({x:cx,y:cy,observations:new Map()});
            assert(!block.observations.has(name));
            const id=version+'/'+seed+'/'+hash+'/'+token;
            const observation=Object.freeze({id,token,parent,z,q,temperature,sea,anchor});
            block.observations.set(name,observation);
            assert.equal(s.getChunk(cx,cy,{generateIfMissing:false}).observations.get(name),observation);
            stored++;
        }
    }
    assert(negative>0&&border>0&&stored>0&&maxError<1e-8);
    assert(!s.getChunk(w+1,h+1,{generateIfMissing:false}));
    return {zoom,origin,offset:[offsetX,offsetY],negative,border,stored,maxError,keys:tiles.size};
}
const reports=[roundtrip(config.cameraZoomMin,[w/2,h/2],31.25,-67.75),
               roundtrip(1,[1,1],-300,242),
               roundtrip(config.cameraZoomMax,[w-1,h-1],-102.875,900.25)];
certify(bytes,meta);
process.stdout.write(JSON.stringify({reports,chunkSize,tileWidth,tileHeight,unchanged:true,
    wire:expected,invalidRejected:3,runtimeIntegrated:false}));
