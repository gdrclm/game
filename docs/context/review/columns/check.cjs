'use strict';
const assert=require('node:assert/strict');
const {inherit,solve,model}=require('./balance.cjs');
const {worldgenMacro:m}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const water=m.solveIndependentWaterDatum;
const ref={thickness:1,density:3,mantle:4,water:0,depth:4,datum:0};
const materials={light:2, standard:3, neutral:4};
const cell=(thickness=1,material='standard')=>({thickness,material});
const make=(cells,r=ref,mat=materials)=>inherit(r,mat,cells);
const close=(a,b)=>assert(Number.isFinite(a)&&Math.abs(a-b)<1e-12,[a,b].join(' vs '));
const tests=[];
function test(name,fn){tests.push({name,values:fn()});}
const run=(s,u,w=0)=>solve(s,u,w,water);
test('identical columns and no inventory',()=>{
    const s=make([cell(),cell()]);
    const a=run(s,[0,0]);
    assert.deepEqual(a.output.map(c=>c.surface),[0,0]);
    assert(a.output.every(c=>c.depth===0 && c.load===15));
    return a;
});
test('mass, signs and mixed derivative',()=>{
    const s=make([cell(),cell(2),cell(.5),cell(1,'light'),cell(2,'light'),cell(1,'neutral')]);
    assert.deepEqual(s.cells.map(c=>c.mass),[3,6,1.5,2,4,4]);
    const a=run(s,s.cells.map(()=>0));
    assert.deepEqual(a.output.map(c=>c.surface),[0,.25,-.125,.25,.75,-.25]);
    assert(a.output.every(c=>c.load===15));
    return s.cells;
});
test('equal buoyancy, different mass and thickness sensitivity',()=>{
    const a=make([cell(1,'light'),cell(2)]);
    close(a.cells[0].equilibrium,a.cells[1].equilibrium);
    assert.notEqual(a.cells[0].mass,a.cells[1].mass);
    const b=make([cell(1.5,'light'),cell(2.5)]);
    const shifts=b.cells.map((c,i)=>c.equilibrium-a.cells[i].equilibrium);
    assert.deepEqual(shifts,[.25,.125]);
    return {sameHeight:a.cells,shifts};
});
test('zero material contrast and neutral mantle limit',()=>{
    const cells=[cell(),cell(1,'light'),cell(2,'light')];
    const uniform=make(cells,ref,{light:3,standard:3});
    assert.deepEqual(uniform.cells.map(c=>c.equilibrium),[0,0,.25]);
    const neutral=make(cells,{...ref,density:4},{light:4,standard:4});
    assert(neutral.cells.every(c=>!c.equilibrium));
    return {uniform:uniform.cells,neutral:neutral.cells};
});
test('connected inherited lens, independent support, removal and restoration',()=>{
    const cols=[1,1.5,2,1.5,1].map(t=>cell(t));
    const s=make(cols);
    const u=[.125,-.125,0,.125,-.125];
    const zeros=cols.map(()=>0);
    const flat=make(cols.map(()=>cell()));
    const a=run(s,u),b=run(s,zeros),c=run(flat,u),d=run(flat,zeros);
    for(const i of cols.keys()){
        close(a.output[i].surface-b.output[i].surface,u[i]);
        close(a.output[i].surface-c.output[i].surface,b.output[i].surface-d.output[i].surface);
        close(a.output[i].surface,b.output[i].surface+u[i]);
        close(a.output[i].load,15+4*u[i]);
    }
    assert.deepEqual(run(make(cols),u),a);
    return {lens:b.output.map(c=>c.surface),support:u,joint:a.output.map(c=>c.surface)};
});
test('one wet cell, one exposed, same inventory and implicit water load',()=>{
    // Labels are witnesses only. No classification or exposure rule enters the operator.
    const cols=[cell(1,'continental'),cell(1,'oceanic')];
    const mat={continental:2,oceanic:3};
    const s=make(cols,{...ref,water:1},mat);
    const u=[-.25,.5];
    const a=run(s,u,.125);
    close(a.level,.1875);
    close(a.output[0].depth,.25);
    close(a.output[0].surface,-.0625);
    close(a.output[1].surface,.5);
    close(a.output[1].depth,0);
    const passive=run(make(cols,ref,mat),u,.125);
    close(passive.level,.25);
    close(passive.mean,a.mean);
    return {coupled:a,passive};
});
test('uniform load, offset invariance and unit covariance',()=>{
    const wet={...ref,water:1};
    const a=run(make([cell(),cell()],wet),[0,0],.5);
    close(a.level,.375);
    close(a.output[0].surface,-.125);
    const b=run(make([cell(),cell()],{...wet,datum:7}),[0,0],.5);
    close(b.level,a.level+7);
    const c=run(make([cell(2),cell(2)],{...wet,depth:8,thickness:2}),[0,0],1);
    close(c.level,2*a.level);
    return {level:a.level,shifted:b.level,rescaled:c.level};
});
test('independent volume solve by bisection on sloping floor',()=>{
    let worst=0, count=0;
    for(const fluid of [0,.5,1,1.5]) for(const W of [.03125,.125,.25,.5]){
        const s=make([cell(.5),cell(1,'light'),cell(1.5),cell(2)],{...ref,water:fluid});
        const u=[-.25,0,.25,-.125];
        const a=run(s,u,W);
        let lo=-4,hi=4;
        for(let i=0;i<80;i++){
            const mid=(lo+hi)/2;
            const volume=s.cells.reduce((sum,c,j)=>sum+Math.max(0,mid-u[j]-c.equilibrium)*4/(4-fluid),0)/4;
            if(volume<W)lo=mid; else hi=mid;
        }
        close(a.level,hi);
        for(const c of a.output)close(c.depth,Math.max(0,a.level-c.surface));
        worst=Math.max(worst,Math.abs(a.level-hi),a.residual,Math.abs(a.mean-W));
        count++;
    }
    return {count,worst};
});
test('coherent inherited domains with fixed water and reversible current forcing',()=>{
    const r={...ref,water:1};
    const thickness=[1,1,1.25,1.5,1.75,1.5,1.25,1,1];
    const cols=thickness.map((t,i)=>cell(t,i>=2 && i<=4?'light':'standard'));
    const u=[0,0,-.125,-.25,-.125,0,.125,.25,.125];
    const off=u.map(()=>0);
    const background=make(cols,r);
    const w=.25;
    const full=run(background,u,w);
    const quiet=run(background,off,w);
    const flat=run(make(cols.map(()=>cell()),r),u,w);
    const uniform=run(make(cols,r,{standard:3,light:3}),u,w);
    const thinner=run(make(cols.map(c=>cell(1,c.material)),r),u,w);
    const signal=full.output.map(c=>c.surface);
    assert.deepEqual(run(make(cols,r),u,w),full);
    assert.deepEqual(run(background,off,w),quiet);
    assert.notDeepEqual(full,flat);
    assert.notDeepEqual(full,quiet);
    assert(full.output.some(c=>c.depth>0) && full.output.some(c=>c.depth===0));
    for(const i of cols.keys()) {
        const c=full.output[i];
        close(c.free-quiet.output[i].free,u[i]);
        close(c.surface-quiet.output[i].surface,u[i]-.25*(c.depth-quiet.output[i].depth));
        close(c.free-flat.output[i].free,background.cells[i].buoyancy-.25);
        close(c.free-uniform.output[i].free,cols[i].material==='light'?.25*thickness[i]:0);
        close(c.free-thinner.output[i].free,(thickness[i]-1)*(1-background.cells[i].density/4));
    }
    return {thickness,material:cols.map(c=>c.material),support:u,inventory:w,
        quiet:quiet.output.map(c=>c.surface),quietLevel:quiet.level,
        current:signal,level:full.level,depth:full.output.map(c=>c.depth)};
});
test('constant crust mass alone does not determine position',()=>{
    const s=make([cell(1),cell(1.5,'light')]);
    close(s.cells[0].mass,s.cells[1].mass);
    close(s.cells[1].equilibrium-s.cells[0].equilibrium,.5);
    return s.cells;
});
test('column degeneracy under fixed water, datum and current support',()=>{
    // Change the density deficit and thickness reciprocally, including the
    // reference column. Keep datum, compensation depth, fluid and support fixed.
    const u=[0,-.125,.25,0];
    const sample=k=>{
        const density=rho=>4-(4-rho)/k;
        const r={...ref,depth:12,water:1,thickness:k,density:density(3)};
        const mat={standard:density(3),light:density(2)};
        const s=make([cell(k),cell(1.5*k,'light'),cell(2*k,'light'),cell(.5*k)],r,mat);
        const a=run(s,u,.25);
        return {k,level:a.level,mass:s.cells.map(c=>c.mass),
            surface:a.output.map(c=>c.surface),depth:a.output.map(c=>c.depth)};
    };
    const first=sample(1);
    const others=[2,4].map(sample);
    assert(first.depth.some(d=>d===0) && first.depth.some(d=>d>0));
    for (const other of others) {
        close(other.level,first.level);
        assert.deepEqual(other.surface,first.surface);
        assert.deepEqual(other.depth,first.depth);
        assert(other.mass.every((v,i)=>v>first.mass[i]));
    }
    return [first,...others];
});
test('invalid input, duplicate sources and damaged balance rejected',()=>{
    const s=make([cell()]);
    const bad=[()=>make([]),()=>make(new Array(2)),()=>make([cell(0)]),()=>make([cell(-1)]),()=>make([cell(NaN)]),
        ()=>make([cell(10)]),()=>make([cell(1,'missing')]),()=>make([cell()],ref,{standard:5}),
        ()=>make([cell()],{...ref,water:4}),()=>make([cell()],{...ref,depth:.5}),
        ()=>make([cell()],{...ref,mantle:Infinity}),()=>make([{...cell(),mass:7}]),
        ()=>make([{...cell(),q:.8}]),()=>make([{...cell(),elevation:.1}]),
        ()=>make([{...cell(),route:1}]),()=>make([{...cell(),eligible:true}]),
        ()=>make([{...cell(),land:true}]),()=>run(s,[]),()=>run(s,[-10]),
        ()=>run(s,[NaN]),()=>run(s,[0],-1),()=>run(s,[0],Infinity),
        ()=>solve(s,[0],1,()=>0),()=>solve({...s,cells:[{...s.cells[0],mass:4}]},[0],0,water)];
    for(const fn of bad) assert.throws(fn,RangeError);
    return {rejected:bad.length};
});
console.log(JSON.stringify({model,reference:ref,materials,tests},null,2));
