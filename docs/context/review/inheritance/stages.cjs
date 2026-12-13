'use strict';
// Use I's exact closed-over field and exchange functions without changing I.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const Module=require('node:module');
const file=require.resolve('../segmented/physics.cjs');
const mod=new Module(file,module);
mod.filename=file;
mod._compile(fs.readFileSync(file,'utf8')+'\nObject.assign(module.exports,{field,exchange});',file);
const {field,exchange,prepare,roots,diff}=mod.exports;
const {api,kinematics,facesFor,deliver,volcano,m,hook}=require('../segmented/source.cjs');
const {hash,count,sizes}=require('../local-material/material.cjs');
const {coupled}=require('../earth/lab.cjs');
const {ref}=mod.exports;
const dir=process.argv[2];
const zero=Array(count).fill(0);
const mean=x=>x.reduce((a,b)=>a+b)/count;
const withoutHot=v=>({...v,prepared:[],winner:null});
const bare=v=>({...withoutHot(v),arcs:[]});
function run(index){
    const p=prepare(dir,index,false);
    const {macroSeed:seed,B,root,cells,q,columns,d,inventory,base}=p;
    const k=kinematics(seed),quiet=deliver(kinematics(seed,'quiet'),cells);
    const {owners}=facesFor(k);
    const profile=hook.systems.worldgenPhase0.createPhase0OrchestrationAdapter().run(root.seed).outputs;
    assert.equal(seed,profile.phase0Bundle.worldSubSeedMap.macroGeographySeed);
    assert.equal(require('../bounded/results.json').rows[index].key,m.deriveMacroSubSeed(seed,'macro.inheritedBodies.labV1'));
    const before=hash([B,columns,k.digest,d,inventory]);
    const stages={},fields={};
    const save=(name,support,water=p.water,winner=null)=>{
        const v=water(support);
        const signed=v.output.map(r=>r.surface-v.level);
        fields[name]=signed;
        stages[name]={level:v.level,stock:v.inventory,water:v.mean-v.inventory,load:v.residual,
            signed:hash(signed),support:hash(support),winner};
        assert.equal(v.inventory,inventory.equivalentDepth);
        return signed;
    };
    function channel(v,z,b=B,active=field(seed,b,v)){
        const motion=diff(active.I,z.I);
        const dx=exchange(active.X.map((t,i)=>b[i]+(t-z.X[i])),q,active.share);
        const bottom=b.map((x,i)=>x+(motion[i]+dx[i]));
        const s=v.winner;
        const hot=m.depositInheritedHotspotChain(bottom,sizes,s?[{...s.o,hotspotSeedId:s.ref}]:[]);
        const rise=diff(hot.elevation,bottom).map(x=>x*(s?.ocean??0));
        return {motion,dx,support:motion.map((a,i)=>a+dx[i]+rise[i])};
    }
    function withArcs(arcs,radius){
        const prior=api.DEFAULT_HOTSPOT_BASE_RADIUS_RATIO;
        api.raw=true;
        try{
            if(radius)api.DEFAULT_HOTSPOT_BASE_RADIUS_RATIO=radius/128;
            return {...d,arcs,...volcano(k,arcs,cells,false)};
        }finally{api.DEFAULT_HOTSPOT_BASE_RADIUS_RATIO=prior;api.raw=false;}
    }
    const calm=field(seed,B,quiet,true);
    const all=channel(d,calm,B,p.active);
    assert.equal(hash(all.support),base.stats.free);
    const cold=field(seed,B,bare(quiet),true);
    const plain=channel(bare(d),cold);
    const arcs=channel(withoutHot(d),cold);
    save('inherited',zero);
    save('contact',plain.motion);
    save('exchange',plain.support);
    save('arcs',arcs.support);
    save('hotSignals',diff(all.support,base.rise));
    save('pre',all.support,p.water,d.winner.id);
    // Relative to the same matched reference as I, including its background intraplate sources.
    for(const [name,v] of Object.entries({noArcs:withArcs([]),longOnly:withArcs(d.arcs.filter(a=>a.coverage===1)),
        center:withArcs(d.arcs,1),noHot:withoutHot(d)})){
        save(name,channel(v,calm).support,p.water,v.winner?.id);
    }
    save('noExchange',diff(all.support,all.dx));
    const reverse=kinematics(seed,'reverse'),rev=deliver(reverse,cells);
    const rz=field(seed,B,quiet,true,undefined,reverse.motion);
    save('reverse',channel(rev,rz,B,field(seed,B,rev,false,undefined,reverse.motion)).support,p.water,rev.winner?.id);
    // Remove spatial contrast from the column budget only. Preserve total thickness and mass.
    const t=mean(columns.map(c=>c.thickness)),rho=mean(columns.map(c=>c.thickness*c.density))/t;
    const flat=support=>coupled({columns:columns.map(()=>({thickness:t,density:rho})),ref,W:inventory.equivalentDepth,support});
    const uniform=flat(zero).output.map(c=>c.free);
    save('homogeneous',zero,flat);
    save('fixedDisplacement',all.support,flat);
    save('noBedContrast',channel(d,field(seed,uniform,quiet,true),uniform).support,flat);
    // Suppress *only* within-owner profile contrast at fixed total T and mass.
    // Pick by projected source area, before inspecting any shoreline.
    const reg=JSON.parse(fs.readFileSync(dir+'/'+root.seed+'-registry.json'));
    const totals=new Map();
    for(const cell of reg.cells)for(const [id,w] of cell){
        const [owner,,role]=reg.pieces[id];
        if(role==='core')totals.set(owner,(totals.get(owner)||0)+w);
    }
    const [target,area]=[...totals].sort((a,b)=>b[1]-a[1])[0];
    const earth=require('../earth/ledger.json');
    const scale=earth.H/earth.analogues.volumeMean.HanalogKm;
    const mask=reg.cells.map(cell=>{
        let a=0,t=0,m=0;
        for(const [id,w] of cell){
            const [owner,idx,role]=reg.pieces[id];
            if(owner!==target||role!=='core')continue;
            a+=w;
            const [,v]=reg.profiles[idx];
            for(let j=0;j<12;j+=2){
                t+=v[j]*w*scale;
                m+=v[j+1]*w*scale/earth.mantle[1];
            }
        }
        return {a,t,m};
    });
    const T=mask.reduce((s,c)=>s+c.t,0)/area,M=mask.reduce((s,c)=>s+c.m,0)/area;
    const local=columns.map((c,i)=>{
        const x=mask[i];
        if(!x.a)return c;
        const thickness=c.thickness+T*x.a-x.t;
        const density=(c.density*c.thickness+M*x.a-x.m)/thickness;
        return {thickness,density};
    });
    for(const get of [c=>c.thickness,c=>c.thickness*c.density]){
        assert(Math.abs(mean(local.map(get))-mean(columns.map(get)))<1e-12);
    }
    const smooth=support=>coupled({columns:local,ref,W:inventory.equivalentDepth,support});
    const v=smooth(zero);
    const localB=v.output.map(c=>c.free);
    let flips=0,affected=0;
    for(let i=0;i<count;i++){
        if(!mask[i].a)assert.equal(localB[i],B[i]);
        else affected++;
        if((localB[i]>stages.inherited.level)!==(B[i]>stages.inherited.level))flips++;
    }
    save('localHomogeneous',zero,smooth);
    save('localFixed',all.support,smooth);
    save('localResponse',channel(d,field(seed,localB,quiet,true),localB).support,smooth);
    const localExperiment={target,area,affected,fixedLevelFlips:flips,T,M};
    assert.equal(hash([B,columns,k.digest,d,inventory]),before);
    assert.equal(hash(channel(d,calm).support),hash(all.support));
    const old=require('../segmented/checks.json')[index];
    for(const key of ['noHot','noArcs'])assert.equal(stages[key].signed,old.checks[key].signed);
    assert.equal(stages.pre.signed,old.base.signed);
    const info={seed:root.seed,profile:profile.phase0Bundle,macroSeed:seed,inventory,source:root.registry,
        signature:before,localExperiment,stages,restored:true};
    const prefix=dir+'/j/'+root.seed;
    fs.writeFileSync(prefix+'-stages.json',JSON.stringify({info,fields,owners,all}));
    console.log(root.seed,info.stages.inherited.level);
}
for(let i=0;i<roots.length;i++)run(i);
