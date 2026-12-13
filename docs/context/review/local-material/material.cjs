'use strict';
// An area witness always precedes a physical reading. No plate labels or geographic inputs.
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const hash=x=>createHash('sha256').update(Buffer.isBuffer(x)?x:JSON.stringify(x)).digest('hex');
const sizes={width:256,height:128};
const count=sizes.width*sizes.height;
const classes=['oceanic','continental','mixed'];
const roles={core:['D-','G1','G2','H1','I1'],margin:['C-','S-','T-','U-'],end:['A1'],background:['A1']};
function read(src,root){
    assert.equal(src.version,'local-registry-lab-v1');
    assert.equal(src.source,root.source);
    assert.equal(src.seed,root.seed);
    const owners=new Set(src.owners);
    assert.equal(owners.size,root.owners);
    const base=src.owners[0].split('/').slice(0,2).join('/')+'/A1';
    const pieces=src.pieces.map(([owner,idx,role,trace,polygon])=>{
        assert(Number.isSafeInteger(idx)&&Object.hasOwn(src.profiles,idx));
        const [type,pair]=src.profiles[idx];
        assert(roles[role].includes(type)&&pair.length===12&&pair.every(x=>Number.isFinite(x)&&x>=0));
        for(let i=0;i<12;i+=2)assert.equal(pair[i]===0,pair[i+1]===0);
        assert(role==='end'||role==='background'?owner===base:owners.has(owner));
        if(role==='margin'||role==='end'){
            const parent=trace.slice(0,trace.lastIndexOf('/'));
            assert(owners.has(parent)&&(role==='end'||parent===owner));
        }else assert.equal(trace,null);
        assert(/^[a-f0-9]{64}$/.test(polygon));
        return {owner,idx,role,type,pair};
    });
    assert.equal(pieces.length,root.pieces);
    assert.equal(src.cells.length,count);
    let links=0;
    const cells=src.cells.map(parts=>{
        let a=0,core=0,margin=0,previous=-1;
        const pair=Array(12).fill(0);
        for(const [id,w] of parts){
            assert(Number.isSafeInteger(id)&&id>previous&&id<pieces.length&&Number.isFinite(w)&&w>0);
            previous=id;
            const p=pieces[id];
            if(p.role==='core')core+=w;
            if(p.role==='margin')margin+=w;
            for(let k=0;k<12;k++)pair[k]+=p.pair[k]*w;
            a+=w;
            links++;
        }
        assert(Math.abs(a-1)<1e-10);
        return {core,margin,pair};
    });
    assert.equal(links,root.witnesses);
    return cells;
}
function integrate(cells,foot){
    const layers=Array(12).fill(0);
    let sum=0,core=0,margin=0;
    for(const [i,w] of foot){
        assert(Number.isSafeInteger(i)&&i>=0&&i<count&&Number.isFinite(w)&&w>0);
        const c=cells[i];
        assert(c);
        core+=c.core*w;
        margin+=c.margin*w;
        for(let k=0;k<12;k++)layers[k]+=w*c.pair[k];
        sum+=w;
    }
    assert(sum>0);
    let t=0,m=0;
    for(let i=0;i<12;i+=2){
        layers[i]/=sum;
        layers[i+1]/=sum;
        t+=layers[i]; m+=layers[i+1];
    }
    assert(t>0&&m>0&&m<3.34*t);
    return {core:core/sum,margin:margin/sum,layers,t,m,rho:m/t,buoyancy:t-m/3.34};
}
// Test the existing categorical lookup without a fictitious fractional mechanical law.
// Treat a domain containing both pure types as mixed. Limits assign margins wholly
// to one end member. The epsilon is only for rounding in polygon areas, never q.
function kind(sample,limit){
    assert(['low','high','unresolved'].includes(limit));
    if(limit==='unresolved'&&sample.margin>1e-10)return 'mixed';
    const q=sample.core+(limit==='high'?sample.margin:0);
    return q<=1e-10?'oceanic':q>=1-1e-10?'continental':'mixed';
}
function footprint({x,y},radius,consumer){
    assert(Number.isInteger(x)&&Number.isInteger(y)&&radius>0&&Number.isFinite(radius));
    assert(['basin','peak','source'].includes(consumer));
    const cells=[];
    for(let r=Math.max(0,Math.ceil(y-radius));r<=Math.min(127,y+radius);r++){
        for(let c=Math.max(0,Math.ceil(x-radius));c<=Math.min(255,x+radius);c++){
            const d=Math.hypot(c-x,r-y)/radius;
            if(d<1)cells.push([r*256+c,consumer==='basin'?(1-d)**2:consumer==='peak'?1-d*d:1]);
        }
    }
    return cells;
}
function publish(macro,cells,signed,root){
    assert.equal(cells.length,count);
    assert.equal(signed.length,count);
    assert(signed.every(Number.isFinite));
    const land=signed.map(x=>Number(x>0));
    const measure=q=>macro.measureContinentalBodies(land,q,256,128);
    const q=cells.map(c=>c.core);
    const plus=cells.map(c=>c.core+c.margin);
    const bodies=measure(q),upper=measure(plus);
    const supported=b=>macro.evaluateContinentalCrust({bodies:b},.5).supportedBodies.length;
    return {version:'certified-core-area-lab-v1',seed:root.seed,registry:root.registry,
        signed:hash(signed),fraction:hash(q),bodies,upper,counts:[supported(bodies),supported(upper)]};
}
module.exports={hash,sizes,count,classes,read,integrate,kind,footprint,publish};
