'use strict';
const assert=require('node:assert/strict');
const {hash,sizes,count,integrate,kind,footprint}=require('./material.cjs');
const {api,m,localArcs,candidates,options,inspect}=require('./operators.cjs');
function prepare(hot){
    const pool=hot.slice().sort((a,b)=>b.hotspotStrength-a.hotspotStrength||a.sourcePlateId.localeCompare(b.sourcePlateId));
    const hits=pool.filter(c=>c.hotspotStrength>=api.DEFAULT_HOTSPOT_SEED_MIN_STRENGTH);
    const chosen=hits.length?hits:pool.slice(0,1);
    const prepared=chosen.map((c,i)=>({...c,hotspotSeedId:'hotspot_seed_'+String(i+1).padStart(2,'0')}));
    return {prepared,pool};
}
function rank(hot){
    const {prepared,pool}=prepare(hot);
    const chain=m.depositInheritedHotspotChain(Array(count).fill(0),sizes,prepared);
    const peak=chain.hotspotChain;
    if(peak)assert(prepared.some(h=>h.hotspotSeedId===peak.hotspotSeedId&&h.sourcePlateId===peak.sourcePlateId));
    return {winner:peak?.sourcePlateId??null,peakCells:peak?.peaks.map(p=>p.cellIndex)??[],
        footprint:hash(chain.elevation),scores:pool.map(h=>[h.sourcePlateId,h.hotspotStrength,h.sourcePlateClass])};
}
function table(opts,cells,limit){
    const trials=inspect(opts,cells,limit);
    const fixed=trials.filter(v=>v.measured===v.cls).map(v=>v.cls);
    return {trials,fixed};
}
// Material response alternatives before any ranking. Keep unsatisfied equations in the ledger.
function solve(k,geometry,cells,limit,reverse=false,delivery=null){
    const {arcs,rows,contacts}=localArcs(k,geometry.sides,cells,limit,reverse);
    const sources=candidates(k,rows,arcs);
    const basins=[],hot=[],eligible=[];
    const tests={center:[],aperture:[],peak:[]};
    for(let i=0;i<sources[0].basin.length;i++){
        const opts=options(sources,'basin',i);
        const first=opts[0].c;
        const {trials,fixed}=table(opts,cells,limit);
        const id=first.sortKey;
        const divergence=first.sourceKind==='divergenceBoundary';
        // Boundary seeds have no class bias. Replace the old label by footprint evidence.
        if(divergence)assert(opts.every(o=>o.c.basinSeedStrength===first.basinSeedStrength));
        const picked=divergence?first:opts.find(o=>fixed.length===1&&o.cls===fixed[0])?.c;
        if(picked)eligible.push({...picked,basinTypeHint:divergence?trials[0].measured:fixed[0]});
        basins.push({id,point:first.seedPoint,divergence,fixed,trials});
    }
    const selected=eligible.length===basins.length?api.selectBasinSeeds(eligible.sort(api.sortBasinCandidates),sizes,k.plates.length,k.macroSeed).basinSeeds:null;
    const final=selected?.map(b=>{
        const src=eligible.find(c=>hash(c.seedPoint)===hash(b.seedPoint)&&c.sourceBoundaryId===b.sourceBoundaryId&&
            hash(c.sourcePlateIds)===hash(b.sourcePlateIds));
        assert(src);
        const before=api.getSeedAreaRadius(src.seedArea,sizes),after=api.getSeedAreaRadius(b.seedArea,sizes);
        const foot=footprint(b.seedPoint,after,'basin');
        const actual=integrate(cells,foot);
        return {id:src.sortKey,before,after,source:src.basinTypeHint,afterClass:kind(actual,limit),actual};
    });
    for(let i=0;i<sources[0].hot.length;i++){
        const opts=options(sources,'hot',i),c=opts[0].c;
        const {trials,fixed}=table(opts,cells,limit);
        const {seedPoint:point,sourcePlateId:id}=c;
        const cell=point.y*256+point.x;
        const aperture=footprint(point,128*api.DEFAULT_HOTSPOT_BASE_RADIUS_RATIO,'source');
        const sample=integrate(cells,aperture);
        const center=kind(cells[cell],limit),base=kind(sample,limit);
        const get=cls=>opts.find(o=>o.cls===cls).c;
        tests.center.push(get(center));
        tests.aperture.push(get(base));
        if(fixed.length===1)tests.peak.push(get(fixed[0]));
        hot.push({id,point,center,base,aperture:sample,fixed,trials});
    }
    const ranks=Object.fromEntries(Object.entries(tests).map(([name,v])=>[name,v.length===hot.length?rank(v):null]));
    const ties=arcs.filter(g=>{
        const types=contacts[rows.findIndex(r=>r.boundaryId===g.sourceBoundaryId)].types;
        return types[0]===types[1];
    });
    const contradictions=[];
    for(const site of hot.filter(v=>v.fixed.length!==1)){
        const alternatives=site.trials.map(t=>{
            const h=tests.aperture.slice(),i=hot.indexOf(site);
            h[i]=sources[site.trials.indexOf(t)].hot[i];
            return [t.cls,rank(h).winner];
        });
        contradictions.push({id:site.id,alternatives});
    }
    const segments=contacts.map((c,i)=>{
        const types={};
        for(const hint of c.local)types[hint]=(types[hint]||0)+1;
        return {id:rows[i].boundaryId,mode:rows[i].boundaryType,plates:rows[i].plateIds,
            faces:c.local.length,types,sides:c.sides,spanClasses:c.types,spanHint:c.hint,potential:c.potential,
            localHash:hash(c.local)};
    });
    const guides=arcs.map(a=>({id:a.sourceBoundaryId,carrier:a.carrierPlateId,tip:a.apexPoint,
        equal:ties.includes(a),strength:a.arcStrength}));
    if(delivery){
        assert(selected&&selected.length);
        Object.assign(delivery,{rows,arcs,eligible,
            prepared:prepare(tests.aperture).prepared,center:prepare(tests.center).prepared});
    }
    return {segments,guides,basins,final,hot,ranks,contradictions};
}
module.exports={solve};
