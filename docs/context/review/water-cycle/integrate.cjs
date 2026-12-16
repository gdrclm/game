'use strict';
// Dedicated Node process. Rebuild L, preserving its geometry pass, then install
// D only on the exact frozen final surface. No game module is edited on disk.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Module=require('node:module');
const assert=require('node:assert/strict');
const {hash}=require('../local-material/material.cjs');
const [root,data,out,idx]=process.argv.slice(2);
const i=Number(idx);
const pair=require('../procedural/results.json').pairs[i];
const w=pair.integrated, seed=w.seed;
const version='worldgen-v1-06a2l-water-d-causal-slip';
const input=path.resolve(root,'causal-slip'),folder=path.resolve(out,'causal-slip');
assert.notEqual(folder,input);
assert(!process.env.L_VOLATILITY);
const load=name=>JSON.parse(fs.readFileSync(name));
const payload=load(path.resolve(data,seed+'-fields.json'));
const log=load(path.resolve(data,seed+'.json'));
assert.deepEqual(log,require('./evidence/'+seed+'.json'),'unverified ledger');
assert.deepEqual(payload.info,log.info);
assert.equal(payload.signature,log.fields);
assert.equal(payload.info.final,w.final.signed);
assert.equal(payload.info.seed,seed);
assert.equal(payload.info.W,pair.slip.stock);
const pin=load(input+'/i/'+seed+'-natural.json');
assert.deepEqual(pin.axes,w.axes);
assert.deepEqual(pin.streams,w.streams);
assert.equal(hash(load(input+'/i/'+seed+'-maps.json').final),w.final.signed);
for(const name of ['wet','rh']){
    assert.equal(payload[name].length,32768);
    assert(payload[name].every(x=>Number.isFinite(x)&&x>=0&&x<=1));
    assert.equal(hash(Buffer.from(new Float64Array(payload[name]).buffer)),log.jsonFields[name]);
}
for(const sub of ['i','j'])fs.mkdirSync(path.join(folder,sub),{recursive:true});
for(const f of [seed+'-origin.npz','causal'+seed+'-stocks.json'])
    fs.copyFileSync(path.resolve(root,f),path.resolve(out,f));
for(const f of fs.readdirSync(input).filter(x=>x.startsWith(seed+'-')&&x.endsWith('.json')))
    fs.copyFileSync(path.join(input,f),path.join(folder,f));
const checks='/i/'+seed+'-checks.json';
fs.copyFileSync(input+checks,folder+checks);
const pre=folder+'/'+seed+'-pre.json';
assert.deepEqual(load(pre),pair.slip);
fs.writeFileSync(pre,JSON.stringify({...pair.slip,version}));
const passes=[];
function bind(z,wind,latitude){
    const sha=hash(z);
    passes.push(sha);
    if(sha===w.post.signed)return null;
    assert.equal(sha,w.final.signed,'stale terrain');
    for(const k of ['xValues','yValues','magnitudeValues'])
        assert.deepEqual(wind[k],pin.fields.prevailingWindField[k]);
    assert.deepEqual(latitude.values,pin.fields.latitudeBandBaselineField.values);
    return payload;
}
function once(src,key,to){
    assert.equal(src.split(key).length,2,key);
    return src.replace(key,()=>to);
}
const compile=vm.compileFunction;
vm.compileFunction=(src,args,opt)=>{
    if(!opt?.filename?.endsWith('/climate-envelope-generator.js'))return compile(src,args,opt);
    const start=src.indexOf('function createClimateEnvelopePipeline(');
    const pos=src.indexOf('const humidityFields = materializeHumidityTransportFields',start);
    const stop=src.indexOf('const stormCorridorField =',pos);
    assert(start>=0&&pos>start&&stop>pos);
    // Keep temperature generation; replace the two water owners, not their consumers.
    const block=src.slice(pos,stop);
    const m=block.indexOf('const temperatureColdLoadField');
    const r=block.indexOf('const rainShadowFields');
    assert(m>0 && r>m);
    const updated=once(block.slice(0,m),'const humidityFields =','humidityFields =')+
        once(block.slice(r),'const rainShadowFields =','rainShadowFields =');
    src=src.slice(0,pos)+`
    const cycleD=bindCycle(findInputField(input,'seaLevelAppliedElevationField').relativeElevationValues,
                            prevailingWindField,latitudeBandBaselineField);
    let humidityFields,rainShadowFields;
    `+block.slice(m,r)+`
    if(!cycleD){`+updated+`}else{
        const channel=(fieldId,values,meaning)=>({
            fieldType:'ScalarField',fieldId,stageId:'seasonalWaterLabD',modelId:'closed-water-v1',
            deterministic:true,sourceFieldIds:['seasonalWaterLabD'],worldBounds:normalizedInput.worldBounds,
            width:256,height:128,size:32768,range:[0,1],values:values.slice(),
            stats:buildScalarFieldStats(values),summary:{valueMeaning:meaning,ledger:cycleD.signature}
        });
        humidityFields={humidityTransportField:channel(HUMIDITY_TRANSPORT_FIELD_ID,cycleD.rh,'annual column saturation')};
        rainShadowFields={wetnessField:channel(WETNESS_FIELD_ID,cycleD.wet,'P/(P+potential exchange)'),
            rainShadowEffect:{effectId:RAIN_SHADOW_EFFECT_ID,modelId:'resolvedInColumnBalance',
            ledger:cycleD.signature,additionalPenalty:false}};
    }
    `+src.slice(stop);
    const run=compile(src,[...args,'bindCycle'],opt);
    return (...args)=>run(...args,bind);
};
process.argv=[process.execPath,require.resolve('../procedural/lab.cjs'),folder,String(i),'full'];
const file=process.argv[1];
const job=new Module(file,module);
job.filename=file;
job.paths=Module._nodeModulePaths(path.dirname(file));
job._compile(once(fs.readFileSync(file,'utf8'),'worldgen-v1-06a2l-','worldgen-v1-06a2l-water-d-'),file);
const get=tag=>load(folder+'/i/'+seed+'-'+tag+'.json');
const natural=get('natural'),result=get('result');
assert.equal(result.version,version);
assert.equal(passes[0],w.post.signed);
assert.equal(passes.at(-1),w.final.signed);
assert.deepEqual(natural.axes,pin.axes);
assert.deepEqual(natural.streams,pin.streams);
assert.deepEqual(natural.fields.wetnessField.values,payload.wet);
assert.deepEqual(natural.fields.humidityTransportField.values,payload.rh);
assert.deepEqual(natural.fields.temperatureColdLoadField,pin.fields.temperatureColdLoadField);
assert.deepEqual(natural.drainage.downstreamCellIndices,pin.drainage.downstreamCellIndices);
for(const k of ['regional','final','post'])assert.deepEqual(result[k],w[k]);
assert.deepEqual(get('maps'),load(input+'/i/'+seed+'-maps.json'));
fs.writeFileSync(folder+'/i/'+seed+'-passes.json',JSON.stringify(passes));
