'use strict';
// Dedicated Node process. H opens private operators through vm.compileFunction.
// Extend that same instance only. Refuse to run on changed source text.
const assert=require('node:assert/strict');
const vm=require('node:vm');
const {hash,sizes,classes,footprint,kind,integrate}=require('../local-material/material.cjs');
const compile=vm.compileFunction;
const hook={};
function edit(src,key,value){
    assert.equal(src.split(key).length,2,key);
    return src.replace(key,value);
}
vm.compileFunction=(src,args,opt)=>{
    if(opt.filename.endsWith('/foundation/index.js')){
        src=edit(src,'const { admission } = world;', 'hook.strict=world; const { admission } = world;');
        src=edit(src,'const systems = window.Game.systems;', 'const systems = window.Game.systems; hook.systems ??= systems;');
        src=edit(src,'const generationVersions = Object.freeze({',
            "const generationVersions = Object.freeze({ segmented:'worldgen-v1-06a2i-segmented',");
        src=edit(src,'const transmit = generationVersion === generationVersions.transmissionExperiment;',
            'const transmit = generationVersion === generationVersions.transmissionExperiment || generationVersion === generationVersions.segmented;');
    }else if(opt.filename.endsWith('/relief-elevation-generator.js')){
        src=edit(src,'relativeElevationValues: elevation.map(value => roundFieldValue(value - seaLevelThreshold)),',
            'relativeElevationValues: elevation.map(value => value - seaLevelThreshold),');
        src=edit(src,'const landmassShapeInterestScores = generateLandmassShapeInterestScores({',
            'if(hook.mask)hook.mask(landmassCleanupMaskField); const landmassShapeInterestScores = generateLandmassShapeInterestScores({');
    }else if(opt.filename.endsWith('/marine-carving-generator.js')){
        src=edit(src,'const coastJaggednessControlledLandWaterMaskField = serializeMaskField(',
            'if(hook.mask)hook.mask({values:adjustedValues}); const coastJaggednessControlledLandWaterMaskField = serializeMaskField(');
    }else if(opt.filename.endsWith('/final-terrain.js')){
        src=edit(src,'if (originalLand === isLand) return isLand ? value : Math.min(-QUANTUM, value);',
            'if (originalLand === isLand) return hook.mask ? value : (isLand ? value : Math.min(-QUANTUM, value));');
    }else if(opt.filename.endsWith('/regional-archipelago.js')){
        src=edit(src,'[1, 0.75, 0.5, 0.25, 0, null]', '[1]');
        src=edit(src,'const restoredSeparationCells = macro.preserveRegionalWaterSeparations(surface, topology.islands, bed.width);',
            'const restoredSeparationCells = 0;');
    }else if(!opt.filename.endsWith('/tectonic-skeleton-generator.js'))return compile(src,args,opt);
    if(opt.filename.endsWith('/tectonic-skeleton-generator.js')){
        src=edit(src,'const plateBias = getHotspotPlateBias(sourcePlateClass);',
            'if(hook.points)return candidatePoint; const plateBias = hook.bias ? hook.bias[index] : getHotspotPlateBias(sourcePlateClass);');
        src=edit(src,'clampUnitInterval(1 - (distance / (influenceRadius * 1.8)), 0)',
            '(guide.coverage ?? 1)*clampUnitInterval(1 - (distance / (influenceRadius * 1.8)), 0)');
        src=edit(src,'const guideRng = createScopedRng(macroSeed, guideNamespace);',
            'const guideRng = createScopedRng(macroSeed, guideNamespace + (boundary.segmentKey || ""));');
    }
    const script=compile(src,[...args,'hook'],opt);
    return (...a)=>script(...a,hook);
};
const h=require('../local-material/operators.cjs');
vm.compileFunction=compile;
const {api,m,contact,facesFor}=h;
const sum=v=>v.reduce((a,b)=>a+b,0);
function polarity(a,b,full=false,tol=1e-10){
    const value=c=>{
        assert(c.pair.length===12&&c.pair.every(t=>Number.isFinite(t)&&t>=0));
        let v=0,n=0;
        for(let i=full?0:6;i<12;i+=2){
            v+=c.pair[i]-c.pair[i+1]/3.34;
            n+=c.pair[i]+c.pair[i+1]/3.34;
        }
        assert(n>0);
        return [v,n];
    };
    const [x,t]=value(a),[y,u]=value(b);
    const delta=y-x;
    return {delta,sign:Math.abs(delta)<=tol*(t+u)?0:Math.sign(delta)};
}
function edge([a,b]){
    const x=(a%256+b%256)/2,y=((a>>8)+(b>>8))/2,vertical=Math.abs(a-b)===1;
    const dx=vertical?0:.5,dy=.5-dx;
    return {x,y,vertical,ends:[[x-dx,y-dy],[x+dx,y+dy]].map(v=>v.join(','))};
}
function orient(r,sign,normal=r.boundaryVector){
    if(!sign)return null;
    const [a,b]=r.plateIds.map(id=>r.seedPoints[id]);
    const dot=(b.x-a.x)*normal.x+(b.y-a.y)*normal.y;
    assert(Number.isFinite(dot)&&dot!==0);
    const dir=sign*Math.sign(dot);
    return {carrierPlateId:r.plateIds[Number(sign>0)],bowVector:{x:dir*normal.x,y:dir*normal.y}};
}
function segments(k,cells,full){
    const {sides}=facesFor(k);
    const graph=new Map(),edges=[];
    const rows=k.rows.map((r,j)=>{
        const local=contact(r,sides[j],cells,'unresolved');
        const {responses,...base}=r;
        sides[j].forEach(f=>{
            const [a,b]=f,p=polarity(cells[a],cells[b],full);
            const types=[a,b].map(i=>kind(cells[i],'unresolved'));
            const geom=edge(f);
            const key=[j,...types,p.sign].join('/');
            const e={key,j,f,geom,...p};
            edges.push(e);
            for(const id of geom.ends){
                if(!graph.has(id))graph.set(id,[]);
                graph.get(id).push(e);
            }
        });
        return {...base,futureSignals:{...base.futureSignals,volcanicSourceHint:local.hint,volcanicPotential:local.potential}};
    });
    const used=new Set(),parts=[],arcs=[];
    for(const start of edges){
        if(used.has(start))continue;
        const group=new Set([start]);
        for(const e of group){
            assert(!used.has(e));
            used.add(e);
            for(const id of e.geom.ends){
                const neighbors=graph.get(id);
                if(neighbors.length===2)for(const peer of neighbors)if(peer.key===start.key)group.add(peer);
            }
        }
        const list=[...group],r=k.rows[start.j],faces=list.map(e=>e.f);
        const loadSpan=m.finiteContact.projectContact(r,list.map(e=>e.geom));
        const [a,b]=loadSpan,len=sum(faces.map(f=>f[2]));
        assert(Math.abs(len-Math.hypot(a.x-b.x,a.y-b.y))<1e-9);
        const {hint,potential,types,sides:material}=contact(r,faces,cells,'unresolved');
        const id=hash(faces.map(([i,j])=>Math.min(i,j)*32768+Math.max(i,j)).sort((a,b)=>a-b));
        const s=start.sign;
        const part={id,parent:r.boundaryId,faces:list.map(e=>[...e.f,e.delta]),loadSpan,len,sign:s,types,material,hint,potential};
        parts.push(part);
        if(!s||r.boundaryType!=='collision')continue;
        const oriented=orient(r,s);
        // Even the tangent used for jitter follows the physical bow, not A/B ordering.
        const span=s>0?loadSpan:[b,a];
        api.carrier=()=>({...oriented,carrierPlateClass:types[Number(s>0)]});
        try{
            const [guide]=api.buildArcFormationGuides([{...r,loadSpan:span,boundaryVector:oriented.bowVector,segmentKey:id,
                futureSignals:{...r.futureSignals,volcanicSourceHint:hint,volcanicPotential:potential}}],sizes,k.fields,k.macroSeed);
            if(!guide)continue;
            const coverage=m.finiteContact.finiteContactWeight(a,b,(a.x+b.x)/2,(a.y+b.y)/2,guide.guideArea.influenceRadius,1);
            assert(coverage>0&&coverage<=1);
            guide.namespace+=id;
            guide.seed=m.deriveMacroSubSeed(k.macroSeed,guide.namespace);
            guide.arcGuideId='arc_'+id;
            guide.segment=id;
            guide.coverage=coverage;
            for(const key of ['arcStrength','volcanicArcBias','curvedFormBias'])guide[key]*=coverage;
            arcs.push(guide);
        }finally{delete api.carrier;}
    }
    assert.equal(edges.length,used.size);
    for(const e of edges){
        const [a,b]=e.f.map(i=>cells[i]);
        assert.equal(e.sign,polarity(a,b,full,2e-10).sign);
    }
    return {rows,parts,arcs,faces:edges.length,neutral:edges.filter(e=>!e.sign).length,
        exactChanges:edges.filter(e=>e.sign!==polarity(cells[e.f[0]],cells[e.f[1]],full,0).sign).length};
}
function basins(k,rows,cells){
    const sets=classes.map(cls=>api.buildBasinSeedCandidates(sizes,{...k.fields,
        plateSeedDistribution:{plateSeeds:k.plates.map(p=>({...p,plateClass:cls}))},
        plateBoundaryClassification:{boundaryClassifications:rows}},k.macroSeed));
    const eligible=sets[0].map((first,i)=>{
        const trials=sets.map(s=>s[i]).map(c=>{
            assert.equal(hash(c.seedPoint),hash(first.seedPoint));
            const area=footprint(c.seedPoint,api.getSeedAreaRadius(c.seedArea,sizes),'basin');
            const local=integrate(cells,area);
            return {...c,basinTypeHint:kind(local,'unresolved'),local};
        });
        if(first.sourceKind==='divergenceBoundary'){
            assert(trials.every(c=>c.basinSeedStrength===first.basinSeedStrength));
            return trials[0];
        }
        const fixed=trials.filter((c,j)=>c.basinTypeHint===classes[j]);
        assert.equal(fixed.length,1);
        return fixed[0];
    }).sort(api.sortBasinCandidates);
    const selected=api.selectBasinSeeds(eligible,sizes,k.plates.length,k.macroSeed).basinSeeds;
    for(const b of selected){
        const area=footprint(b.seedPoint,api.getSeedAreaRadius(b.seedArea,sizes),'basin');
        const src=eligible.find(c=>hash(c.seedPoint)===hash(b.seedPoint)&&c.sourceBoundaryId===b.sourceBoundaryId);
        assert.equal(kind(integrate(cells,area),'unresolved'),src.basinTypeHint);
    }
    return {eligible,selected};
}
function mix({core,margin},upper=false){
    assert(core>=0&&margin>=0&&core+margin<=1+1e-10);
    const passive=Math.min(1,core+(upper?0:margin)),ocean=1-passive;
    return {ocean,activeBias:.74*ocean,passiveBias:.42*passive,bias:.74*ocean+.42*passive};
}
function volcano(k,arcs,cells,upper){
    const build=(cls='mixed')=>api.buildHotspotVolcanicSeeds({plateSeeds:k.plates},
        {plateMotionVectors:k.motion.map(p=>({...p,plateClass:cls}))},sizes,
        {...k.fields,arcFormationHelper:{arcGuides:arcs}},k.macroSeed);
    try{
        hook.points=true;
        const points=build();
        delete hook.points;
        const sites=points.map(point=>{
            const radius=128*api.DEFAULT_HOTSPOT_BASE_RADIUS_RATIO;
            const area=footprint(point,radius,'source');
            const material=integrate(cells,area);
            return {point,radius,area,material,...mix(material,upper)};
        });
        const pure=build('oceanic'),dry=build('continental');
        hook.bias=sites.map(s=>s.bias);
        const raw=build();
        const ledger=raw.map((c,i)=>{
            const site=sites[i];
            assert.equal(hash(c.seedPoint),hash(site.point));
            const o=pure[i],d=dry[i];
            assert(c.hotspotStrength>=d.hotspotStrength&&c.hotspotStrength<=o.hotspotStrength);
            if(site.ocean===1)assert.equal(c.hotspotStrength,o.hotspotStrength);
            if(!site.ocean)assert.equal(c.hotspotStrength,d.hotspotStrength);
            const score=site.ocean*o.hotspotStrength;
            return {...site,id:c.sourcePlateId,c,score,o,d};
        });
        const sorted=ledger.slice().sort((a,b)=>b.c.hotspotStrength-a.c.hotspotStrength||a.id.localeCompare(b.id));
        const chosen=sorted.filter(t=>t.c.hotspotStrength>=api.DEFAULT_HOTSPOT_SEED_MIN_STRENGTH);
        if(!chosen.length)chosen.push(sorted[0]);
        const prepared=chosen.map((s,i)=>{
            s.ref='hotspot_seed_'+String(i+1).padStart(2,'0');
            return {...s.c,hotspotSeedId:s.ref,sourcePlateClass:'local',sourceKind:'areaResponse',oceanShare:s.ocean};
        });
        const winner=chosen.filter(a=>a.score>0).sort((a,b)=>b.score-a.score||a.id.localeCompare(b.id))[0];
        return {prepared,ledger,winner};
    }finally{delete hook.bias;delete hook.points;}
}
function deliver(k,cells,full=false,upper=false){
    const groups=segments(k,cells,full);
    api.raw=true;
    try{return {...groups,...basins(k,groups.rows,cells),...volcano(k,groups.arcs,cells,upper)};}
    finally{api.raw=false;}
}
module.exports={hook,...h,orient,polarity,segments,mix,deliver,volcano};
