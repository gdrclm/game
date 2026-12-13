'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {api,m,deliver,kinematics,segments,orient,polarity,mix,volcano}=require('./source.cjs');
const {hash,sizes,count,read}=require('../local-material/material.cjs');
const roots=require('../local-material/registry.json');
const earth=require('../earth/ledger.json');
const {reference,coupled}=require('../earth/lab.cjs');
const {ref}=reference('volumeMean');
const old=require('../local-material/results.json').rows;
const zero=Array(count).fill(0);
const args={worldBounds:sizes,finiteContact:true,transmitRidgeLoad:true,independentSeaLevel:true,useObservedPlateContacts:true};
const diff=(a,b)=>a.map((v,i)=>v-b[i]);
function verifyH(){
    assert.equal(old.filter(r=>r.normal.ranks.aperture.winner!==r.normal.ranks.center.winner).length,3);
    assert.equal(old.flatMap(r=>r.countJoint.filter(s=>s.both&&r.normal.guides.some(g=>g.id===s.id))).length,12);
    assert.equal(old[3].stats.alternative.wetDry,221);
    assert.deepEqual(old[3].normal.hot.find(v=>v.id==='plate_01').fixed,[]);
    const v=old[0].publication.bodies.find(b=>b.landCells===1515);
    assert.deepEqual([v.continentalCells,v.largestContinentalPatchCells],[793,569]);
    assert.equal(m.getContinentMinimumSize(count),819);
}
function attach(B,d,quiet,capture,label=()=> 'kinematic'){
    Object.assign(api,{attach:d,foundation:B,quiet,label,motion:v=>v,capture});
}
function field(macroSeed,B,d,quiet=false,label,motion){
    let out;
    const stop=Symbol();
    attach(B,d,quiet,(I,X,share)=>{out={I,X,share};throw stop;},label);
    if(motion)api.motion=v=>({...v,plateMotionVectors:motion});
    try{
        const skeleton=m.generateObservedContactTectonicSkeleton({...args,macroSeed});
        const data=skeleton.outputs.intermediateOutputs;
        assert.equal(hash(data.arcFormationHelper.arcGuides),hash(d.arcs));
        assert.equal(hash(data.hotspotVolcanicSeedHelper.hotspotSeeds),hash(d.prepared));
        assert.equal(hash(data.basinSeeds.basinSeeds),hash(d.selected));
        assert.equal(skeleton.outputs.fields.ridgeDirectionField.loadModel,'winning_ridge_load_v1');
        m.createReliefElevationPipeline({...args,macroSeed,tectonicSkeleton:skeleton});
    }catch(error){if(error!==stop)throw error;}
    finally{delete api.attach; delete api.capture; delete api.foundation; api.quiet=false;}
    assert(out);
    return out;
}
function exchange(raw,q,share){
    const sample=m.sampleContinentalCrust;
    try{
        m.sampleContinentalCrust=()=>q;
        const values=m.applyCrustReliefResponse(zero.map(()=>.5),raw,sizes,share).map(x=>x-.5);
        assert(Math.abs(values.reduce((a,b)=>a+b))<1e-10);
        return values;
    }finally{m.sampleContinentalCrust=sample;}
}
function checkLinks(d,k){
    const ids=k.plates.map(p=>p.plateId);
    assert.equal(new Set(d.parts.map(p=>p.id)).size,d.parts.length);
    for(const g of d.arcs){
        const part=d.parts.find(t=>t.id===g.segment);
        assert(part&&part.parent===g.sourceBoundaryId);
        assert.equal(g.seed,m.deriveMacroSubSeed(k.macroSeed,g.namespace));
        assert.equal(g.carrierPlateId,k.rows.find(r=>r.boundaryId===part.parent).plateIds[Number(part.sign>0)]);
    }
    for(const s of d.ledger){
        assert(ids.includes(s.id)&&s.id===s.c.sourcePlateId);
        if(s.ref)assert(d.prepared.some(p=>p.hotspotSeedId===s.ref&&p.sourcePlateId===s.id));
    }
}
function tests(k,cells,d,B,active){
    const a={core:1,margin:0,pair:[...zero.slice(0,6),4,10,5,14,3,9]};
    const b={core:0,margin:0,pair:[...zero.slice(0,6),1,3,2,6,2,6]};
    const n=k.rows[0].boundaryVector;
    const bow=(p,q,axis)=>[axis.x,axis.y].map(v=>polarity(p,q).sign*v);
    const reverse={x:-n.x,y:-n.y};
    assert.deepEqual(bow(a,b,n),bow(b,a,reverse));
    assert.deepEqual(bow(a,b,reverse),bow(b,a,n));
    assert.equal(polarity(a,a).sign,0);
    assert.equal(polarity(a,b).sign,-1);
    assert.throws(()=>polarity(a,{}));
    let prev=1;
    for(const core of [0,1e-12,.01,.25,.5,.75,.99,1-1e-12,1]){
        const v=mix({core,margin:0});
        assert(v.bias<=prev&&v.bias>=.42&&v.ocean===1-core);
        prev=v.bias;
        const t={core:0,margin:core};
        assert.equal(mix(t,true).bias,.74);
        assert.equal(mix(t).bias,v.bias);
    }
    assert.throws(()=>checkLinks({...d,ledger:[{...d.ledger[0],id:'absent'}]},k));
    if(d.arcs.length)assert.throws(()=>checkLinks({...d,arcs:[{...d.arcs[0],segment:'broken'}]},k));
    for(const part of d.parts){
        const row=k.rows.find(r=>r.boundaryId===part.parent);
        const n=row.boundaryVector;
        const oriented=orient(row,part.sign);
        assert.deepEqual(oriented,orient(row,part.sign,{x:-n.x,y:-n.y}));
        assert.deepEqual(oriented,orient({...row,plateIds:row.plateIds.slice().reverse()},-part.sign));
        if(!part.sign)assert.equal(oriented,null);
    }
    const [i,j]=d.parts.find(p=>p.sign).faces[0];
    const change=c=>segments(k,c,false).parts.find(t=>t.faces.some(f=>f[0]===i&&f[1]===j)).sign;
    const copy=cells.slice();
    copy[i]=cells[j];
    assert.equal(change(copy),0);
    copy[j]=cells[i];
    assert.equal(change(copy),-change(cells));
    const original=polarity(cells[i],cells[j]);
    assert.equal(polarity(cells[j],cells[j]).sign,0);
    assert.equal(polarity(cells[j],cells[i]).sign,-original.sign);
    const x=cells.slice();
    const site=d.ledger[0],index=site.area[0][0];
    const probe=()=>{
        api.raw=true;
        try{return volcano(k,d.arcs,x,false).ledger[0];}finally{api.raw=false;}
    };
    const away=(index+16384)%count;
    x[away]=a;
    assert.equal(hash(probe()),hash(site));
    x[index]=x[index].core>.5?b:a;
    assert.notEqual(probe().bias,site.bias);
    for(const [u] of site.area)x[u]=a;
    const dry=probe();
    assert.equal(dry.score,0);
    for(const [u] of site.area)x[u]=b;
    const wet=probe();
    assert.equal(wet.score,wet.o.hotspotStrength);
    assert.equal(hash(wet.area),hash(dry.area));
    assert.notEqual(wet.c.seedArea.influenceRadius,dry.c.seedArea.influenceRadius);
    for(const [u] of site.area)x[u]=cells[u];
    assert.equal(hash(probe()),hash(site));
    const relabel=kinematics(k.macroSeed,'relabel');
    assert.equal(hash(deliver(relabel,cells)),hash(d));
    assert.equal(hash(field(k.macroSeed,B,d,false,()=> 'continental')),hash(active));
    const reversed=kinematics(k.macroSeed,'reverse');
    const changed=deliver(reversed,cells);
    assert.notEqual(hash(changed),hash(d));
    const reverseField=field(k.macroSeed,B,changed,false,undefined,reversed.motion);
    assert.notEqual(hash(reverseField.I),hash(active.I));
    assert.equal(hash(changed.parts.map(p=>p.faces)),hash(d.parts.map(p=>p.faces)));
    assert.equal(hash(deliver(k,cells)),hash(d));
    return {i,j,original,site:index,away,dry:dry.c.hotspotStrength,wet:wet.c.hotspotStrength,
        reversed:hash(changed),reverseField:hash(reverseField),restored:hash(d)};
}
function prepare(folder,index,verify=true){
    verifyH();
    const root=roots[index],{seed}=root;
    const raw=fs.readFileSync(folder+'/'+seed+'-registry.json');
    assert.equal(hash(raw),root.registry);
    const cells=read(JSON.parse(raw),root);
    const before=hash(cells);
    const input=JSON.parse(fs.readFileSync(folder+'/'+seed+'-input.json'));
    const {macroSeed,inventory}=input,W=inventory.equivalentDepth;
    assert.deepEqual(m.referenceBasinWaterInventory(macroSeed,earth.H),inventory);
    const columns=input.columns.map(([t,rho],i)=>{
        const v=cells[i].pair;
        assert(Math.abs(t-v[0]-v[2]-v[4]-v[6]-v[8]-v[10])<1e-9);
        assert(Math.abs(t*rho-v[1]-v[3]-v[5]-v[7]-v[9]-v[11])<1e-9);
        return {thickness:t*earth.H/earth.analogues.volumeMean.HanalogKm,density:rho/earth.mantle[1]};
    });
    const water=(support,w=W)=>coupled({columns,ref,W:w,support});
    const B=water(zero).output.map(c=>c.free);
    const k=kinematics(macroSeed);
    assert.equal(k.digest,old[index].kinematics);
    const d=deliver(k,cells);
    checkLinks(d,k);
    const z=field(macroSeed,B,deliver(kinematics(macroSeed,'quiet'),cells),true);
    const active=field(macroSeed,B,d);
    const q=cells.map(c=>c.core);
    function run(v,x){
        const dx=exchange(x.X.map((t,i)=>B[i]+(t-z.X[i])),q,x.share);
        const displacement=diff(x.I,z.I);
        const free=B.map((u,i)=>u+(displacement[i]+dx[i]));
        const s=v.winner;
        const hot=m.depositInheritedHotspotChain(free,sizes,s?[{...s.o,hotspotSeedId:s.ref}]:[]);
        const rise=diff(hot.elevation,free).map(y=>y*(s?.ocean??0));
        const support=displacement.map((y,i)=>y+dx[i]+rise[i]);
        const solution=water(support);
        const signed=solution.output.map(c=>c.surface-solution.level);
        return {solution,signed,support,rise,chain:hot.hotspotChain,stats:{dx:hash(dx),movement:hash(displacement),
            rise:hash(rise),winner:s?.id??null,free:hash(support),signed:hash(signed),level:solution.level,
            load:solution.residual,water:solution.mean-W}};
    }
    const base=run(d,active),checks={};
    if(verify){
        checks.controls=tests(k,cells,d,B,active);
        const compare=(v,x=field(macroSeed,B,v))=>{
            const result=run(v,x);
            return {...result.stats,arcs:v.arcs.length,parts:v.parts.length,
                changed:result.signed.filter((t,i)=>(t>0)!==(base.signed[i]>0)).length};
        };
        checks.full=compare(deliver(k,cells,true));
        checks.upper=compare(deliver(k,cells,false,true));
        checks.joint=compare(deliver(k,cells,true,true));
        checks.noHot=compare({...d,winner:null,prepared:[],ledger:[]});
        api.raw=true;
        try{checks.noArcs=compare({...d,arcs:[],...volcano(k,[],cells,false)});}
        finally{api.raw=false;}
        checks.waterPlus=water(base.support,2*W).level;
        assert(checks.waterPlus>base.solution.level);
        assert.deepEqual(run(d,field(macroSeed,B,d)).stats,base.stats);
        assert.equal(hash(cells),before);
    }
    return {root,macroSeed,cells,q,B,d,active,columns,water,inventory,base,checks,material:before};
}
module.exports={prepare,roots,ref,args,attach,diff};
