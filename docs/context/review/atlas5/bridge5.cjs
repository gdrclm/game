'use strict';
// A separate consumer. No access to world generation. Authenticated physical addresses are never chart coordinates.
const fs=require('node:fs');
const {join,resolve}=require('node:path');
const assert=require('node:assert/strict');
const {compileFunction}=require('node:vm');
const {createHash}=require('node:crypto');
const path=resolve(__dirname,'../../../../js');
const source=file=>fs.readFileSync(join(path,file+'.js'),'utf8');
const env=source('config');
assert.match(env,/^const gameConfig = /);
const config=compileFunction(env.slice(0,env.indexOf('const colors ='))+'\nreturn gameConfig;')();
const {chunkSize}=config;

function view(){
    const Game={config,systems:{},canvas:{width:config.canvasWidth,height:config.canvasHeight},
        camera:{offset:{x:0,y:0}},state:{loadedChunks:{},loadedChunkCount:0}};
    for(const file of ['utils','render/camera-system','world/chunk-store'])
        compileFunction(source(file),['window'],{filename:file})({Game});
    assert.equal(Game.systems.generateChunk,undefined);
    return Game;
}
const file=fs.readFileSync(process.argv[2]);
const header=fs.readFileSync(0);
const digest=process.argv[3];
function authenticate(bytes,manifest){
    if(createHash('sha256').update(bytes).update(manifest).digest('hex')!==digest)
        throw new Error('incompatible bytes or header');
    return JSON.parse(manifest);
}
const meta=authenticate(file,header);
function decode(info){
    const {size,version,macro:N,steps:n}=info;
    if(info.protocol!=='atlas5-measurements-1'||version!=='worldgen-v1-06a2m-atlas-5'||
        N!==32768||!Number.isSafeInteger(n)||n<=0||Math.abs(info.seconds*n-7776000)>1e-8||
        info.observedYear!==3||info.order!=='little')throw new Error('incompatible lab revision');
    assert(Number.isSafeInteger(info.seed)&&info.seed>=0&&info.seed<=4294967295);
    for(const id of [info.identity,info.mesh,info.timeline,info.schedule,info.addresses,info.local,
         info.ownerDigest,...info.stages])assert.match(id,/^[a-f0-9]{64}$/);
    assert.deepEqual(info.events,['warm','flood','ocean','lake','flow','renewed']);
    assert.deepEqual(info.timing,['minK','maxK','warmSeconds']);
    assert.deepEqual(info.seasonKeys,Object.keys(info.columns).sort());
    assert.equal(info.seasonKeys.length,46);
    assert.equal(info.stages.length,12);
    assert.deepEqual(info.localKeys,['coldSignal','heatSignal','humiditySignal','drynessSignal',
        'climateExposureSignal','seasonalityStrength','annualSwingStrength','environmentalCycleClarity']);
    assert.deepEqual(info.columns.temperature,['K','step mean']);
    const table=Object.create(null);
    const expected={
        z:[size],token:[size],parent:[size],macro:[3,N],pressureAndRhythm:[N,8],
        thermal:[3,12,N],observations:[46,12,N],clock:[4*n,6,N/8]};
    for(const key of ['ancestor','body','climate','rock','drainage','drainTo','drainEnd','sea'])expected[key]=[N];
    const layout=Object.entries(info.layout).sort((a,b)=>a[1].offset-b[1].offset);
    assert.equal(layout.length,Object.keys(expected).length);
    let next=0;
    for(const [key,item] of layout){
        const {type,shape,offset,bytes}=item;
        const decimal=['z','macro','thermal','observations','pressureAndRhythm'].includes(key);
        assert.equal(type,decimal?'<f8':key==='clock'?'|u1':'<i4');
        const C=decimal?Float64Array:key==='clock'?Uint8Array:Int32Array;
        assert.deepEqual(shape,expected[key]);
        assert.equal(next,offset);
        const length=shape.reduce((x,y)=>x*y,1);
        assert.equal(bytes,length*C.BYTES_PER_ELEMENT);
        table[key]=new C(file.buffer,file.byteOffset+offset,length);
        next+=bytes;
    }
    assert.equal(next,file.length);
    return table;
}
const a=decode(meta);
const {size,macro:N,steps:n,seed,identity,version}=meta;
const seasonLength=n*meta.seconds;
function observe(key,q,v){
    const k=meta.seasonKeys.indexOf(key);
    if(k<0||!Number.isSafeInteger(q)||!Number.isSafeInteger(v)||q<0||q>=12||v<0||v>=N)
        throw new RangeError('unknown source coordinate');
    return a.observations[(k*12+q)*N+v];
}
function mark(t,k,v){
    if(!Number.isSafeInteger(t)||t<0||t>=4*n||!Number.isSafeInteger(v)||v<0||v>=N||
            !Number.isSafeInteger(k)||k<0||k>=6)throw new RangeError('unknown time or address');
    return (a.clock[(6*t+k)*(N/8)+(v>>3)]>>(v%8))&1;
}
const counts=new Uint8Array(N);
const sums=new Float64Array(N);
const keys=new Set();
let worst=0;
for(let i=0;i<size;i++){
    const t=a.token[i],p=a.parent[i],parent=t<0?-1-t:Math.floor(t/64);
    assert(parent>=0&&parent<N&&parent===p&&!keys.has(t));
    keys.add(t);
    const factor=t<0?64:1;
    assert(Number.isFinite(a.z[i])&&(a.z[i]<=0)===(a.sea[p]>=0));
    counts[p]+=factor;
    sums[p]+=a.z[i]*factor/64;
}
for(let i=0;i<N;i++){
    assert(counts[i]===64&&a.ancestor[i]>=0&&a.ancestor[i]<N&&a.climate[i]>=0&&a.rock[i]>=0);
    assert(a.macro[i]>=0&&a.macro[i]<=1+1e-12&&a.macro[N+i]>=0&&a.macro[N+i]<=1);
    worst=Math.max(worst,Math.abs(sums[i]-a.macro[2*N+i]));
    assert((a.drainage[i]>=0)===(a.sea[i]<0));
    assert((a.drainEnd[i]>=0)===(a.sea[i]<0));
    for(let j=0;j<12;j++){
        const T=observe('temperature',j,i);
        const h=a.thermal[24*N+j*N+i];
        assert(T>0&&T>=a.thermal[j*N+i]-1e-10&&T<=a.thermal[12*N+j*N+i]+1e-10);
        assert(h>=0&&h<=seasonLength+1e-7);
        if(j>=8){
            const tick=(j-7)*n-1;
            assert.equal(mark(tick,1,i),+(observe('lake',j,i)>0));
            assert.equal(mark(tick,2,i),+(observe('open',j,i)>0));
            assert.equal(mark(tick,3,i),mark(tick,0,i)*mark(tick,1,i));
        }
    }
}
assert(worst<1e-13);
for(const value of a.observations)assert(Number.isFinite(value));
for(const value of a.pressureAndRhythm)assert(value>=0&&value<=1);
function roundtrip(zoom,origin,ox,oy){
    const game=view();
    const {utils:u,camera:c,worldChunkStore:s}=game.systems;
    game.camera.offset={x:ox,y:oy};
    zoom=c.setZoom(zoom);
    const cw=game.canvas.width/2,ch=game.canvas.height/2;
    const h=createHash('sha256');
    let border=0,negative=0,largest=0,stored=0;
    for(let i=0;i<size;i++){
        const t=a.token[i],p=a.parent[i];
        const x=8*(p%256)+(t>=0?t%8:0)-origin[0];
        const y=8*Math.floor(p/256)+(t>=0?Math.floor(t%64/8):0)-origin[1];
        const loc=c.isoToScreen(x,y);
        const q=u.screenToIso(cw+zoom*(loc.x-cw),ch+zoom*(loc.y-ch),ox,oy);
        const X=Math.round(q.x),Y=Math.round(q.y);
        assert(X===x&&Y===y);
        largest=Math.max(largest,Math.abs(x-q.x),Math.abs(y-q.y));
        const {chunkX:cx,chunkY:cy}=s.getChunkCoordinatesForWorld(X,Y);
        const {localX:lx,localY:ly}=s.getLocalCoordinatesForWorld(X,Y);
        assert(lx>=0&&ly>=0&&lx<chunkSize&&ly<chunkSize&&cx*chunkSize+lx===x&&cy*chunkSize+ly===y);
        if(x<0||y<0)negative++;
        if(lx*ly===0||lx===chunkSize-1||ly===chunkSize-1)border++;
        if(i%997===0||i===size-1){
            const address=version+'/'+seed+'/'+identity+'/'+t;
            const key=lx+','+ly;
            let block=s.getChunk(cx,cy,{generateIfMissing:false});
            if(!block)block=s.storeChunk({x:cx,y:cy,bindings:new Map()});
            assert(!block.bindings.has(key));
            const j=i%12,tick=i%(4*n);
            const binding=Object.freeze({address,parent:p,z:a.z[i],source:a.ancestor[p],
                climate:a.climate[p],drainage:a.drainage[p],season:j,precipKgM2:observe('precip',j,p),
                heatK:observe('temperature',j,p),dryness:a.pressureAndRhythm[8*p+3],year:3,tick,
                warm:mark(tick,0,p),renewal:mark(tick,5,p)});
            block.bindings.set(key,binding);
            const v=s.getChunk(cx,cy,{generateIfMissing:false}).bindings.get(key);
            assert.equal(v,binding);
            h.update(JSON.stringify(v));
            stored++;
        }
    }
    assert(border>0&&negative>0&&stored>0&&largest<1e-8);
    return {zoom,source:h.digest('hex'),largest,border,negative,stored};
}
const views=[roundtrip(config.cameraZoomMin,[1024,512],31.25,-67.75),
    roundtrip(1,[1,1],-300,242),roundtrip(config.cameraZoomMax,[2047,1023],-102.875,900.25)];
assert.equal(new Set(views.map(r=>r.zoom)).size,3);
assert.equal(new Set(views.map(r=>r.source)).size,1);
assert.throws(()=>authenticate(file.subarray(8),header),/incompatible/);
assert.throws(()=>authenticate(file,Buffer.concat([header,Buffer.from(' ')])),/incompatible/);
assert.throws(()=>decode({...meta,version:'worldgen-v1-causal-streams'}),/revision/);
assert.throws(()=>decode({...meta,steps:n+1}),/revision/);
assert.throws(()=>decode({...meta,order:'big'}),/revision/);
assert.throws(()=>observe('temperature',12,0),RangeError);
assert.throws(()=>observe('unmeasured',0,0),RangeError);
assert.throws(()=>mark(4*n,1,1),RangeError);
assert.throws(()=>mark(0,1,N),RangeError);
authenticate(file,header);
process.stdout.write(JSON.stringify({version,seed,identity,digest,views,worst,negativeControls:9,
    bytes:file.length,allObservations:a.observations.length,allPositions:size,untouched:true,integrated:false}));
