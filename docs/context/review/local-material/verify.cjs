'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {hash,count,read,integrate,kind,footprint,publish}=require('./material.cjs');
const {kinematics,facesFor,m,api,contact,candidates,localArcs,options}=require('./operators.cjs');
const {solve}=require('./probe.cjs');
const {run}=require('./response.cjs');
const folder=process.argv[2];
const load=file=>JSON.parse(fs.readFileSync(folder+'/'+file+'.json'));
const write=(name,x)=>fs.writeFileSync(folder+'/'+name+'.json',JSON.stringify(x)+'\n');
const history=require('../bounded/native/support.json');
const motion=require('../columns/motion.json').rows;
const earth=require('../earth/ledger.json');
const {reference,coupled}=require('../earth/lab.cjs');
const {ref}=reference('volumeMean');
function pinned(source,root){
    assert.equal(hash(source),root.registry);
    return read(JSON.parse(source),root);
}
function publication(input,maps,src,cells,root,g){
    const original=hash(maps);
    assert.throws(()=>publish(m,cells,[],root));
    const columns=input.columns.map(([t,rho])=>({thickness:t*earth.H/earth.analogues.volumeMean.HanalogKm,density:rho/earth.mantle[1]}));
    const support=maps.current.map((u,i)=>(u+maps.dx[i])+maps.rise[i]);
    const water=coupled({columns,ref,W:input.inventory.equivalentDepth,support});
    const signed=water.output.map(c=>c.surface-water.level);
    const locked=hash(signed);
    assert.equal(locked,g.signed);
    const v=publish(m,cells,signed,root);
    assert.equal(hash(v.bodies),hash(g.lower));
    assert.equal(hash(v.upper),hash(g.upper));
    const replay=x=>assert.equal(hash(x),hash(publish(m,cells,signed,root)));
    replay(JSON.parse(JSON.stringify(v)));
    for(const key of ['registry','signed','version','fraction','seed','bodies','counts']){
        assert.throws(()=>replay({...v,[key]:null}));
    }
    const land=signed.map(x=>Number(x>0));
    const old=m.measureContinentalBodies(land,maps.oldQ,256,128);
    const half=m.measureContinentalBodies(land,cells.map(c=>c.core+c.margin/2),256,128);
    assert.equal(hash(old),hash(g.prior));
    assert.equal(hash(half),hash(g.body));
    assert.equal(hash(maps),original);
    assert.equal(hash(signed),locked);
    const examples=v.bodies.map(body=>{
        const i=body.anchorCell;
        return {anchor:i,parts:src.cells[i].map(([j,w])=>[j,w,...src.pieces[j]])};
    });
    return {v,examples,signed};
}
function thresholds(){
    assert.equal(m.getContinentMinimumSize(count),819);
    const valid=n=>m.evaluateContinentalCrust({bodies:Array(2).fill({landCells:820,
        largestContinentalPatchCells:n})},.5).hasTwoContinentalBodies;
    assert(!valid(409)&&valid(410));
    for(const n of [818,819,820]){
        const land=Array.from({length:count},(_,i)=>Number(i<n));
        for(const q of [.5-Number.EPSILON,.5,.5+Number.EPSILON]){
            const a=m.measureContinentalBodies(land,Array(count).fill(q),256,128);
            assert.equal(a.length,Number(n>=819));
            if(a.length)assert.equal(a[0].largestContinentalPatchCells,q>.5?n:0);
        }
    }
    const land=Array.from({length:count},(_,i)=>Number(i<1024));
    const split=m.measureContinentalBodies(land,land.map((_,i)=>Number(i%2===0)),256,128)[0];
    assert.equal(split.continentalCells,512);
    assert.equal(split.largestContinentalPatchCells,4);
}
function interventions(cells,k,geo){
    const ocean=cells.findIndex(c=>kind(c,'unresolved')==='oceanic'&&c.pair.slice(0,6).every(x=>x===0));
    const core=cells.findIndex(c=>kind(c,'unresolved')==='continental');
    assert(ocean>=0&&core>=0);
    const sample=(foot,fn)=>{
        const ids=[...new Set(foot.map(f=>f[0]))],saved=ids.map(i=>cells[i]);
        try{return fn(ids);}finally{ids.forEach((v,j)=>{cells[v]=saved[j];});}
    };
    // Distinct real A1 deposits at fixed affinity have distinct supports.
    const other=cells.findIndex(c=>c.core===0&&c.margin===0&&c.pair[1]+c.pair[3]+c.pair[5]>0);
    assert(other>=0&&cells[ocean].core===0&&cells[ocean].margin===0);
    const paired=[ocean,other].map(i=>integrate(cells,[[i,1]]));
    assert.notEqual(paired[0].buoyancy,paired[1].buoyancy);
    const j=k.rows.findIndex(v=>v.boundaryType==='collision');
    assert(j>=0);
    const row=k.rows[j],f=geo.sides[j];
    const sides=[0,1].map(a=>f.map(t=>[t[a],t[2]]));
    const original=()=>contact(row,f,cells,'unresolved');
    const remote=foot=>{
        const set=new Set(foot.map(([i])=>i));
        return cells.findIndex((_,i)=>!set.has(i));
    };
    const isolated=(foot,fn)=>{
        const i=remote(foot),before=hash(fn());
        sample([[i,1]],()=>{ cells[i]=cells[i]===cells[core]?cells[ocean]:cells[core]; assert.equal(hash(fn()),before); });
        sample(foot,ids=>{delete cells[ids[0]];assert.throws(fn);});
        assert.equal(hash(fn()),before);
    };
    isolated(sides.flat(),original);
    const x=original(),flip=contact(row,f.map(([a,b,w])=>[b,a,w]),cells,'unresolved');
    assert.deepEqual(x.sides,flip.sides.slice().reverse());
    assert.equal(x.potential,flip.potential);
    // Flip the normal and both velocity roles, then rotate just the normal.
    const oriented=(swap,turn)=>{
        const [p,q]=row.plateIds.map(id=>k.plates.find(v=>v.plateId===id));
        let a={...p,plateClass:'continental'},b={...q,plateClass:'oceanic'};
        if(swap)[a,b]=[b,a];
        if(turn){
            const u=a.seedPoint,v=b.seedPoint;
            b.seedPoint={x:u.x-(v.y-u.y),y:u.y+v.x-u.x};
        }
        return api.classifyBoundaryPair({plateA:a,plateB:b},new Map(k.motion.map(r=>[r.plateId,r])),Math.hypot(256,128));
    };
    const front=oriented(false,false),back=oriented(true,false),rotated=oriented(false,true);
    assert.equal(front.relativeMotion.normalComponent,back.relativeMotion.normalComponent);
    assert.notEqual(front.relativeMotion.normalComponent,rotated.relativeMotion.normalComponent);
    const responses=sample(sides.flat(),()=>{
        const set=(side,id)=>sides[side].forEach(([i])=>{cells[i]=cells[id];});
        set(0,ocean);set(1,ocean);
        const oo=original();
        set(0,core);
        const co=original();
        assert.deepEqual(co.sides[1],oo.sides[1]);
        set(1,core);
        const cc=original();
        assert.deepEqual(co.sides[0],cc.sides[0]);
        assert.equal(oo.hint,'islandArcCandidate');
        assert.equal(co.hint,'arcCandidate');
        assert.equal(cc.hint,'orogenyCandidate');
        assert(cc.potential<co.potential);
        return [oo,co,cc].map(v=>[v.hint,v.potential]);
    });
    assert.equal(hash(x),hash(original()));
    const arcs=localArcs(k,geo.sides,cells,'unresolved',false);
    const table=candidates(k,arcs.rows,arcs.arcs);
    const report={ocean,core,other,paired,contact:row.boundaryId,responses,normal:[front,back,rotated].map(t=>t.relativeMotion.normalComponent)};
    for(const name of ['basin','hot']){
        const i=table[0][name].findIndex(x=>name==='hot'||x.sourceKind==='plateInterior');
        const opts=options(table,name,i);
        const foot=name==='hot'?footprint(opts[0].c.seedPoint,128*api.DEFAULT_HOTSPOT_BASE_RADIUS_RATIO,'source'):opts[0].foot;
        const readLocal=()=>{
            const mat=integrate(cells,foot);
            const c=opts.find(t=>t.cls===kind(mat,'unresolved')).c;
            return {t:mat.t,m:mat.m,b:mat.buoyancy,score:c.basinSeedStrength??c.hotspotStrength};
        };
        isolated(foot,readLocal);
        const trial=id=>sample(foot,ids=>{for(const a of ids)cells[a]=cells[id];return readLocal();});
        const a=trial(ocean),b=trial(core);
        assert.notEqual(a.score,b.score);
        assert.notEqual(a.b,b.b);
        report[name]={index:i,area:foot.length,ocean:a,core:b};
    }
    return report;
}
function verify(root){
    const {seed}=root;
    console.log('verify',seed);
    const raw=fs.readFileSync(folder+'/'+seed+'-registry.json');
    const src=JSON.parse(raw);
    const cells=pinned(raw,root),initial=hash(cells);
    const [old]=src.cells[0];
    for(const bad of [[-1,1],[src.pieces.length,1],[old[0],-1],[old[0],0]]){
        assert.throws(()=>read({...src,cells:[[bad],...src.cells.slice(1)]},root));
    }
    assert.throws(()=>read({...src,owners:[]},root));
    assert.throws(()=>pinned(raw,{...root,registry:'bad'}));
    assert.throws(()=>integrate(cells,[]));
    const input=load(seed+'-input'),maps=load(seed+'-current');
    const hist=history.find(r=>r.seed===seed);
    const archive=motion.find(r=>r.seed===seed);
    const g=require('../bounded/native/current.json').find(r=>r.seed===seed);
    assert.equal(hash(maps),g.mapHash);
    assert.deepEqual(m.referenceBasinWaterInventory(input.macroSeed,earth.H),input.inventory);
    for(let i=0;i<count;i++){
        const s=integrate(cells,[[i,1]]);
        assert(Math.abs(s.t-input.columns[i][0])<1e-10&&Math.abs(s.rho-input.columns[i][1])<1e-10);
        assert(Math.abs(s.core-input.fractions[i][0])<1e-10&&Math.abs(s.margin-input.fractions[i][1])<1e-10);
    }
    const {v,examples,signed}=publication(input,maps,src,cells,root,hist);
    const k=kinematics(input.macroSeed),geo=facesFor(k);
    assert.equal(k.digest,g.kinematics);
    assert.equal(k.motionHash,archive.normal.motionHash);
    const a={},b={};
    const normal=solve(k,geo,cells,'unresolved',false,a);
    const flip=solve(k,geo,cells,'unresolved',true,b);
    const low=solve(k,geo,cells,'low'),high=solve(k,geo,cells,'high');
    const changed=kinematics(input.macroSeed,'relabel');
    assert.equal(changed.digest,k.digest);
    assert.equal(hash(solve(changed,facesFor(changed),cells,'unresolved')),hash(normal));
    const rev=kinematics(input.macroSeed,'reverse');
    assert.equal(rev.motionHash,archive.reversed.motionHash);
    assert.equal(hash(facesFor(rev)),hash(geo));
    assert.notEqual(hash(solve(rev,geo,cells,'unresolved')),hash(normal));
    const controls=interventions(cells,k,geo);
    assert.equal(hash(normal),hash(solve(k,geo,cells,'unresolved')));
    assert.equal(hash(cells),initial);
    const full={},rock={};
    const column=solve(k,geo,cells,'unresolved','column',full);
    const crystalline=solve(k,geo,cells,'unresolved','crystalline',rock);
    const {stats,fields}=run(input,cells,a,b,maps,full,rock);
    const cross=column.guides.filter((g,i)=>g.carrier!==crystalline.guides[i].carrier).map(g=>g.id);
    if(!cross.length)assert.equal(stats.alternative.response.changed,0);
    const plateIds=new Set(k.plates.map(p=>p.plateId));
    function references(assembly){
        for(const arc of assembly.arcs){
            const r=k.rows.find(t=>t.boundaryId===arc.sourceBoundaryId);
            assert(r&&r.plateIds.includes(arc.carrierPlateId));
            assert.equal(hash(arc.sourcePlateIds),hash(r.plateIds));
        }
        for(const h of assembly.prepared)assert(plateIds.has(h.sourcePlateId));
        for(const basin of assembly.eligible){
            assert(basin.sourcePlateIds.every(id=>plateIds.has(id)));
            if(basin.sourceBoundaryId)assert(k.rows.some(r=>r.boundaryId===basin.sourceBoundaryId));
        }
    }
    references(a);
    assert.throws(()=>references({...a,prepared:[{sourcePlateId:'missing'}]}));
    assert.throws(()=>references({...a,arcs:[{sourceBoundaryId:'missing'}]}));
    assert.throws(()=>references({...a,eligible:[{sourcePlateIds:['missing']}]}));
    assert.equal(hash(cells),initial);
    const layer=publish(m,cells,fields.signed,root);
    assert.equal(stats.base.signed,layer.signed);
    const countJoint=geo.sides.map((faces,j)=>{
        const labels={},signs=new Set();
        for(const [p,q] of faces){
            const pair=[p,q].map(i=>kind(cells[i],'unresolved')[0]).join('');
            labels[pair]=(labels[pair]||0)+1;
            signs.add(Math.sign(maps.B[p]-maps.B[q]));
        }
        return {id:k.rows[j].boundaryId,labels,both:signs.has(-1)&&signs.has(1)};
    });
    write(seed+'-local',{...fields,owners:geo.owners,faces:geo.sides,fixed:signed});
    const abridge=x=>({ranks:x.ranks,guides:x.guides,segments:x.segments.map(t=>t.spanClasses),
        conflicts:x.contradictions,basins:x.basins.map(t=>t.fixed),hot:x.hot.map(t=>t.base)});
    return {seed,kinematics:k.digest,velocity:rev.motionHash,material:initial,
        publication:v,examples,controls,normal,swapped:abridge(flip),low:abridge(low),high:abridge(high),
        countJoint,stats,layer,cross,column:column.guides,crystalline:crystalline.guides};
}
thresholds();
const rows=load('registry').map(verify);
const w=rows.find(x=>x.seed===2027808484);
const anchor=xs=>xs.find(b=>b.anchorCell===15243);
const h=history.find(x=>x.seed===w.seed);
assert.deepEqual([anchor(h.prior).largestContinentalPatchCells,anchor(h.body).continentalCells,
    anchor(h.body).largestContinentalPatchCells,anchor(w.publication.bodies).largestContinentalPatchCells,
    anchor(w.publication.upper).largestContinentalPatchCells],[1515,802,573,569,580]);
write('results',{version:'local-attribution-lab-v1',rows});
