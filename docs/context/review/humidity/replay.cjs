'use strict';
// Independent evaluator of the captured operator. No world generation or RNG draws.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {gunzipSync}=require('node:zlib');
const {createHash}=require('node:crypto');
const hash=b=>createHash('sha256').update(b).digest('hex');
const signed=x=>Math.min(1,Math.max(0,x));
const rounded=x=>Number(signed(x).toFixed(6));
const modes=['original','noOcean','noShelf','noInvasion','noSupply','noFetch','noLocal','noNoise',
    'reverseFetch','reverseShadow','reverseBoth','minimumSpeed','minFetchSpeed','minShadowSpeed','extended','noMountain',
    'noElevation','noShadow','noBoost','noRelief'];

function run(d,mode) {
    assert(modes.includes(mode));
    const {width:w,height:h}=d, n=w*h;
    const baseline=mode==='original';
    const src=new Float64Array(n),bar=new Float64Array(n);
    const humidity=[],wet=[],firstHit=[],clipped=[];
    for(let i=0;i<n;i++) {
        const [lat,o,s,m,stock]=d.source[i];
        const [land,z,mountain]=d.terrain[i];
        const ocean=mode==='noOcean'?0:o, shelf=mode==='noShelf'?0:s;
        const invasion=mode==='noInvasion'?0:m;
        src[i]=mode==='noSupply'?0:signed((ocean*.56+shelf*.24+invasion*.2)*(.48+lat*.52));
        const strong=mode==='noMountain'?0:mountain;
        const high=mode==='noElevation'?0:signed((z-.58)/.42);
        bar[i]=(mode==='noRelief'||land<=.35)?0:rounded(strong*.72+high*.28);
        if(baseline) {
            assert.equal(src[i],stock,'local source');
            assert.equal(bar[i],d.shadow[i][0],'barrier');
        }
    }
    const back=mode==='reverseBoth'||mode==='reverseFetch'?-1:1;
    const relief=mode==='reverseBoth'||mode==='reverseShadow'?-1:1;
    for(let i=0;i<n;i++){
        const x=i%w,y=Math.floor(i/w),[vx,vy,speed]=d.wind[i];
        assert(Math.abs(Math.hypot(vx,vy)-1)<1e-12 && speed>=0 && speed<=1);
        const fetchSpeed=(mode==='minimumSpeed'||mode==='minFetchSpeed')?0:speed;
        const shadowSpeed=(mode==='minimumSpeed'||mode==='minShadowSpeed')?0:speed;
        const local=mode==='noLocal'?0:src[i];
        const at=(u,v)=>Math.min(w-1,Math.max(0,u))+w*Math.min(h-1,Math.max(0,v));
        let mass=.5*local, weight=.5, hit=src[i]>0?0:-1, edge=0;
        // Beyond four samples stop at the edge, never repeat a boundary source indefinitely.
        for(let j=1; ;j++){
            const u=Math.round(x-back*j*vx),v=Math.round(y-back*j*vy);
            const outside=u<0||u>=w||v<0||v>=h;
            if(j>4 && (mode!=='extended'||outside))break;
            if(outside)edge++;
            const idx=at(u,v);
            const f=Math.pow(.68,j)*(.75+fetchSpeed*.25);
            if(baseline){
                const k=4*i+j-1;
                assert.equal(idx,d.samples[k],'address');
                assert.equal(src[idx],d.sampleValues[k],'sample');
                assert.equal(f,d.sampleWeights[k],'weight');
            }
            if(hit<0 && src[idx]>0)hit=j;
            if(mode!=='noFetch')mass+=src[idx]*f;
            weight+=f;
        }
        const noise=mode==='noNoise'?0:d.transport[i][2];
        const vapor=rounded(mass/weight+noise);
        const before=rounded(vapor*.72+local*.16+d.source[i][0]*.12);
        let wall=0,total=0;
        for(let j=1;j<=6;j++){
            const idx=at(Math.round(x-relief*j*vx),Math.round(y-relief*j*vy));
            if(baseline)assert.equal(idx,d.upwindSamples[6*i+j-1],'barrier address');
            const f=Math.pow(.7,j)*(.72+shadowSpeed*.28);
            wall+=bar[idx]*f;
            total+=f;
        }
        const up=wall/total, nudge=up>0?d.shadow[i][2]:0;
        const loss=mode==='noShadow'?0:rounded(up*(1-bar[i]*.45)*(.58+shadowSpeed*.42)+nudge);
        const gain=mode==='noBoost'?0:rounded(bar[i]*vapor*.16);
        const after=rounded(before-loss*.38+gain);
        if(baseline){
            assert.deepEqual([mass,weight,noise,vapor,before],d.transport[i],'transport');
            assert.deepEqual([bar[i],up,d.shadow[i][2],loss,gain,after],d.shadow[i],'shadow');
            assert(Math.abs(noise)<=.0125 && Math.abs(d.shadow[i][2])<=.0075);
            if(hit<0)assert(vapor<=.0125 && after<=.131);
        }
        wet.push(after);
        humidity.push(vapor);
        firstHit.push(hit);
        clipped.push(edge);
    }
    return {wet,humidity,firstHit,clipped};
}

if(require.main===module){
    const raw=gunzipSync(fs.readFileSync(process.argv[2]));
    const d=JSON.parse(raw);
    assert.deepEqual([d.width,d.height],[256,128]);
    const n=d.width*d.height;
    for(const k of ['source','wind','transport','terrain','shadow','thermal','forms','final','firstWet',
        'firstOcean','firstLand','samples','sampleValues','sampleWeights','upwindSamples']){
        const factor=k==='upwindSamples'?6:k.startsWith('sample')?4:1;
        assert.equal(d[k].length,n*factor,k);
        assert(d[k].flat().every(Number.isFinite));
    }
    const baseline=run(d,'original');
    const edits={};
    for(const mode of modes.slice(1)){
        const value=run(structuredClone(d),mode);
        edits[mode]=mode==='extended'?value:value.wet;
    }
    const bad=structuredClone(d);
    bad.samples[0]=(bad.samples[0]+1)%n;
    assert.throws(()=>run(bad,'original'),/address/);
    const badBarrier=structuredClone(d);
    badBarrier.shadow[0][0]+=1;
    assert.throws(()=>run(badBarrier,'original'),/barrier/);
    assert.deepEqual(run(d,'original'),baseline);
    assert.equal(hash(JSON.stringify(d)),hash(raw));
    fs.writeFileSync(process.argv[3],JSON.stringify({seed:d.seed,sha256:hash(raw),baseline,edits}));
}
module.exports={run};
