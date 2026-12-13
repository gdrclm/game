'use strict';
// Run in a fresh process. Keep I untouched, swap only the regional owner and final attribution.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {hash,count}=require('../local-material/material.cjs');
const dir=process.argv[2],index=Number(process.argv[3]);
const seed=require('../local-material/registry.json')[index].seed;
const prefix=dir+'/j/'+seed;
const input=JSON.parse(fs.readFileSync(prefix+'-capture.json'));
const ledger=JSON.parse(require('node:zlib').gunzipSync(fs.readFileSync(dir+'/i/'+seed+'.json.gz')));
const compile=vm.compileFunction;
const state={};
function edit(src,key,value){
    assert.equal(src.split(key).length,2,key);
    return src.replace(key,value);
}
vm.compileFunction=(src,args,opt)=>{
    if(opt.filename.endsWith('/foundation/index.js')){
        src=edit(src,'worldgen-v1-06a2i-segmented','worldgen-v1-06a2j-inherited');
    }
    if(opt.filename.endsWith('/tectonic-skeleton-generator.js')){
        src=edit(src,'function getBoundaryFracturePotential(boundary) {',
            'api.fracturePotential=getBoundaryFracturePotential;function getBoundaryFracturePotential(boundary) {');
    }
    return compile(src,args,opt);
};
const {api,m}=require('../segmented/source.cjs');
vm.compileFunction=compile;
const {originals}=require('../segmented/integrate.cjs');
const {fractureMaskField:fracture}=input.tectonic;
const {influenceRadius}=fracture.influenceModel;
const winners=new Int16Array(count).fill(-1),max=new Float64Array(count);
const axes=ledger.rows.map((r,j)=>{
    const [a,b]=r.loadSpan;
    for(let i=0;i<count;i++){
        const w=m.finiteContact.finiteContactWeight(a,b,i%256,i>>8,influenceRadius,1);
        const strength=w*api.fracturePotential(r);
        if(strength>max[i]){
            max[i]=strength;
            winners[i]=j;
        }
    }
    const length=Math.hypot(b.x-a.x,b.y-a.y);
    const sign=b.x<a.x||(b.x===a.x&&b.y<a.y)?-1:1;
    return {x:sign*(b.x-a.x)/length,y:sign*(b.y-a.y)/length};
});
for(let i=0;i<count;i++)assert(Math.abs(max[i]-fracture.values[i])<1.01e-6);
const surfaceFile=require.resolve('../../../../js/worldgen/macro/regional-archipelago-surface.js');
let code=fs.readFileSync(surfaceFile,'utf8');
code=edit(code,'const trace = chain.trailVector;',`
    const noises=state.axes.map(t=>(u,v)=>texture(regionalSeed ^ 0x5e42ff,
        (u*t.x+v*t.y)*2.4,(t.y*u-t.x*v)*4.1));
    const trace = chain.trailVector;
    const terms=state.terms={fault:new Float64Array(size),volcanic:new Float64Array(size),
        wave:new Float64Array(size),seam:new Uint8Array(size)};
`);
code=edit(code,'const fault = localScale * coast * sample(fracture, width, height, x, y) * 0.036 * residual(faultNoise);',`
    const read=i=>fracture[i]>0?fracture[i]*residual(noises[state.winners[i]]):0;
    const at=Math.floor(x)+Math.floor(y)*width;
    const e=at%width===width-1?at:at+1;
    const down=at+width>=fracture.length?0:width;
    const fault = localScale * coast * 0.036 * interpolate(read(at),read(e),read(at+down),read(e+down));
`);
code=edit(code,'const proposed = base + volcanic + fault - wave;',`
    terms.fault[fine]=fault;terms.wave[fine]=wave;terms.volcanic[fine]=volcanic;
    const proposed = base + volcanic + fault - wave;
`);
code=edit(code,'if (mechanisms[fine] === 0 && (signed[fine] > 0) !== (base > 0)) {',`
    terms.seam[fine]=Number(signed[fine]!==Math.fround(proposed));
    if (mechanisms[fine] === 0 && (signed[fine] > 0) !== (base > 0)) {
`);
const modified={};
Object.assign(state,{axes,winners});
compile(code,['window','state'],{filename:surfaceFile})({Game:{systems:{worldgenMacro:modified}}},state);
const build=modified.buildRegionalArchipelagoSurface;
const old=originals.buildRegionalArchipelagoSurface;
const digest=v=>hash(Buffer.from(v.signed.buffer));
const delta=(a,b)=>{
    let cells=0,wetDry=0,offFault=0;
    for(let j=0;j<a.signed.length;j++){
        if(a.signed[j]===b.signed[j])continue;
        cells++;
        wetDry+=Number((a.signed[j]>0)!==(b.signed[j]>0));
        const {grid:g}=a;
        const x=g.originX+(j%g.width)/8,y=g.originY+Math.floor(j/g.width)/8;
        if(![Math.floor(x),Math.ceil(x)].some(u=>[Math.floor(y),Math.ceil(y)].some(v=>fracture.values[u+v*256]>0)))offFault++;
    }
    return {cells,wetDry,offFault};
};
const mismatch=s=>s.signed.reduce((n,z,i)=>n+Number(((s.inherited[i]>0)!==(z>0))!==(s.mechanisms[i]!==0)),0);
const trials={};
originals.buildRegionalArchipelagoSurface=arg=>{
    assert.equal(hash(arg.fracture),hash(fracture.values));
    const {x,y}=arg.chain.trailVector;
    const rotate={...arg,chain:{...arg.chain,trailVector:{x:-y,y:x}}};
    const prior=old(arg),perturb=old(rotate);
    assert.equal(hash(prior.vents),hash(perturb.vents));
    trials.rotatedI=delta(prior,perturb);
    assert.equal(trials.rotatedI.offFault,0);
    const current=build(arg);
    assert.equal(hash(current.vents),hash(prior.vents));
    trials.orientation=delta(current,prior);
    assert.equal(trials.orientation.offFault,0);
    trials.rotatedJ=delta(current,build(rotate));
    assert.equal(trials.rotatedJ.cells,0);
    const off={...arg,fracture:Array(count).fill(0)};
    const none=build(off);
    assert.equal(digest(none),digest(old(off)));
    trials.noFault=delta(current,none);
    const noVents={...arg,hotspotUplift:Array(count).fill(0)};
    // Use a dedicated dropped-operator branch rather than an invalid storm signal.
    const isolate=(key,replacement,options)=>{
        const local={};
        compile(edit(code,key,replacement),['window','state'])({Game:{systems:{worldgenMacro:local}}},state);
        return local.buildRegionalArchipelagoSurface(options);
    };
    const muted=options=>isolate('const wave = marineExposure ?', 'const wave = false ?',options);
    const variants={noVent:build(noVents),noWave:muted(arg),noFault:none,
        noLocal:muted({...off,hotspotUplift:noVents.hotspotUplift}),prior};
    for(const [name,v] of Object.entries(variants)){
        trials[name]=delta(current,v);
        fs.writeFileSync(prefix+'-'+name+'.f32',Buffer.from(v.signed.buffer));
    }
    const again=build(arg);
    assert.equal(digest(again),digest(current));
    state.variants=variants;
    return again;
};
const bal=require('../segmented/balance.cjs');
const solve=bal.balance;
bal.balance=(folder,ctx)=>{
    const s=ctx.surface;
    const before=ctx.post.level;
    const {ref}=require('../segmented/physics.cjs');
    const {fault,volcanic,wave,seam}=state.terms;
    const original=s.inherited.slice();
    const result=solve(folder,ctx);
    trials.missingBefore=mismatch(s);
    s.bedWithoutCuttingProcess.clear();
    const signAt=(i,z)=>{
        const f=before+original[i]*(original[i]<0?1-ref.water:1)+z-original[i];
        return (f-result.solution.level)/(f<result.solution.level?1-ref.water:1);
    };
    for(let i=0;i<s.signed.length;i++){
        const land=s.signed[i]>0;
        let mechanism=0;
        if(land!==(s.inherited[i]>0)){
            // Signed contributions only. Never assign emergence to a lowering term.
            if(seam[i])mechanism=4;
            else if(land)mechanism=volcanic[i]>Math.max(0,fault[i])?1:2;
            else mechanism=-fault[i]>wave[i]?2:3;
            if(!land&&mechanism!==4){
                const restored=signAt(i,original[i]+volcanic[i]+(mechanism===2?-wave[i]:fault[i]));
                if(restored>0)s.bedWithoutCuttingProcess.set(i,restored);
            }
        }
        s.mechanisms[i]=mechanism;
    }
    assert.equal(mismatch(s),0);
    trials.missingAfter=mismatch(s);
    // Re-equilibrate the same area partition at fixed W for every intervention.
    for(const [name,surface] of Object.entries(state.variants)){
        const res=solve(folder,{...ctx,surface});
        const v=res.solution;
        trials[name].balance={level:v.level,water:v.mean-v.inventory,load:v.residual,regionalFlips:res.regional.flips,
            signed:res.regional.signed};
        if(name==='prior')assert.equal(res.regional.signed,require('../segmented/'+seed+'-result.json').regional.signed);
        fs.writeFileSync(prefix+'-'+name+'.f32',Buffer.from(surface.signed.buffer));
    }
    fs.writeFileSync(prefix+'-experiment.json',JSON.stringify({trials,winners:Array.from(winners),axes}));
    for(const key of ['fault','volcanic','wave'])fs.writeFileSync(prefix+'-'+key+'.f32',Buffer.from(Float32Array.from(state.terms[key]).buffer));
    return result;
};
require('./replay.cjs');
