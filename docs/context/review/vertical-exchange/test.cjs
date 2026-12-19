'use strict';
const assert=require('node:assert/strict');
const {hash,validate,version,series,channels,aggregate,inputs}=require('./interface.cjs');
const id={model:'pressure-fractions.v1',width:2,height:1,dx:3,steps:360,seed:1,tau:1000,year:3,boundary:'wall'};
for(const k of ['streams','terrain','source','flux','start','end'])id[k]=hash(k);
const data=Object.fromEntries(Object.keys(series).map(k=>[k,[.2,.4]]));
const fixture={version,identity:id,area:'total_cell',days:90,schema:series,
    seasons:Array.from({length:4},(_,index)=>({index,data:structuredClone(data)}))};
const wire=p=>Buffer.from(JSON.stringify(p));
const pin=p=>({identity:structuredClone(p.identity),sha256:hash(wire(p))});
const load=p=>validate(wire(p),pin(p));
const base=load(fixture);
const bands=p=>Object.fromEntries(Object.keys(channels).map(k=>[k,inputs(aggregate(p,[0,1]),k)]));
const old=bands(base);
const journal={};
for(const key of Object.keys(series)){
    const p=structuredClone(base);
    p.seasons[2].data[key][0]=.6;
    assert.throws(()=>validate(wire(p),pin(base)));
    const moved=bands(load(p));
    const touched=[];
    for(const [k,list] of Object.entries(channels)){
        const changed=JSON.stringify(old[k])!==JSON.stringify(moved[k]);
        assert.equal(changed,list.includes(key));
        if(changed)touched.push(k);
        assert.deepEqual(moved[k].periods[1],old[k].periods[1]);
    }
    journal[key]=touched;
    assert.deepEqual(aggregate(p,[1]),aggregate(base,[1]));
    p.seasons[2].data[key][0]=null;
    const cell=aggregate(load(p),[0,1]).seasons[2][key];
    assert.deepEqual(cell,{value:.4,status:'partial',validArea:9});
    assert.equal(aggregate(p,[0]).seasons[2][key].status,'missing');
    p.seasons[2].data[key][0]=.2;
    assert.deepEqual(bands(load(p)),old);
    assert.deepEqual(pin(p),pin(base));
}
for(const mutate of [p=>p.schema.rain[0]='mm/day',p=>p.version='historical',p=>p.days=365,
    p=>p.area='wet',p=>p.seasons[0].data.saturation[0]=1.01,p=>p.seasons[1].index=2,
    p=>delete p.seasons[2].data.snow,p=>p.seasons[0].data.open[0]=-1]){
    const x=structuredClone(base);
    mutate(x);
    assert.throws(()=>load(x));
}
const bad=pin(base);
bad.identity.tau=0;
assert.throws(()=>validate(wire(base),bad));
assert.throws(()=>aggregate(base,[0,0]));
assert.throws(()=>aggregate(base,[2]));
const dry=structuredClone(base);
dry.seasons[0].data.demand=[0,0];
assert.equal(bands(load(dry)).dryness.periods[0].demand.value,0);
assert.deepEqual(bands(base),old);
console.log(JSON.stringify({version,checkpoint:pin(base),interventions:journal},null,1));
