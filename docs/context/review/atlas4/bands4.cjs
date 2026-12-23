'use strict';
// Exact owner functions. An unresolved storm regime is evaluated under both outcomes.
const {compileFunction}=require('node:vm');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const assert=require('node:assert/strict');
const {hash}=require('./core.cjs');
const file=resolve(__dirname,'../../../../js/worldgen/macro/climate-envelope-generator.js');
const src=readFileSync(file,'utf8');
const first=src.indexOf('function getTemperatureBucket(');
const end=src.indexOf('function createFallbackClimateBandRecord(',first);
assert(first>0&&end>first&&first===src.lastIndexOf('function getTemperatureBucket('));
const fragment=src.slice(first,end);
const f=compileFunction(fragment+'\nreturn {getTemperatureBucket,getHumidityBucket,getSeasonalityRegime,deriveBandType};',[],{filename:file})();
const get=(t,h,s,sea,repetition)=>{
    for(const v of [t,h,s])assert(Number.isFinite(v)&&v>=0&&v<=1);
    assert(typeof sea==='boolean');
    assert(repetition===null||(Number.isFinite(repetition)&&repetition>=0&&repetition<=1));
    const temperatureBucket=f.getTemperatureBucket(t);
    const humidityBucket=f.getHumidityBucket(h);
    const cases=Array.from(new Set((repetition===null?[0,1]:[repetition]).map(
        r=>f.getSeasonalityRegime(s,r))));
    const types=[];
    for(const seasonalityRegime of cases){
        // Connected ocean is a binary mask. Even unknown shelf cannot change
        // the 0.56 name test for a fully submerged or non-oceanic footprint.
        const type=(stormRegime,maritimeModeration)=>f.deriveBandType({
            temperatureBucket,humidityBucket,seasonalityRegime,
            stormRegime,maritimeModeration,humidityBias:h});
        for (const storm of ['unresolved','storm']){
            const band=type(storm,sea ? .82 : 0);
            assert.equal(band,type(storm,sea ? 1 : .224));
            if(!types.includes(band))types.push(band);
        }
    }
    return {temperatureBucket,humidityBucket,cases,types};
};
if(require.main===module){
    const data=JSON.parse(readFileSync(0,'utf8'));
    const descriptors=[],ordinals=new Map(),index=[];
    for (const row of data){
        const d=get(...row),key=JSON.stringify(d);
        if(!ordinals.has(key)){
            ordinals.set(key,descriptors.length);
            descriptors.push(d);
        }
        index.push(ordinals.get(key));
    }
    process.stdout.write(JSON.stringify({source:hash(fragment),index,descriptors}));
}
module.exports={get,source:hash(fragment)};
