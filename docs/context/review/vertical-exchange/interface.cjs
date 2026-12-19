'use strict';
// Observations only. No replacement score or selection fallback.
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const hash=x=>createHash('sha256').update(x).digest('hex');
const version='06a2l.physical-climate.v1';
const series={
    saturation:['1','time_mean'],
    rain:['kg/m2','interval'],snowfall:['kg/m2','interval'],
    snow:['kg/m2','end'],film:['kg/m2','end'],open:['kg/m2','end'],
    melt:['kg/m2','interval'],runoff:['kg/m2','edge_transfer'],
    demand:['kg/m2','interval'],evap:['kg/m2','interval'],
    snowDays:['day','step_end_occupancy'],wetFraction:['1','area_fraction']
};
const channels={
    atmosphere:['saturation'],
    dryness:['rain','demand','evap','film'],
    hydrology:['film','open','melt','runoff','wetFraction'],
    rhythm:['snow','snowDays','snowfall','melt','rain'],
    storms:['saturation','rain','snowfall']
};
function validate(bytes,checkpoint){
    assert.equal(hash(bytes),checkpoint.sha256,'wire identity');
    const p=JSON.parse(bytes.toString());
    assert.equal(p.version,version);
    assert.deepEqual(p.identity,checkpoint.identity);
    const id=p.identity;
    assert.equal(id.model,'pressure-fractions.v1');
    assert.equal(id.year,3);
    assert(['wall','seam'].includes(id.boundary));
    assert(Number.isInteger(id.seed)&&id.seed>=0&&id.seed<2**32);
    assert(Number.isFinite(id.tau)&&id.tau>=0&&Number.isInteger(id.steps)&&id.steps>0);
    for(const k of ['streams','terrain','source','flux','end','start']) assert.match(id[k],/^[a-f0-9]{64}$/);
    assert.deepEqual(p.schema,series);
    assert.equal(p.area,'total_cell');
    assert.equal(p.days,90);
    assert(Number.isFinite(id.dx)&&id.dx>0&&Number.isInteger(id.width)&&id.width>0&&Number.isInteger(id.height)&&id.height>0);
    const n=id.width*id.height;
    assert.equal(p.seasons.length,4);
    for(const [k,s] of p.seasons.entries()){
        assert.equal(s.index,k);
        assert.deepEqual(Object.keys(s.data).sort(),Object.keys(series).sort());
        for(const [key,values] of Object.entries(s.data)){
            assert.equal(values.length,n);
            const max=series[key][0]==='1'?1:key==='snowDays'?90:Infinity;
            for(const x of values) assert(x===null||(Number.isFinite(x)&&x>=0&&x<=max),key);
        }
    }
    return p;
}
function aggregate(p,ids){
    assert.equal(ids.length,new Set(ids).size);
    const n=p.identity.width*p.identity.height;
    assert(ids.every(i=>Number.isSafeInteger(i)&&i>=0&&i<n));
    const area=p.identity.dx**2;
    const out={cells:ids.length,seasons:[]};
    for(const s of p.seasons){
        const row={};
        for(const [field,values] of Object.entries(s.data)){
            let count=0,sum=0;
            for(const i of ids) if(values[i]!==null){count++;sum+=values[i];}
            row[field]={value:count?sum/count:null,validArea:count*area,
                status:!count?'missing':count<ids.length?'partial':'observed'};
        }
        out.seasons.push(row);
    }
    return out;
}
function inputs(a,key){
    const periods=a.seasons.map(s=>Object.fromEntries(channels[key].map(k=>[k,s[k]])));
    return {periods,score:null,reason:key==='storms'?'event cadence unmeasured':'no approved score transfer'};
}
module.exports={hash,validate,version,series,channels,aggregate,inputs};
