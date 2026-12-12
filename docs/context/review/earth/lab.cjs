'use strict';
// Research inputs only. No generator registration or access to a shoreline.
const {inherit, solve} = require('../columns/balance.cjs');
const data = require('./ledger.json');
const {worldgenMacro: macro} = require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();

function check(condition, detail) {
    if (!condition) throw new RangeError(detail);
}
function exactKeys(obj, keys) {
    check(obj && Object.keys(obj).length === keys.length && keys.every(k=>Object.hasOwn(obj,k)),
        'Unexpected or missing input');
}

function neighbors(i, width, n) {
    const out=[];
    if (i%width) out.push(i-1);
    if ((i+1)%width) out.push(i+1);
    if (i>=width) out.push(i-width);
    if (i+width<n) out.push(i+width);
    return out;
}

function draw(pairs, unit) {
    let x = pairs.reduce((s,p)=>s+p[1],0)*unit;
    for (const [k,w] of pairs) {
        x-=w;
        if (x<0) return k;
    }
    throw new RangeError('Empty profile distribution');
}

// Secondary experiment only. Assume conditionally independent observed
// neighbors given the center. A missing empirical pair has zero weight.
function conditioned(observed) {
    const candidates=[];
    for (const [k,s] of data.states.entries()) {
        const degree=s.neighbors.reduce((sum,p)=>sum+p[1],0);
        let weight=degree;
        for(const other of observed){
            const entry=s.neighbors.find(([j])=>j===other);
            if(!entry) { weight=0; break; }
            weight*=entry[1]/degree;
        }
        if(weight>0) candidates.push([k,weight]);
    }
    return candidates;
}

function grow(input,allNeighbors) {
    exactKeys(input,['macroSeed','width','height']);
    const {macroSeed,width,height}=input;
    const n=width*height;
    check((macroSeed>>>0)===macroSeed && [width,height,n].every(x=>Number.isSafeInteger(x)&&x>0),
        'Invalid laboratory grid');
    const key=name=>macro.deriveMacroSubSeed(macroSeed,'macro.inheritedColumn.earthLabV1.'+name);
    const keys={frontier:key('frontier'),profile:key('profile')};
    const unit=(name,i)=>macro.deriveMacroSubSeed(keys[name],'macro.draw.n'+i)/2**32;
    const profiles=Array(n).fill(-1), parent=Array(n).fill(-1), edges=[];
    const root=Math.floor(unit('frontier',0)*n);
    function add(i,id) {
        profiles[i]=id;
        for (const j of neighbors(i,width,n)) if (profiles[j]===-1) edges.push([i,j]);
    }
    add(root,draw(data.states.map((s,i)=>[i,s.area]),unit('profile',root)));
    for(let k=1;edges.length;k++){
        const p=Math.floor(unit('frontier',k)*edges.length);
        const [i,j]=edges[p];
        edges[p]=edges[edges.length-1];
        edges.pop();
        if (profiles[j]!==-1) continue;
        parent[j]=i;
        const observed=neighbors(j,width,n).map(t=>profiles[t]).filter(id=>id>=0);
        const choices=allNeighbors ? conditioned(observed) : data.states[profiles[i]].neighbors;
        if(!choices.length) return {blockedAt:j,assigned:profiles.filter(id=>id>=0).length,observed};
        add(j,draw(choices,unit('profile',j)));
    }
    const types=profiles.map(id=>data.states[id].type);
    const family=Array(n).fill(-1);
    for(let i=0;i<n;i++){
        if (family[i]!==-1) continue;
        const stack=[i];
        family[i]=i;
        while(stack.length){
            const j=stack.pop();
            for(const q of neighbors(j,width,n)){
                if (family[q]===-1 && types[q]===types[i]){
                    family[q]=i;
                    stack.push(q);
                }
            }
        }
    }
    return {keys,profiles,parent,family};
}

// A single conversion per hypothesis, never per inventory.
function reference(name) {
    check(Object.hasOwn(data.analogues,name),'Unknown scale');
    const scale=data.analogues[name].kmPerV;
    const mantle=name.startsWith('pairAt') ? Number(name.slice(6)) : data.mantle[1];
    const column=p=>({thickness:p.T/scale,density:p.rho/mantle});
    const table=data.states.map(column);
    return {table,ref:{thickness:data.T0/scale,density:data.rho0/mantle,
        mantle:1,water:data.water/mantle,datum:0,depth:2*Math.max(...table.map(p=>p.thickness))}};
}

function evaluate(input, diagnostic) {
    exactKeys(input,['ref','columns','support','W']);
    const {ref,columns,support,W}=input;
    check(ref && ref.mantle===1 && Number.isFinite(ref.water) && ref.water>0 && ref.water<1,'Missing coupled load');
    check(Array.isArray(columns)&&columns.length,'Missing columns');
    const densities={};
    const cells=Array.from(columns,(c,i)=>{
        exactKeys(c,['thickness','density']);
        check(c.density>ref.water,'Invalid material');
        densities[i]=c.density;
        return {material:String(i),thickness:c.thickness};
    });
    check(ref.density>ref.water,'Invalid reference');
    const substrate=inherit(diagnostic?{...ref,water:0}:ref,densities,cells);
    return solve(substrate,support,W,macro.solveIndependentWaterDatum);
}
const coupled=input=>evaluate(input,false);
const passiveControl=input=>evaluate(input,true);

// Exact area weights for one regular subdivision. Each coarse cell owns
// side^2 equal micro-areas. A patch is a replacement, never an overlay.
function refine(input,side,patches) {
    exactKeys(input,['ref','columns','support','W']);
    check(Number.isSafeInteger(side)&&side>=2 && Array.isArray(patches),'Invalid subdivision');
    const count=side**2;
    check(input.support.length===input.columns.length,'Support mismatch');
    const owners=new Map();
    for(const patch of patches){
        exactKeys(patch,['parent','offsets']);
        const {parent,offsets}=patch;
        check(Number.isInteger(parent)&&parent>=0&&parent<input.columns.length&&!owners.has(parent),
            'Duplicate or unknown parent');
        check(Array.isArray(offsets)&&offsets.length===count&&Array.from(offsets).every(Number.isFinite),
            'Invalid child coverage');
        owners.set(parent,offsets);
    }
    const columns=[],support=[];
    for (let i=0;i<input.columns.length;i++) {
        const offsets=owners.get(i);
        for(let j=0;j<count;j++){
            columns.push(input.columns[i]);
            support.push(input.support[i]+(offsets?offsets[j]:0));
        }
    }
    return {...input,columns,support};
}
module.exports={domains:input=>grow(input,false),conditionedProbe:input=>grow(input,true),reference,coupled,passiveControl,refine,neighbors};
