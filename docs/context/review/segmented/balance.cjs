'use strict';
// Dual-area quadrature. Compensation length stays at the macro resolution.
// Do not count the fine-grained material again as a second independent uplift.
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {hash,count}=require('../local-material/material.cjs');
const {ref}=require('./physics.cjs');
const scale=require('../earth/ledger.json').analogues.volumeMean.kmPerV;
function balance(folder,{p,post,surface}){
    const file=folder+'/i/'+p.root.seed;
    const proof=JSON.parse(fs.readFileSync(file+'-proof.json'));
    const bytes=fs.readFileSync(file+'.bin');
    assert.equal(hash(bytes),proof.hash);
    assert.equal(proof.registry,p.root.registry);
    assert.deepEqual(surface.grid,proof.grid);
    const cols=new Float64Array(bytes.buffer,bytes.byteOffset,bytes.length/8);
    const n=count+surface.signed.length,free=new Float64Array(n);
    assert.equal(cols.length,n*5);
    const {width:w,originX:x,originY:y,subdivision:s}=surface.grid;
    const beta=ref.water;
    const lift=v=>post.level+v*(v<0?1-beta:1);
    const parent=j=>(x+(j%w)/s)+256*(y+Math.floor(j/w)/s);
    const anchor=j=>j%w%s===0&&Math.floor(j/w)%s===0;
    for(let i=0;i<count;i++)free[i]=post.output[i].free;
    let area=0,lo=Infinity,hi=-Infinity;
    for(let j=0;j<n-count;j++){
        const initial=surface.inherited[j];
        free[count+j]=anchor(j)?free[parent(j)]:lift(initial)+(surface.signed[j]-initial);
    }
    for(let i=0;i<n;i++){
        area+=cols[5*i];
        lo=Math.min(lo,free[i]);hi=Math.max(hi,free[i]);
    }
    assert.equal(area,count);
    const W=post.inventory;
    hi+=W;
    for(let t=0;t<60;t++){
        const mid=(lo+hi)/2;
        if(mid===lo||mid===hi)break;
        let v=0;
        for(let i=0;i<n;i++)v+=Math.max(0,mid-free[i])*cols[5*i];
        if(v<count*(1-beta)*W)lo=mid;else hi=mid;
    }
    const level=(lo+hi)/2;
    const rel=f=>(f-level)/(f<level?1-beta:1);
    const output=[],base=ref.thickness*(1-ref.density);
    let load=0,volume=0,rounded=0,seam=0,flips=0,minRoot=Infinity;
    for(let i=0;i<n;i++){
        const weight=cols[i*5],z=rel(free[i]),depth=Math.max(0,-z);
        const bed=free[i]-beta*depth;
        if(i<count)output.push({free:free[i],surface:bed,depth});
        if(weight){
            const t=cols[i*5+1]/scale,mass=cols[i*5+2]/(3.34*scale);
            const root=ref.depth+bed-t;
            assert(root>=0&&mass/t>beta&&mass/t<1);
            minRoot=Math.min(minRoot,root);
            const support=free[i]-(t-mass-base);
            load=Math.max(load,Math.abs(mass+root+beta*depth-(ref.depth-base+support)),
                Math.abs(depth-Math.max(0,level-bed)));
            volume+=weight*depth;
            rounded+=weight*Math.max(0,-(i<count?z:Math.fround(z)));
        }
        if(i<count)continue;
        const j=i-count;
        if(anchor(j)){
            assert.equal(output[parent(j)].surface,bed);
            seam++;
        }
        const original=surface.inherited[j];
        const move=v=>rel(lift(original)+(v-original));
        surface.inherited[j]=anchor(j)?z:move(original);
        surface.beforeWave[j]=anchor(j)?z:move(surface.beforeWave[j]);
        const path=surface.bedWithoutCuttingProcess;
        if(path.has(j)){
            const restored=move(path.get(j));
            if(restored>0&&z<=0)path.set(j,restored);else path.delete(j);
        }
        flips+=Number((surface.signed[j]>0)!==(z>0));
        surface.signed[j]=z;
        assert.equal(surface.signed[j]>0,z>0);
    }
    const mean=volume/count;
    assert(Math.abs(mean-W)<1e-11&&load<1e-11);
    return {solution:{level,inventory:W,mean,residual:load,output},cols,
        regional:{...proof,seam,flips,minRoot,serializedWaterError:rounded/count-W,
            signed:hash(Buffer.from(surface.signed.buffer))}};
}
module.exports={balance};
