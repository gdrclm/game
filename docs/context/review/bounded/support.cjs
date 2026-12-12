'use strict';
// Replay two source contracts against exactly one provisional load solution.
// No geography export, automatic search or admission.
const fs=require('node:fs');
const assert=require('node:assert/strict');
const hash=x=>require('node:crypto').createHash('sha256').update(JSON.stringify(x)).digest('hex');
const {worldgenMacro:m}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const earth=require('../earth/ledger.json');
const {coupled,reference}=require('../earth/lab.cjs');
const {ref}=reference('volumeMean');
const folder=process.argv[2];
const read=name=>JSON.parse(fs.readFileSync(folder+'/'+name+'.json'));
function inspect(row){
    const {seed}=row;
    const {macroSeed,width,height,columns:src,inventory,fractions}=read(seed+'-input');
    const maps=read(seed+'-current');
    assert.equal(hash(maps),row.mapHash);
    const worldBounds={width,height};
    const args={macroSeed,worldBounds,independentSeaLevel:true,finiteContact:true,transmitRidgeLoad:true};
    const k=m.generateObservedContactTectonicSkeleton(args).outputs.intermediateOutputs;
    const plates=k.plateSeedDistribution.plateSeeds;
    const crust=m.buildContinentalCrust(plates,worldBounds);
    const columns=src.map(([t,rho])=>({thickness:t*earth.H/earth.analogues.volumeMean.HanalogKm,density:rho/earth.mantle[1]}));
    const support=maps.current.map((u,i)=>(u+maps.dx[i])+maps.rise[i]);
    const solution=coupled({columns,ref,W:inventory.equivalentDepth,support});
    assert.equal(hash(solution.output),row.branches[0].states.combined.responseHash);
    const values=solution.output.map(c=>c.surface-solution.level);
    const published=m.publishContinentalCrust(crust,{...worldBounds,values});
    const validate=c=>Array.from(m.validateContinentalCrust({plates,worldBounds,continentalCrust:c}));
    assert.deepEqual(validate(published),[]);
    const land=values.map(x=>Number(x>0));
    const measure=q=>m.measureContinentalBodies(land,q,width,height);
    const body=measure(maps.q);
    const errors=validate({...published,bodies:body});
    if(body.length)assert.deepEqual(errors,['Continental-crust body evidence must agree with the spatial material and land carriers.']);
    const prior=published.bodies;
    const lower=measure(fractions.map(([a])=>a));
    const upper=measure(fractions.map(([a,b])=>a+b));
    const supported=xs=>xs.filter(x=>2*x.largestContinentalPatchCells>=x.landCells).length;
    assert(supported(lower)<=supported(body)&&supported(body)<=supported(upper));
    const ambiguous=fractions.filter(([a,b])=>a<=.5&&a+b>.5).length;
    const stableConflict=fractions.filter(([a,b],i)=>maps.oldQ[i]>.5?a+b<=.5:a>.5).length;
    const areaClasses=plates.map(()=>[0,0,0]);
    fractions.forEach(([a,b],i)=>{
        const d=plates.map(({seedPoint:p})=>(p.x-i%width)**2+(p.y-Math.floor(i/width))**2);
        const t=areaClasses[d.indexOf(Math.min(...d))];
        t[0]+=a; t[1]+=a+b; t[2]++;
    });
    const ranges=areaClasses.map(([a,b,n])=>[a/n,b/n]);
    return {seed,level:solution.level,landCells:land.reduce((a,b)=>a+b),signed:hash(values),
        stableConflict,ambiguous,ranges,prior,lower,body,upper,
        counts:[prior,lower,body,upper].map(supported),errors};
}
fs.writeFileSync(folder+'/support.json',JSON.stringify(read('current').map(inspect),null,1)+'\n');
