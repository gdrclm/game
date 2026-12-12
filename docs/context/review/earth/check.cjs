'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {domains,conditionedProbe,reference,coupled,passiveControl,refine,neighbors}=require('./lab.cjs');
const data=require('./ledger.json');
const archive=require('../columns/motion.json');
const {worldgenMacro:m}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const hash=x=>createHash('sha256').update(x).digest('hex');
const fingerprint=x=>hash(JSON.stringify(x));
const digest=name=>hash(fs.readFileSync(__dirname+'/'+name));
assert.equal(digest('CONTRACT.md'),'eeeaffb15967b940a6d2a22816f5b443b62be63ffeade418c08de3c8bf0c21b4');
assert.equal(digest('ledger.json'),'8910f8b8f409a144364e0f91466a18b25e76ef6b0b2f29eb3692a8eabfc2da2d');
const close=(a,b)=>assert(Number.isFinite(a)&&Math.abs(a-b)<1e-11, [a,b].join(' vs '));
const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
const results=[];
const test=(name,fn)=>results.push({name,values:fn()});
const {ref}=reference('volumeMean');
const col={thickness:ref.thickness,density:ref.density};
const beta=ref.water;
const uniform=(n,W=.08)=>({ref,columns:Array(n).fill(col),support:Array(n).fill(0),W});
const profile=a=>a.output.map(c=>c.surface);
const depth=a=>a.output.map(c=>c.depth);
const fixed=(a,h,b)=>mean(a.output.map(c=>Math.max(0,h-c.free)/(1-b)));
function verify(input,run) {
    const {W,columns,ref:r,support}=input;
    const c0=r.thickness*(1-r.density);
    const load0=r.depth-c0;
    let worst=0;
    for (const [i,c] of run.output.entries()){
        const {density,thickness}=columns[i];
        const expected=r.datum+thickness*(1-density)-c0+support[i];
        close(c.free,expected);
        close(c.surface,expected-r.water*c.depth);
        close(c.depth,Math.max(0,run.level-c.surface));
        const mass=density*thickness;
        const below=r.depth+c.surface-r.datum-thickness;
        assert(below>=0);
        const load=mass+below+r.water*c.depth;
        close(load,load0+support[i]);
        close(load,c.load);
        worst=Math.max(worst,Math.abs(load-load0-support[i]));
    }
    close(mean(depth(run)),W);
    // Independent inversion at a trial h, without the sorted prefix solver.
    let lo=Math.min(...run.output.map(c=>c.free)),hi=Math.max(...run.output.map(c=>c.free))+W;
    if (W>0) for(let j=0;j<80;j++){
        const mid=(lo+hi)/2;
        if(fixed(run,mid,r.water)<W) lo=mid;
        else hi=mid;
    }
    close(run.level,lo);
    return {load:worst,water:Math.abs(mean(depth(run))-W),level:Math.abs(run.level-lo)};
}
for (const state of data.states) {
    for(const [id,weight] of state.neighbors){
        assert(weight>0);
        const reverse=data.states[id].neighbors.find(([k])=>data.states[k]===state);
        assert.equal(reverse[1],weight);
    }
}
for(const name of Object.keys(data.analogues)){
    const {ref:r,table:p}=reference(name);
    assert(r.water>0 && r.water<1);
    const input={ref:r,columns:p,support:p.map(()=>0),W:data.H/2};
    verify(input,coupled(input));
}
test('equal columns and datum, depth and zero inventory',()=>{
    const a=uniform(3);
    const run=coupled(a);
    close(run.level,(1-beta)*a.W);
    for(const c of run.output) close(c.surface,-beta*a.W);
    const empty=coupled({...a,W:0});
    assert(depth(empty).every(d=>d===0));
    const shifted=coupled({...a,ref:{...ref,datum:1}});
    close(shifted.level,1+run.level);
    depth(shifted).forEach(d=>close(d,a.W));
    const lower=coupled({...a,ref:{...ref,depth:2*ref.depth}});
    assert.deepEqual(depth(lower),depth(run));
    return {beta,level:run.level,surface:profile(run),error:verify(a,run)};
});
test('exact transition, monotone filling and passive control',()=>{
    const gap=.125;
    const critical=gap/(2*(1-beta));
    const base={...uniform(2),support:[0,gap]};
    const rows=[0,gap/2,(gap/2+critical)/2,critical,critical+.01,critical+.02].map(W=>{
        const a={...base,W};
        const run=coupled(a),passive=passiveControl(a);
        verify(a,run);
        close(run.output[1].depth,Math.max(0,W-critical));
        close(run.output[0].depth,Math.min(2*W,W+critical));
        return {W,h:run.level,depth:depth(run),passive:depth(passive)};
    });
    assert(rows[2].depth[1]===0 && rows[2].passive[1]>0);
    for(let i=1;i<rows.length;i++){
        assert(rows[i].h>rows[i-1].h);
        assert(rows[i].depth.every((d,j)=>d>=rows[i-1].depth[j]));
    }
    return {critical,rows};
});
test('thickness, density, neutral contrast, separate current and inheritance',()=>{
    const a=uniform(4);
    const dT=col.thickness/2, dr=(1-col.density)/2;
    const columns=[col,{...col,thickness:col.thickness+dT},{...col,density:col.density+dr},
        {thickness:col.thickness+dT,density:col.density+dr}];
    const off={...a,columns},on={...off,support:[0,.01,0,-.01]};
    const full=coupled(on),quiet=coupled(off);
    const anomaly=[0,dT*(1-col.density),-dr*col.thickness,dT*(1-col.density)-dr*(col.thickness+dT)];
    const flat=coupled({...a,support:on.support});
    const neutral=coupled({...off,ref:{...ref,density:1},columns:columns.map(c=>({...c,density:1}))});
    full.output.forEach((c,i)=>{
        close(c.free-flat.output[i].free,anomaly[i]);
        close(c.surface-quiet.output[i].surface,on.support[i]-beta*(c.depth-quiet.output[i].depth));
        close(neutral.output[i].free,0);
    });
    assert.deepEqual(coupled(on),full);
    assert.deepEqual(coupled(off),quiet);
    return {anomaly,full:profile(full),quiet:profile(quiet),error:verify(on,full)};
});
test('open sea and enclosed capacity share a static datum',()=>{
    const a={...uniform(9,.02),support:[0,.25,.25,.25,0,.25,.25,.25,.25]};
    const run=coupled(a);
    const split=m.measureWaterAccommodation(profile(run),{width:3,height:3},run.level);
    close(split.openEquivalentDepth,.01);
    close(split.enclosedEquivalentDepth,.01);
    close(split.equivalentDepth,a.W);
    return {split,error:verify(a,run)};
});
test('process ledger on free geometry and exact child area replacement',()=>{
    const a={...uniform(3),support:[-.10,.025,.18]};
    const stages=[];
    function record(name,input){
        const run=coupled(input);
        const old=stages.at(-1)?.h ?? run.level;
        const residual=fixed(run,old,beta)-a.W;
        stages.push({name,h:run.level,atOldLevel:residual,afterSolve:run.mean-a.W,
            error:verify(input,run)});
        return run;
    }
    record('initial',a);
    record('exchange', {...a,support:[-.09,.025,.17]});
    const peak=record('volcanic geometry',{...a,support:[-.04,.025,.17]});
    const cut={...a,support:[-.04,0,.17]};
    const eroded=record('abrasion geometry',cut);
    assert(stages[2].atOldLevel<0 && stages[3].atOldLevel>0);
    assert(peak.level>eroded.level);
    const same=record('uniform subdivision',refine(cut,2,[{parent:1,offsets:[0,0,0,0]}]));
    close(same.level,eroded.level);
    const patch=refine(cut,2,[{parent:1,offsets:[-.12,-.12,.12,.12]}]);
    const updated=record('replaced patch',patch);
    assert(stages[5].atOldLevel>0);
    assert.equal(updated.output.length,12);
    const d=depth(updated);
    close((d[0]+mean(d.slice(4,8))+d[8])/3,a.W);
    const wrong=(d[0]+d[8]+d.slice(4,8).reduce((s,v)=>s+v,0))/6;
    assert(Math.abs(wrong-a.W)>1e-5);
    // Applying a second load to a loaded surface is observably wrong.
    const extra=coupled({...a,support:profile(coupled(a))});
    assert(Math.abs(extra.level-stages[0].h)>1e-5);
    return {stages,wrongEqualCellMean:wrong,duplicateLevel:extra.level};
});
test('invalid inputs and downstream feedback rejected',()=>{
    const a=uniform(2);
    const bad=[...['route','admission','q','land','mass','level'].map(k=>()=>coupled({...a,[k]:1})),
        ...[NaN,Infinity,-1].map(W=>()=>coupled({...a,W})),
        ...[0,1,-1,NaN,Infinity,ref.density].map(w=>()=>coupled({...a,ref:{...ref,water:w}})),
        ...[{mass:1},{density:beta},{density:1.1},{thickness:0},{thickness:Infinity}].map(change=>
            ()=>coupled({...a,columns:[col,{...col,...change}]})),
        ()=>coupled({...a,support:[0,NaN]}),()=>coupled({...a,support:[0,-ref.depth]}),
        ()=>coupled({...a,support:[0]}),()=>coupled({...a,ref:{...ref,depth:0}}),
        ()=>domains({macroSeed:1,width:12,height:16,q:.5}),
        ()=>domains({macroSeed:-1,width:16,height:12}),
        ()=>refine(a,2,[{parent:1,offsets:[0]}]),()=>refine(a,2,[{parent:2,offsets:[0,0,0,0]}]),
        ()=>refine(a,2,Array(2).fill({parent:0,offsets:[0,0,0,0]})),()=>reference('unknown'),
        ()=>passiveControl({...a,ref:{...ref,water:'0.3'}}),
        ()=>coupled({...a,columns:[col,{...col,q:.5}]})];
    for (const reject of bad) assert.throws(reject,RangeError);
    return {rejected:bad.length};
});

function validateGrid(grid,width){
    const {parent,profiles,family}=grid;
    const type=profiles.map(id=>data.states[id].type);
    const n=parent.length;
    let same=0,all=0,tree=0,unseen=0;
    assert.equal(parent.filter(i=>i<0).length,1);
    const adjacent=(i,j)=>data.states[profiles[i]].neighbors.some(([k])=>k===profiles[j]);
    for(let i=0;i<n;i++){
        const around=neighbors(i,width,n);
        if(parent[i]>=0){
            assert(around.includes(parent[i]) && adjacent(i,parent[i]));
            tree+=Number(type[i]===type[parent[i]]);
        }
        let k=i;
        for(let l=0;k>=0;l++){
            assert(l<n);
            k=parent[k];
        }
        for(const j of around) if(j>i){
            all++;
            same+=Number(type[i]===type[j]);
            unseen+=Number(!adjacent(i,j));
            assert.equal(type[i]===type[j],family[i]===family[j]);
        }
    }
    for(const id of new Set(family)){
        const connected=new Set([id]);
        for(const i of connected){
            for(const j of neighbors(i,width,n)) if(type[j]===type[id]) connected.add(j);
        }
        assert.equal(connected.size,family.filter(f=>f===id).length);
        assert([...connected].every(i=>family[i]===id));
    }
    return {families:new Set(family).size,types:new Set(type).size,
        treeSame:tree/(n-1),allSame:same/all,unseenPairs:unseen,edges:all};
}

function sample(row){
    const {seed,macroSeed,inventory}=row;
    const W=inventory.equivalentDepth;
    assert.deepEqual(m.referenceBasinWaterInventory(macroSeed,data.H),inventory);
    assert.equal(row.quietHash,row.reversedQuietHash);
    assert(row.restored && row.change>0);
    const input={macroSeed,width:16,height:12};
    const grid=domains(input);
    assert.deepEqual(domains(input),grid);
    const stats=validateGrid(grid,input.width);
    const probe=conditionedProbe(input);
    assert.deepEqual(probe,conditionedProbe(input));
    let conditioned=probe;
    if (probe.profiles) {
        assert.deepEqual(grid.parent,probe.parent);
        conditioned=validateGrid(probe,input.width);
        assert.equal(conditioned.unseenPairs,0);
    } else {
        assert(probe.observed.length>1);
        assert(!data.states.some(s=>probe.observed.every(q=>s.neighbors.some(([k])=>k===q))));
    }
    const scenarios={};
    for (const name of Object.keys(data.analogues)){
        const {ref:r,table:p}=reference(name);
        const columns=grid.profiles.map(id=>p[id]);
        const s={ref:r,columns,support:columns.map(()=>0),W};
        const full=coupled(s);
        const passive=passiveControl(s);
        const error=verify(s,full);
        verify({...s,ref:{...r,water:0}},passive);
        assert.deepEqual(full.output.map(c=>c.free),passive.output.map(c=>c.free));
        assert(full.level<passive.level);
        const monotone=[data.H/3,W,data.H/2].map(w=>coupled({...s,W:w}));
        assert(monotone[0].level<full.level && full.level<monotone[2].level);
        assert.deepEqual(monotone[1],full);
        const control={...s,support:columns.map((_,i)=>i===0?data.H/4:0)};
        const shifted=coupled(control);
        close(shifted.output[0].free-full.output[0].free,data.H/4);
        assert(shifted.level>=full.level-1e-12);
        verify(control,shifted);
        assert.deepEqual(coupled(s),full);
        scenarios[name]={h:full.level,passiveH:passive.level,beta:r.water,
            rmsFree:Math.sqrt(mean(full.output.map(c=>c.free**2))),
            maxDepth:Math.max(...depth(full)),wetSwitches:full.output.filter((c,i)=>
                (c.depth>0)!==(passive.output[i].depth>0)).length,
            supportDeltaH:shifted.level-full.level,error,hash:fingerprint(full)};
    }
    return {seed,macroSeed,W,keys:grid.keys,gridHash:fingerprint(grid),stats,conditioned,scenarios};
}
const rows=archive.rows.map(sample);
assert.equal(new Set(rows.map(r=>r.gridHash)).size,6);
assert.equal(require('../columns/fixtures.json').tests.length,12);
console.log(JSON.stringify({version:data.version,contract:digest('CONTRACT.md'),ledger:digest('ledger.json'),
    priorFixtures:digest('../columns/fixtures.json'),priorMotion:digest('../columns/motion.json'),
    results,rows},null,2));
