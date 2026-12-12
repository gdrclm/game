'use strict';
// Bounded contact experiment. Intercept the relief pipeline before exchange.
// The static reference and the active branch see the same local column.
const fs=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const hash=x=>require('node:crypto').createHash('sha256').update(JSON.stringify(x)).digest('hex');
const folder=process.argv[2];
const earth=require('../earth/ledger.json');
const cfg={};
const stop=Symbol();
const compile=vm.compileFunction;
function replace(src,a,b){
    assert.equal(src.split(a).length,2,a);
    return src.replace(a,b);
}
vm.compileFunction=(src,args,options)=>{
    if(options.filename.endsWith('/tectonic-skeleton-generator.js')){
        const seed='plateClass: choosePlateClass(rng, index),';
        src=replace(src,seed,'plateClass: probe.classAt(choosePlateClass(rng,index),index),');
        src=replace(src,'const sourcePlateClass = normalizeString(', 'let sourcePlateClass = normalizeString(');
        const site='const sampledUplift = readSerializedScalarFieldValue(upliftField, candidatePoint, 0);';
        src=replace(src,site,'if (probe.local) sourcePlateClass=probe.local(candidatePoint); '+site);
        const edge='function resolvePlateBoundaryClassification(input = {}, normalizedInput = normalizeInput(input), sourceOutputs = {}) {';
        src=replace(src,edge,edge+' if(probe.quiet) return {...input.plateBoundaryClassification,boundaryClassifications:[],boundaryCount:0};');
    }else if(options.filename.endsWith('/relief-elevation-generator.js')){
        // Remove the previous scalar background. Coordinate transport still uses
        // its original seed. Only the macro composite receives the new support.
        src=src.replace(/const coarseBias = .*?;/g,'const coarseBias = 0;');
        src=replace(src,'+ (coarseBias * componentWeights.coarseSeedBias)\n                );\n                const suppression = (\n                    (subsidence * componentWeights.subsidenceSuppression)\n                    + (fracture * componentWeights.fractureSuppression)\n                    + ((1 - baseMass)',
          '+ probe.B[cell]\n                );\n                const suppression = (\n                    (subsidence * componentWeights.subsidenceSuppression)\n                    + (fracture * componentWeights.fractureSuppression)\n                    + ((1 - baseMass)');
        const marker='const crust = sourceInputs.continentalCrust;';
        src=replace(src,marker,'probe.save(inheritedBlend,rawValues,componentWeights.rawBlend); '+marker);
    }else return compile(src,args,options);
    const script=compile(src,[...args,'probe'],options);
    return (...a)=>script(...a,cfg);
};
const {worldgenMacro:m}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
vm.compileFunction=compile;
const {reference,coupled}=require('../earth/lab.cjs');
const {ref}=reference('volumeMean');
const minus=(a,b)=>a.map((v,i)=>v-b[i]);
const plus=(a,b)=>a.map((v,i)=>v+b[i]);
const peak=x=>Math.max(...x.map(Math.abs));
const dist=(a,b)=>minus(a,b).filter(x=>Math.abs(x)>1e-10).length;
const rms=x=>Math.sqrt(x.reduce((s,v)=>s+v*v,0)/x.length);
const total=x=>x.reduce((s,v)=>s+v,0);
function trial(seed){
    const data=JSON.parse(fs.readFileSync(folder+'/'+seed+'-input.json'));
    const {macroSeed,width,height,columns:src,inventory,fractions}=data;
    const bounds={width,height};
    const args={macroSeed,worldBounds:bounds,independentSeaLevel:true,finiteContact:true,transmitRidgeLoad:true};
    const columns=src.map(([t,rho])=>({thickness:t*earth.H/earth.analogues.volumeMean.HanalogKm,density:rho/earth.mantle[1]}));
    const W=inventory.equivalentDepth;
    const zero=columns.map(()=>0);
    const initialHash=hash(data);
    const response=(support,w=W)=>coupled({columns,ref,W:w,support});
    const B=response(zero).output.map(c=>c.free);
    const q=fractions.map(([core,margin])=>core+margin/2);
    function branch(types,quiet,base){
        Object.assign(cfg,{classAt:(v,i)=>types?types[i]:v,quiet,B:base});
        const skeleton=m.generateObservedContactTectonicSkeleton(args);
        const k=skeleton.outputs.intermediateOutputs;
        const {plateSeeds:plates}=k.plateSeedDistribution;
        assert.equal(skeleton.outputs.fields.ridgeDirectionField.loadModel,'winning_ridge_load_v1');
        let out;
        cfg.save=(I,X,share)=>{out={I,X,share};throw stop;};
        try{m.createReliefElevationPipeline({...args,tectonicSkeleton:skeleton});}
        catch(e){if(e!==stop)throw e;}
        assert(out);
        return {...out,plates,hot:k.hotspotVolcanicSeedHelper.hotspotSeeds,
            kinematics:hash([plates.map(p=>p.seedPoint),k.plateMotionVectors.plateMotionVectors.map(r=>r.motionVector),
                k.plateBoundaryClassification.boundaryClassifications.map(r=>[r.boundaryId,r.loadSpan,r.relativeMotion])]),
            basin:hash(k.basinSeeds),fracture:skeleton.outputs.fields.fractureMaskField.values};
    }
    const original=branch(null,false,B);
    if(width===256){
        const archive=require('../columns/motion.json').rows.find(row=>row.seed===seed);
        assert.equal(hash(original.plates),archive.sources.plates);
    }
    const plates=original.plates;
    const crust=m.buildContinentalCrust(plates,bounds);
    const oldQ=Array.from(m.sampleContinentalCrust(crust));
    const index=p=>p.y*width+p.x;
    const counts=plates.map(()=>[0,0]);
    const local=plates.map(p=>q[index(p.seedPoint)]);
    for(let i=0;i<q.length;i++){
        const d=plates.map(({seedPoint:p})=>(p.x-i%width)**2+(p.y-Math.floor(i/width))**2);
        const k=d.indexOf(Math.min(...d));
        counts[k][0]+=q[i];
        counts[k][1]++;
    }
    const average=counts.map(([sum,n])=>sum/n);
    const cls=v=>v>.5?'continental':v<.5?'oceanic':'mixed';
    const types={existing:plates.map(p=>p.plateClass),point:local.map(cls),area:average.map(cls)};
    // Use the unmodified pairwise response with a temporary datum offset
    // only for the existing [0,1] guard. The offset cancels analytically.
    function exchange(x,carrier){
        const prev=m.sampleContinentalCrust;
        try{
            m.sampleContinentalCrust=()=>carrier;
            const y=m.applyCrustReliefResponse(zero.map(()=>.5),x,crust,original.share).map(v=>v-.5);
            assert(Math.abs(total(y))<1e-10);
            return y;
        }finally{m.sampleContinentalCrust=prev;}
    }
    function run(mode,base=B){
        cfg.local=mode==='site' ? p=>cls(q[index(p)]) : null;
        const chosen=mode==='site'?types.point:types[mode];
        const a=branch(chosen,false,base);
        const z=branch(chosen,true,base);
        assert.equal(a.kinematics,original.kinematics);
        const current=minus(a.I,z.I);
        const raw=plus(base,minus(a.X,z.X));
        const dx=exchange(raw,q);
        const geom=plus(current,dx);
        const pre=plus(base,geom);
        const volcano=m.depositInheritedHotspotChain(pre,bounds,a.hot);
        const rise=minus(volcano.elevation,pre);
        assert(Math.min(...rise)>=0);
        const all=plus(geom,rise);
        const states={};
        const origin=base===B?zero:minus(base,B);
        for(const [name,x] of Object.entries({only:zero,current,exchange:exchange(base,q),
              volcanic:minus(m.depositInheritedHotspotChain(base,bounds,a.hot).elevation,base),combined:all,
              noExchange:plus(current,rise),noVolcano:geom,restore:all})){
            const field=plus(x,origin);
            const balance=response(field);
            const mean=total(balance.output.map(c=>c.depth))/columns.length;
            assert(Math.abs(mean-W)<1e-11);
            states[name]={level:balance.level,load:balance.residual,water:mean-W,
                responseHash:hash(balance.output),max:peak(x)};
        }
        assert.deepEqual(states.restore,states.combined);
        assert(response(all,earth.H/3).level<response(all,earth.H/2).level);
        const chain=volcano.hotspotChain;
        return {current,all,rise,dx,states,hotspot:chain?.sourcePlateId??null,
                peaks:(chain?.peaks||[]).map(p=>[p.cellIndex,q[p.cellIndex]]),basin:a.basin,
                exchangeOld:peak(minus(dx,exchange(raw,oldQ))),free:plus(B,all)};
    }
    const refRun=run('existing');
    const point=run('point');
    const area=run('area');
    const site=run('site');
    const flat=run('existing',zero);
    const again=run('existing');
    assert.deepEqual(again,refRun);
    assert.equal(initialHash,hash(data));
    const compare=(a,b)=>({current:dist(a.current,b.current),currentMax:peak(minus(a.current,b.current)),
        rise:dist(a.rise,b.rise),changed:dist(a.all,b.all),max:peak(minus(a.all,b.all)),rms:rms(minus(a.all,b.all)),
        basinChanged:a.basin!==b.basin,hotspotChanged:a.hotspot!==b.hotspot});
    const maps={q,oldQ,B,dx:refRun.dx,rise:refRun.rise,current:refRun.current,free:refRun.free,
                change:minus(area.all,point.all),localChange:minus(site.all,point.all)};
    fs.writeFileSync(folder+'/'+seed+'-current.json',JSON.stringify(maps));
    return {seed,kinematics:original.kinematics,types,local,average,
        supportDisagreement:q.filter((v,i)=>(v>.5)!==(oldQ[i]>.5)).length,
        byPoint:compare(refRun,point),byArea:compare(refRun,area),alternatives:compare(point,area),
        foundation:compare(refRun,flat),mapHash:hash(maps),
        siteTest:compare(point,site),branches:[refRun,point,area,site].map(({states,hotspot,peaks,exchangeOld})=>({states,hotspot,peaks,exchangeOld}))};
}
const rows=require('../composite/results.json').rows.map(row=>{
    console.error('current',row.seed);
    return trial(row.seed);
});
fs.writeFileSync(folder+'/current.json',JSON.stringify(rows,null,1)+'\n');
