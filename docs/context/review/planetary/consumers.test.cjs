'use strict';
const assert=require('node:assert/strict');
const {version,validate,physical,aggregate,zones,processFields,digest}=require('./consumers.cjs');
const {series,channels,hash}=require('../vertical-exchange/interface.cjs');
const identity={version:'worldgen-v1-06a2m-atlas-1',steps:360,year:3,days:90};
for(const key of ['mesh','flux','terrain','source','start','end'])identity[key]=hash(key);
const data=Object.fromEntries(Object.keys(series).map(k=>[k,[.2,.3,.4,.5]]));
data.wetFraction=[0,0,1,1];
data.demand=[1,1,1,1];
data.film=[.2,.2,0,0];
data.open=[0,0,1,1];
data.runoff=[1,2,0,0];
const p={version,identity,schema:series,areaBasis:'total_cell',areaM2:5,
    neighbors:[[1,3,1,3],[2,0,2,0],[1,3,1,3],[2,0,2,0]],z:[2,1,-1,-1],down:[1,2,-1,-1],
    temperatureK:Array.from({length:4},()=>[280,280,265,265]),
    seasons:Array.from({length:4},(_,index)=>({index,data:structuredClone(data)}))};
const raw=r=>Buffer.from(JSON.stringify(r));
const base=validate(raw(p),digest(p));
const plan=processFields(base);
assert.equal(plan.basins.records,1);
assert.equal(plan.water.cells,2);
assert.equal(plan.hydrology[0].returnedKg,10); // Only final edge, no double count
assert.equal(plan.water.largest.dryness.unmetFraction[0].value,null);
assert.equal(plan.water.largest.storms.score,null);
assert.equal(plan.land.largest.dryness.unmetFraction[0].value,.75);
assert.equal(plan.land.largest.rhythm.seasonalSnowRange,0);
const channel=(r,k)=>physical(aggregate(r,[0,1]),k);
const controls={};
for(const key of Object.keys(series)){
    const r=structuredClone(base);
    const periods=key==='wetFraction'?[0,1,2,3]:[2];
    for(const s of periods)r.seasons[s].data[key][0]+=.1;
    validate(raw(r),digest(r));
    assert.throws(()=>validate(raw(r),digest(base)));
    const moved=[];
    for(const k of Object.keys(channels)){
        const before=channel(base,k),after=channel(r,k);
        if(key!=='wetFraction')assert.deepEqual(before.periods[0],after.periods[0]);
        if(digest(before)!==digest(after))moved.push(k);
        const expected=channels[k].includes(key)||(key==='wetFraction'&&k==='dryness');
        assert.equal(moved.includes(k),expected,key+' '+k);
    }
    assert.deepEqual(aggregate(base,[2]),aggregate(r,[2]));
    controls[key]=moved;
    for(const s of periods)r.seasons[s].data[key][0]=null;
    validate(raw(r),digest(r));
    const mixed=aggregate(r,[0,1]).seasons[2][key];
    assert.equal(mixed.status,'partial');
    assert.equal(mixed.validM2,5);
    assert.equal(aggregate(r,[0]).seasons[2][key].value,null);
    for(const s of periods)r.seasons[s].data[key][0]=base.seasons[s].data[key][0];
    assert.equal(digest(r),digest(base));
    assert.deepEqual(aggregate(r,[0,1]),aggregate(base,[0,1]));
}
for(const mutate of [r=>r.version='06a2l.physical-climate.v1',r=>r.identity.year=4,
    r=>r.schema.rain[0]='mm/s',r=>r.areaBasis='land',r=>r.seasons[2].data.snowDays[0]=91,
    r=>r.seasons[1].data.wetFraction[1]=1,r=>r.down[1]=0,r=>r.neighbors[0][1]=0,r=>r.seasons[1].data.saturation[0]=2,
    r=>delete r.seasons[3].data.snow,r=>r.seasons[2].index=0,r=>r.seasons[2].data.film[2]=-1]){
    const r=structuredClone(base);
    mutate(r);
    assert.throws(()=>validate(raw(r),digest(r)));
}
const cold=structuredClone(base);
cold.seasons[0].data.demand=[0,0,0,0];
cold.seasons[0].data.evap=[0,0,0,0];
assert.equal(channel(cold,'dryness').unmetFraction[0].status,'zero demand');
assert.equal(channel(cold,'dryness').unmetFraction[0].value,null);
assert.equal(zones(base).length,2);
assert.equal(plan.water.largest.source.support,'wet_centers');
assert.equal(plan.water.largest.source.count,2);
const missing=structuredClone(base);
missing.seasons[2].data.snow[0]=null;
assert.equal(channel(missing,'rhythm').seasonalSnowRange,null);
assert.equal(channel(missing,'rhythm').periods[2].snow.status,'partial');
assert.equal(aggregate(missing,[]).seasons[2].snow.status,'missing');
assert.throws(()=>aggregate(missing,[0,0]));
const wrong=structuredClone(base);
wrong.identity.mesh=hash('other topology');
assert.throws(()=>validate(raw(wrong),digest(base)));
console.log(JSON.stringify({version,synthetic:true,controls,fixture:digest(plan),visits:plan.visits},null,1));
