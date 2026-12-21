'use strict';
const assert=require('node:assert/strict');
const {contract,digest,aggregate,physical,validate,processFields}=require('./observations.cjs');
const identity={version:'worldgen-v1-06a2m-atlas-3',year:3,steps:360,days:90,seed:0,
    streams:{macroGeographySeed:1,pressureSeed:2,rhythmSeed:3}};
for(const k of ['source','terrain','mesh','flux','start','end'])identity[k]=digest(k);
const data=Object.fromEntries(Object.keys(contract.schema).map(k=>[k,[.2,.3,.4,.5]]));
Object.assign(data,{starts:[1,0,1,1],wetFraction:[0,0,1,1],lake:[0,0,0,0],inundated:[0,0,0,0],
    demand:[1,1,1,1],film:[.2,.2,0,0],open:[0,0,2,1],runoff:[10,2,0,0],
    terminal:[0,2,0,0],spill:[0,0,3,0]});
const p={...contract,plate:[0,0,1,1],identity,observationHash:digest('observations'),areaBasis:'total_cell',areaM2:5,
    basin:[2,2,-1,-1],ocean:[false,false,true,true],regional:{islands:[[0,1]],parents:[0,2],subdivision:8,geometry:digest('regional')},
    width:2,neighbors:[[1,3,1,3],[2,0,2,0],[1,3,1,3],[2,0,2,0]],z:[2,1,-1,-1],down:[1,2,-1,-1],
    temperatureK:Array.from({length:4},()=>[280,280,280,280]),
    seasons:Array.from({length:4},(_,index)=>({index,data:structuredClone(data)}))};
const read=(r,h=digest(r))=>validate(Buffer.from(JSON.stringify(r)),h);
const plan=processFields(read(p));
assert.equal(plan.basins.records,1);
assert.equal(plan.water.cells,2);
assert.equal(plan.hydrology[0].returnedKg,25); // 2 * 5 direct + 3 * 5 cascade. Exclude internal 10.
assert.equal(plan.water.largest.dryness.unmetFraction[0].value,null);
assert.equal(plan.water.largest.source.support,'ocean');
assert.equal(plan.land.largest.dryness.unmetFraction[0].value,.75);
assert.equal(plan.land.largest.rhythm.seasonalSnowRange,0);
assert.equal(plan.regional.islands.largest.fineM2,5);
assert.equal(plan.regional.islands.largest.coarseM2,5);
assert.equal(plan.strict.status,'blocked_at_intake');
assert.equal(plan.strict.exported,false);
const controls={};
const expected={
    convective:["storms"],starts:["storms"],activeSeconds:["storms"],
    saturation:['atmosphere','storms'],rain:['dryness','rhythm','storms'],snowfall:['rhythm','storms'],
    snow:['rhythm'],film:['dryness','hydrology'],open:['hydrology'],melt:['hydrology','rhythm'],
    runoff:['hydrology'],demand:['dryness'],evap:['dryness'],snowDays:['rhythm'],
    wetFraction:['dryness','hydrology'],lake:['hydrology'],inundated:['dryness','hydrology'],
    terminal:['hydrology'],spill:['hydrology']
};
for(const key of Object.keys(contract.schema)){
    const r=structuredClone(p);
    const i=key==='open'||key==='spill'?2:key==='terminal'?1:0;
    const series=r.seasons[2].data[key];
    // Single-input sensitivity at the observation boundary. Wet support,
    // mass and edge transfers vary jointly in actual integrations.
    series[i]+=key==='wetFraction'||key==='inundated'?1:.1;
    assert.throws(()=>read(r,digest(p)),/checkpoint/);
    const sample=x=>aggregate(x,[0,1,2]);
    const moved=[];
    for(const channel of ['atmosphere','dryness','hydrology','rhythm','storms']){
        const before=physical(sample(p),channel),after=physical(sample(r),channel);
        assert.equal(before.score,null);
        assert.deepEqual(before.periods[0],after.periods[0]);
        if(digest(before)!==digest(after))moved.push(channel);
    }
    assert.deepEqual(moved,expected[key],key);
    assert.deepEqual(aggregate(p,[3]),aggregate(r,[3]));
    controls[key]=moved;
    series[i]=null;
    read(r);
    assert.equal(sample(r).seasons[2][key].status,'partial');
    assert.equal(sample(r).seasons[2][key].validM2,10);
    assert.equal(aggregate(r,[i]).seasons[2][key].value,null);
    series[i]=p.seasons[2].data[key][i];
    assert.equal(digest(r),digest(p));
}
// Exercise the actual owner routes as well as the per-column contract.
// Sum on a sea receiver only after its observation crossed the marine domain.
const isolated={};
const observed=r=>({
    atmosphere:r.land.largest.atmosphere,
    dryness:r.land.largest.dryness,
    hydrology:[r.basins.digest,r.hydrology],
    rhythm:r.land.largest.rhythm,
    storms:r.land.largest.storms
});
const baseline=observed(plan);
for(const [field,cell] of [['saturation',0],['demand',0],['spill',2],['snow',0],['rain',0],['convective',0]]){
    const changed=structuredClone(p);
    changed.seasons[2].data[field][cell]+=.1;
    const trial=processFields(read(changed));
    assert.deepEqual(trial.binding,plan.binding);
    assert.deepEqual(trial.strict,plan.strict);
    const result=observed(trial);
    const moved=Object.keys(result).filter(k=>digest(result[k])!==digest(baseline[k]));
    assert.deepEqual(moved,expected[field],field);
    isolated[field]=moved;
}
const lake=structuredClone(p);
const flood=lake.seasons[1].data;
flood.lake[0]=10;
flood.film[0]=0;
flood.inundated[0]=flood.wetFraction[0]=1;
lake.seasons[2].data.inundated[0]=1; // dry endpoint; interval still mixed
const dynamic=processFields(read(lake));
assert.equal(dynamic.land.largest.dryness.unmetFraction[1].validM2,5);
assert.equal(dynamic.land.largest.dryness.unmetFraction[2].validM2,5);
assert.equal(dynamic.hydrology[1].endLake.value,5);
assert.equal(dynamic.hydrology[3].endLake.value,0);
assert.deepEqual(dynamic.water,plan.water);
const cold=structuredClone(p);
cold.seasons[0].data.demand=[0,0,0,0];
cold.seasons[0].data.evap=[0,0,0,0];
assert.equal(aggregate(read(cold),[0,1]).seasons[0].unmetFraction.status,'zero demand');
const missing=structuredClone(p);
missing.seasons[2].data.snow[0]=null;
missing.seasons[1].data.spill[2]=null;
missing.seasons[0].data.terminal[1]=null;
const partial=processFields(read(missing));
assert.equal(partial.land.largest.rhythm.seasonalSnowRange,null);
assert.equal(partial.hydrology[0].returnedKg,null);
assert.equal(partial.hydrology[1].returnedKg,null);
assert.throws(()=>aggregate(p,[0,0]));
const rejects=[
    r=>r.plate[0]=-1,r=>r.seasons[0].data.starts[0]=.5,r=>r.seasons[0].data.activeSeconds[1]=1e8,
    r=>r.version='06a2m.physical-climate.atlas-2',r=>r.identity.year=4,
    r=>r.schema.rain[0]='mm/s',r=>r.areaBasis='land',r=>r.seasons[2].data.snowDays[0]=91,
    r=>r.identity.version='worldgen-v1-06a2m-atlas-2',r=>r.down[1]=0,r=>r.neighbors[0][1]=0,
    r=>r.seasons[1].data.open[0]=2,r=>r.seasons[1].data.lake[2]=1,r=>r.seasons[2].data.spill[0]=2,
    r=>r.seasons[1].data.terminal[0]=1,r=>r.seasons[0].data.terminal[1]=1,r=>r.ocean[1]=true,
    r=>delete r.seasons[3].data.snow,r=>r.seasons[2].index=0,r=>r.seasons[2].data.film[2]=-1,
    r=>r.regional.parents.push(0),r=>r.regional.islands[0].push(2),r=>r.identity.steps=0
];
for(const mutate of rejects){
    const r=structuredClone(p);
    mutate(r);
    assert.throws(()=>read(r));
}
const splice=structuredClone(p);
splice.basin[0]=1;
assert.throws(()=>processFields(read(splice)),/drainage and hydrology disagree/);
assert.deepEqual(plan,processFields(read(p)));
console.log(JSON.stringify({version:p.version,synthetic:true,controls,isolated,rejected:rejects.length,
    fixture:digest(plan),visits:plan.visits,strict:plan.strict.status},null,1));
