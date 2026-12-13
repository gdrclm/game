'use strict';
// Only expose existing candidate equations. No game entry point is registered.
const vm=require('node:vm');
const assert=require('node:assert/strict');
const {hash,sizes,count,classes,integrate,kind,footprint}=require('./material.cjs');
const compile=vm.compileFunction;
const api={};
function once(src,key,repl){
    assert.equal(src.split(key).length,2,key);
    return src.replace(key,repl);
}
vm.compileFunction=(src,args,opt)=>{
    if(opt.filename.endsWith('/relief-elevation-generator.js')){
        assert.equal(src.match(/const coarseBias = .*?;/g).length,6);
        src=src.replace(/const coarseBias = .*?;/g,'const coarseBias = 0;');
        src=once(src,'const initialBed = sampleInitialSubmarineBed(seed, x, y, worldBounds);',
            'const initialBed = api.foundation[cell];');
        src=once(src,'+ (coarseBias * componentWeights.coarseSeedBias)\n                );\n                const suppression = (\n                    (subsidence * componentWeights.subsidenceSuppression)\n                    + (fracture * componentWeights.fractureSuppression)\n                    + ((1 - baseMass)',
            '+ initialBed\n                );\n                const suppression = (\n                    (subsidence * componentWeights.subsidenceSuppression)\n                    + (fracture * componentWeights.fractureSuppression)\n                    + ((1 - baseMass)');
        src=once(src,'const crust = sourceInputs.continentalCrust;',
            'api.capture(inheritedBlend,rawValues,componentWeights.rawBlend); const crust = sourceInputs.continentalCrust;');
        const script=compile(src,[...args,'api'],opt);
        return (...a)=>script(...a,api);
    }
    if(!opt.filename.endsWith('/tectonic-skeleton-generator.js'))return compile(src,args,opt);
    const marker='contactResolution.evidence.deformation = macro.finiteContact.model;';
    src=once(src,marker,marker+' if(api.quiet) {plateBoundaryClassification.boundaryClassifications=[]; plateBoundaryClassification.boundaryCount=0;} if(api.attach) plateBoundaryClassification.boundaryClassifications=api.attach.rows;');
    for(const [name,field] of [['buildBasinSeedCandidates','eligible'],['buildArcFormationGuides','arcs'],['buildHotspotVolcanicSeeds','prepared']]){
        const index=src.indexOf('function '+name+'(');
        assert(index>0);
        const start=src.indexOf('{',index)+1;
        src=src.slice(0,start)+' if(api.attach)return api.attach.'+field+';'+src.slice(start);
    }
    src=once(src,'plateClass: choosePlateClass(rng, index),','plateClass: api.label(choosePlateClass(rng,index)),');
    src=once(src,'function generatePlateMotionVectors(input = {}) {',
        'function generatePlateMotionVectors(input = {}) { return api.motion(original(input)); } function original(input) {');
    src=once(src,'return candidates.sort(sortBasinCandidates);',
        'if(api.raw)return candidates; return candidates.sort(sortBasinCandidates);');
    src=once(src,'const candidates = plateMotionList.map((plateMotionVector, index) => {',
        'const rawHot = plateMotionList.map((plateMotionVector,index)=>{');
    src=once(src,'}).sort((left, right) => {\n            if (left.hotspotStrength',
        '}); if(api.raw)return rawHot; const candidates=rawHot.sort((left, right) => {\n            if (left.hotspotStrength');
    src=once(src,'const carrier = chooseArcCarrier(boundary, midpoint);',
        'const carrier = api.carrier ? api.carrier(boundary,midpoint) : chooseArcCarrier(boundary,midpoint);');
    src=once(src,'    function generateSharedFaceTectonicSkeleton(input, inherited) {',
        'Object.assign(api,{classifyBoundaryPair,buildSharedFaceBoundaryPairs,getVolcanicSourceHint,buildBasinSeedCandidates,'+
        'getSeedAreaRadius,buildHotspotVolcanicSeeds,buildArcFormationGuides,sortBasinCandidates,selectBasinSeeds,'+
        'DEFAULT_HOTSPOT_BASE_RADIUS_RATIO,DEFAULT_HOTSPOT_SEED_MIN_STRENGTH});'+
        'function generateSharedFaceTectonicSkeleton(input, inherited) {');
    const script=compile(src,[...args,'api'],opt);
    return (...a)=>script(...a,api);
};
const {worldgenMacro:m}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
vm.compileFunction=compile;
const copy=x=>JSON.parse(JSON.stringify(x));
function kinematics(macroSeed,mode){
    const args={worldBounds:sizes,macroSeed,finiteContact:true,independentSeaLevel:true,transmitRidgeLoad:true};
    api.quiet=mode==='quiet';
    api.label=x=>mode==='relabel'?(x==='continental'?'oceanic':'continental'):x;
    api.motion=v=>{
        if(mode==='reverse')for(const p of v.plateMotionVectors){
            for(const a of ['unitVector','motionVector'])p[a]={x:-p[a].x,y:-p[a].y};
            p.angleTurns=(p.angleTurns+.5)%1;
            p.angleRadians=(p.angleRadians+Math.PI)%(Math.PI*2);
        }
        return v;
    };
    const sk=m.generateObservedContactTectonicSkeleton(args).outputs;
    const k=sk.intermediateOutputs;
    assert.equal(sk.fields.ridgeDirectionField.loadModel,'winning_ridge_load_v1');
    const fields={};
    for(const key of ['upliftField','subsidenceField','fractureMaskField','ridgeDirectionField']){
        fields[key]=sk.fields[key];
        assert(fields[key]);
    }
    const motionHash=hash(k.plateMotionVectors);
    const plates=copy(k.plateSeedDistribution.plateSeeds);
    const motion=copy(k.plateMotionVectors.plateMotionVectors);
    const rows=copy(k.plateBoundaryClassification.boundaryClassifications);
    const digest=hash([plates.map(p=>p.seedPoint),motion.map(v=>v.motionVector),
        rows.map(r=>[r.boundaryId,r.loadSpan,r.relativeMotion])]);
    // The classified skeleton supplies positions, velocities, scalar load fields and
    // finite spans only. Erase every material hint before deriving anything local.
    for(const p of [...plates,...motion])delete p.plateClass;
    for(const row of rows){
        delete row.plateClasses;
        delete row.futureSignals.volcanicSourceHint;
        delete row.futureSignals.volcanicPotential;
    }
    const lookup=new Map(motion.map(v=>[v.plateId,v]));
    for(const row of rows){
        row.responses={};
        for(const ca of classes)for(const cb of classes){
            const [plateA,plateB]=row.plateIds.map((id,j)=>({plateId:id,seedPoint:row.seedPoints[id],plateClass:j?cb:ca}));
            const clean=api.classifyBoundaryPair({plateA,plateB,boundaryId:row.boundaryId},lookup,Math.hypot(256,128));
            assert.equal(clean.boundaryType,row.boundaryType);
            assert.equal(hash(clean.relativeMotion),hash(row.relativeMotion));
            const {volcanicSourceHint:hint,volcanicPotential:potential}=clean.futureSignals;
            row.responses[ca+'/'+cb]={hint,potential};
        }
    }
    return {macroSeed,fields,plates,motion,rows,digest,motionHash};
}
function facesFor({plates,rows}){
    const owners=new Array(count);
    const sorted=plates.slice().sort((a,b)=>a.plateId.localeCompare(b.plateId));
    for(let i=0;i<count;i++){
        const d=sorted.map(p=>(p.seedPoint.x-i%256)**2+(p.seedPoint.y-Math.floor(i/256))**2);
        owners[i]=sorted[d.indexOf(Math.min(...d))].plateId;
    }
    if(!rows.length)return {owners,sides:[]};
    const pairs=api.buildSharedFaceBoundaryPairs(plates,sizes,true);
    assert.equal(pairs.length,rows.length);
    const sides=rows.map(row=>{
        const {faces}=pairs.find(p=>p.boundaryId===row.boundaryId);
        assert.equal(hash(m.finiteContact.projectContact(row,faces)),hash(row.loadSpan));
        const [p,q]=row.plateIds;
        const a=row.seedPoints[p],b=row.seedPoints[q];
        const len=Math.hypot(a.x-b.x,a.y-b.y);
        return faces.map(({x,y,vertical})=>{
            let i=Math.floor(x)+256*Math.floor(y),j=i+(vertical?1:256);
            if(owners[i]===q)[i,j]=[j,i];
            assert(owners[i]===p&&owners[j]===q);
            const w=Math.abs(vertical?b.x-a.x:b.y-a.y)/len;
            assert(w>0);
            return [i,j,w];
        });
    });
    return {owners,sides};
}
function signal(row,a,b){
    return row.responses[a+'/'+b];
}
function contact(row,faces,cells,limit){
    const sides=[0,1].map(j=>integrate(cells,faces.map(f=>[f[j],f[2]])));
    const types=sides.map(s=>kind(s,limit));
    const local=faces.map(([i,j])=>signal(row,kind(cells[i],limit),kind(cells[j],limit)).hint);
    return {sides,types,local,...signal(row,...types)};
}
// Conditional responses for all three existing end members, before sorting or acceptance.
// 'class' exists only on test copies, never as the source of a measurement.
function candidates(k,rows,arcs){
    const {fields,macroSeed}=k;
    api.raw=true;
    try{
        return classes.map(cls=>{
            const stamp=p=>({...p,plateClass:cls});
            const pd={plateSeeds:k.plates.map(stamp)},mv={plateMotionVectors:k.motion.map(stamp)};
            const basin=api.buildBasinSeedCandidates(sizes,{...fields,plateSeedDistribution:pd,
                plateBoundaryClassification:{boundaryClassifications:rows}},macroSeed);
            const hot=api.buildHotspotVolcanicSeeds(pd,mv,sizes,{...fields,arcFormationHelper:{arcGuides:arcs}},macroSeed);
            return {basin:copy(basin),hot:copy(hot)};
        });
    }finally{api.raw=false;}
}
function options(set,what,i){
    const data=set.map(s=>s[what][i]);
    assert(data.every(c=>hash(c.seedPoint)===hash(data[0].seedPoint)));
    return data.map((c,j)=>{
        const basin=what==='basin';
        const radius=basin?api.getSeedAreaRadius(c.seedArea,sizes):128*(.031+c.hotspotStrength*.025);
        const foot=footprint(c.seedPoint,radius,basin?'basin':'peak');
        return {cls:classes[j],c,radius,foot};
    });
}
function inspect(opts,cells,limit){
    return opts.map(({cls,c,radius,foot})=>{
        const sample=integrate(cells,foot);
        return {cls,radius,strength:c.hotspotStrength??c.basinSeedStrength,foot:hash(foot),
            size:foot.length,measured:kind(sample,limit),sample};
    });
}
function localArcs(k,sides,cells,limit,reverse){
    const contacts=k.rows.map((r,i)=>contact(r,sides[i],cells,limit));
    const rows=k.rows.map((r,i)=>{
        const {types,hint,potential}=contacts[i];
        return {...r,plateClasses:Object.fromEntries(r.plateIds.map((p,j)=>[p,types[j]])),
            futureSignals:{...r.futureSignals,volcanicSourceHint:hint,volcanicPotential:potential}};
    });
    // These are polarity bounds, not a choice by plate index. A certified continental
    // side over an oceanic side retains its existing priority. Vary only unresolved ties.
    api.carrier=row=>{
        const priority=row.plateIds.map(p=>classes.indexOf(row.plateClasses[p]));
        const rank=priority.map(i=>[1,3,2][i]);
        let side=rank[0]===rank[1]?Number(reverse):Number(rank[1]>rank[0]);
        if(typeof reverse==='string'){
            const pair=contacts[k.rows.findIndex(t=>t.boundaryId===row.boundaryId)].sides;
            const score=side=>{
                if(reverse==='column')return side.buoyancy;
                assert.equal(reverse,'crystalline');
                const v=side.layers;
                return v[6]+v[8]+v[10]-(v[7]+v[9]+v[11])/3.34;
            };
            // Competing diagnostic readings only. Equal values cannot select a side.
            const [a,b]=pair.map(score);
            assert.notEqual(a,b);
            side=Number(b>a);
        }
        const id=row.plateIds[side];
        const n=row.boundaryVector;
        const sign=side?1:-1;
        return {carrierPlateId:id,carrierPlateClass:row.plateClasses[id],bowVector:{x:n.x*sign,y:n.y*sign}};
    };
    try{
        const arcs=copy(api.buildArcFormationGuides(rows,sizes,k.fields,k.macroSeed));
        return {contacts,rows,arcs};
    }finally{delete api.carrier;}
}
module.exports={api,m,kinematics,facesFor,signal,contact,localArcs,candidates,options,inspect};
