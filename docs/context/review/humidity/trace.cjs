'use strict';
// Preload for the private procedural lab only. Observe actual reads before each
// accumulation. Keep full precision including the wind normalization and noise.
const vm = require('node:vm');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const zlib = require('node:zlib');
const compile = vm.compileFunction;
const file = path.resolve(process.argv[2], 'humidity.json.gz');
const pin = require('../procedural/results.json').pairs[Number(process.argv[3])].integrated;
assert.equal(path.basename(process.argv[2]),'causal-slip');
assert.equal(process.argv[4],'full');
let first, last, calls = 0;
function save(record) {
    assert.equal(record.macroSeed, pin.streams.macroGeographySeed);
    const raw = JSON.stringify(record);
    if (!first) first = raw;
    last = raw;
    calls++;
}
vm.compileFunction = (src,args,opt) => {
    if (!opt?.filename?.endsWith('/climate-envelope-generator.js')) return compile(src,args,opt);
    function inject(block,marker,statement) {
        const pos = src.indexOf('function '+block+'(');
        assert(pos >= 0);
        const here = src.indexOf(marker,pos);
        assert(here>pos && here<src.indexOf('\n    function ',pos+10),marker);
        src = src.slice(0,here)+statement+'\n'+src.slice(here);
    }
    const h=(...a)=>inject('materializeHumidityTransportFields',...a);
    const r=(...a)=>inject('materializeRainShadowEffect',...a);
    h('const localSourceValues',`const data = {macroSeed:normalizedInput.macroSeed,width,height,
        inputIds:hydrosphereSourceFieldIds,humiditySeed,source:[],wind:[],transport:[],
        samples:[],sampleValues:[],sampleWeights:[]};`);
    h('localSourceValues[index] = source;',`data.source.push([latitudeWarmth,oceanExposure,
        shelfExposure,marinePenetration,source]);`);
    h('weightedMoisture +=',`data.samples.push(sampleIndex);
        data.sampleValues.push(localSourceValues[sampleIndex]); data.sampleWeights.push(windFetchWeight);`);
    h('humidityValues[index] = humidity;',`data.wind.push([wind.x,wind.y,wind.magnitude]);
        data.transport.push([weightedMoisture,totalWeight,transportNoise,humidity,wetness]);`);
    h('return {\n            humidityTransportField', 'traces.set(humidityTransportField,data);');
    r('const sampleStepCount = 6;',`const data=traces.get(humidityTransportField);
        if(data) Object.assign(data,{rainShadowSeed,shadowInputs:sourceFieldIds,
            terrain:[],upwindSamples:[],shadow:[]});`);
    r('const highElevationBias', 'if(data)data.terrain.push([landMask,elevation,mountainStrength]);');
    r('weightedBarrier +=','if(data)data.upwindSamples.push(sampleIndex);');
    r('shadowValues[index] = shadow;',`if(data)data.shadow.push([localBarrier,upwindBarrier,
       (deterministicUnitNoise(rainShadowSeed,x,y,'shadow')-.5)*.015,shadow,orographicBoost,adjustedWetness]);`);
    r('const rainShadowEffect =', 'if(data)observe(data);');
    const run=compile(src,[...args,'traces','observe'],opt);
    return (...values)=>run(...values,new WeakMap(),save);
};
process.once('beforeExit',()=>{
    assert(calls>0);
    const dir=path.dirname(file);
    const read=tag=>JSON.parse(fs.readFileSync(path.join(dir,'i',pin.seed+'-'+tag+'.json')));
    const r=read('result'),e=read('evidence');
    for(const k of ['status','geography','strict','final','imported'])assert.deepEqual(r[k],pin[k]);
    assert.deepEqual(e,pin.evidence);
    const out=JSON.parse(last);
    const prior=JSON.parse(first);
    out.firstLand=prior.terrain.map(t=>Number(t[0]>.35));
    out.firstOcean=prior.source.map(t=>t[1]);
    out.firstWet=prior.shadow.map(t=>t[5]);
    const n=read('natural'), m=read('maps');
    out.calls=calls;
    out.seed=pin.seed;
    out.final=m.final.map(z=>Number(z>0));
    out.forms=m.mountains;
    out.thermal=n.fields.temperatureColdLoadField.values;
    assert.deepEqual(out.final,n.fields.climateStressField.landCellMaskValues);
    assert.deepEqual(out.transport.map(t=>t[3]),n.fields.humidityTransportField.values);
    assert.deepEqual(out.shadow.map(t=>t[5]),n.fields.wetnessField.values);
    fs.writeFileSync(path.join(dir,out.seed+'-humidity.json.gz'),
        zlib.gzipSync(JSON.stringify(out),{level:6}));
    console.log('matched L',pin.seed,calls);
});
