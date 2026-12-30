'use strict';
// A regional reading is a ratio of sums over one true spherical mask.
// Keep the observed absence of an onset separate from an undefined event severity.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const {close,sum}=require('./site_binding.cjs');
const {unit}=require('./route_metric.cjs');
const partition=require('./evidence/wind-addresses.json');
const sphere=require('./evidence/wind-series-owner.json');
const version='lab-wind-addresses-1';
const masks={rock:['reliefRegions','reliefRegionId','relief_'],climate:['climateBands','climateBandId','band_'],
    drainage:['riverBasins','riverBasinId','drain_'],sea:['seaRegions','seaRegionId','sea_']};
const count=v=>Number.isSafeInteger(v)&&v>=0;
const rate=(a,b)=>b>0?a/b:null;
function ratios(values,cells,j){
    assert(values.length===9&&values.every(x=>Number.isFinite(x)&&x>=0));
    const [rise,renewed,full,sharp,first,last,amount,peak,possible]=values;
    assert(renewed<=full+1e-10&&full<=rise+1e-10&&rise<=possible+1e-10&&sharp<=rise+1e-10);
    assert.equal(possible,720*cells);
    assert(peak<=cells&&first<=peak&&last<=peak&&amount>=peak&&amount<=1440*peak+1e-8);
    if(j>=2)assert([rise,renewed,full,first,last,amount,peak].every(count));
    const levels=[rise/possible,rate(renewed,full),rate(sharp,rise)];
    assert(levels.every(v=>v===null||unit(v)));
    return {levels,left:first,right:last,rise,renewed,full,sharp,amount,peak,possible};
}
function confidence(x,row){
    const [hours,outside,starts,full,renewed,local]=x;
    assert(x.length===6&&x.every(count));
    assert(hours===6*row.amount&&hours===outside+local&&local%6===0&&outside%6===0);
    assert(starts<=row.rise&&starts<=local/6&&full<=row.full&&full<=starts&&renewed<=row.renewed&&renewed<=full);
    return {hours,outside,starts,full,renewed,local};
}
function mask(w,g,load,src,k){
    const [field,id,prefix]=masks[k];
    const records=C.index(g[field],id);
    const chart=w.support.mesh;
    const loc=new Map();
    for(const [j,l] of chart[k].entries()){
        if(l<0)continue;
        if(!loc.has(l))loc.set(l,[]);
        loc.get(l).push(j);
    }
    const names=[...loc.keys()].sort((a,b)=>a-b);
    assert.deepEqual(src.ids,names,k);
    assert.equal(names.length,records.size,k);
    for(const values of Object.values(src))assert.equal(values.length,names.length);
    return new Map(names.map((v,j)=>{
        const id=prefix+v;
        assert(records.has(id),id);
        const addresses=loc.get(v);
        const area=addresses.length;
        assert.equal(src.cells[j],area);
        const land=addresses.filter(h=>chart.body[h]>=0).length;
        assert.equal(src.land[j],land);
        const annual=sum(addresses.map(h=>load[h]));
        close(annual,src.annual[j]);
        const off=src.outside[j];
        assert(count(off)&&off<=36*area);
        const values=src.sum[j];
        assert(values.length===4&&src.confidence[j].length===2);
        const signals=values.map((row,pos)=>ratios(row,area,pos));
        const trust=src.confidence[j].map((r,z)=>confidence(r,signals[z+2]));
        for(const [a,b] of [[3,2],[1,2],[1,0]]){
            assert(signals[a].amount<=signals[b].amount+1.e-7);
        }
        const seas=[...new Set(addresses.flatMap(h=>chart.sea[h]<0?[]:['sea_'+chart.sea[h]]))].sort();
        return [id,{id,cells:area,land,annual:annual/area,off,signals,trust,seas}];
    }));
}
function bind(x,p,ref){
    const {v,g,q}=x;
    const {w,t}=v;
    const matched=sphere.worlds.find(z=>z.i===q.i);
    assert.deepEqual(Object.keys(p.regions).sort(),Object.keys(masks).sort());
    for(const name of Object.keys(ref)){
        if(['sha','stats','overlap'].includes(name))continue;
        assert.deepEqual(p[name],ref[name],name);
    }
    for(const name of Object.keys(matched))if(name!=='stats')assert.deepEqual(p[name],matched[name],name);
    assert.equal(p.version,version);
    assert.equal(p.slots,sphere.year);
    assert.equal(p.width,sphere.width);
    assert.equal(p.hours,6);
    for(const k of ['axes','columns','limits'])assert.deepEqual(p[k],sphere[k]);
    for(const k of ['i','seed','mode','clock','origin','coordinates','context'])assert.equal(p[k],q[k],k);
    assert.equal(p.weather,q.sha);
    assert.equal(p.annual,q.wind);
    assert.equal(p.annualLaw,q.law);
    assert.equal(p.mask,C.rawHash(w.blob('water')));
    assert.equal(p.area,w.support.areaM2);
    assert.equal(p.stream,g.macroSeed);
    assert.equal(p.stream,w.streams.macroGeographySeed);
    assert.equal(Object.keys(w.streams).length,14);
    for(const k of ['W','streams'])assert.equal(p[k],w.src.certificate[k]);
    const a=Object.fromEntries(Object.keys(masks).map(k=>[k,mask(w,g,t.storm,p.regions[k],k)]));
    for(const band of g.climateBands){
        const {seas}=a.climate.get(band.climateBandId);
        assert(seas.every(id=>band.seaRegionIds.includes(id)));
        assert(band.seaRegionIds.every(id=>a.sea.has(id)));
    }
    for(let j=0;j<4;j++)for(const k of ['rise','amount','peak','possible','full','renewed','sharp','left','right']){
        const total=m=>sum([...a[m].values()].map(row=>row.signals[j][k]));
        close(total('climate'),total('rock'));
        close(total('rock'),total('sea')+total('drainage'));
    }
    return a;
}
function load(x){
    const raw=x.v.w.blob('wind-regions');
    const ref=partition.worlds.find(z=>z.i===x.q.i);
    assert.equal(C.rawHash(raw),ref.sha);
    return {ref,readings:bind(x,JSON.parse(raw),ref)};
}
module.exports={bind,load,ratios,confidence,version,masks};
