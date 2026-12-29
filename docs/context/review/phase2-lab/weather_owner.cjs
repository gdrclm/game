'use strict';
// Private lab copy of each actual phase owner. No registration or mutation of the running game.
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const {compileFunction}=require('node:vm');
const C=require('./carriers.cjs');
const {metric}=require('./opportunity_owner.cjs');
const climate='macro/climate-envelope-generator.js';
const cl=C.owner(climate,'clampUnitInterval,roundFieldValue,deterministicUnitNoise,deriveSubSeed,buildNamespace,getBiomeEnvelopeStressBias');
const hyd=C.owner('macro/hydrosphere-generator.js','PIPELINE_STEP_ID,deriveSubSeed,buildNamespace,buildSeaNavigabilitySignals,deterministicUnitNoise,roundFieldValue');
const {classifyBiomeEnvelope}=C.owner('macro/biome-envelope-helper.js','classifyBiomeEnvelope');
const {buildSeaRegionRecords}=C.owner('macro/macro-geography-package-builder.js','buildSeaRegionRecords');
const source=fs.readFileSync(join(__dirname,'../../../../js/worldgen',climate),'utf8');
const digest={climate:C.hash(source)};
const N=32768;
function slice(name,first,end,keys,output){
    const from=source.indexOf('const '+first+' = ');
    const to=source.indexOf(end,from);
    assert(from>0&&to>from&&source.lastIndexOf('const '+first+' = ')===from,'owner moved '+name);
    const script=source.slice(from,to);
    const fields=keys.split(' ');
    const evaluate=compileFunction('"use strict";\n'+script+'\nreturn {'+output.split(' ').join(',')+'};',
        [...Object.keys(cl),...fields],{filename:climate+'#'+name});
    digest[name]=C.hash({script,fields,output});
    return function(input){
        const args=fields.map(k=>{assert(Object.hasOwn(input,k),k);return input[k];});
        return evaluate(...Object.values(cl),...args);
    };
}
const wear=slice('bank','coastalExposure','values[index] = burden;',
    'x y decaySeed maritimeContextAvailable elevation oceanExposure shelfExposure marinePenetration shorelineAdjacency stormPressure wetness coldLoad',
    'coastalExposure lowlandSusceptibility saltLoad wetWear freezeThaw seedNudge burden');
const thermal=slice('stress','drynessStress','values[index] = roundedClimateStress;',
    'x y biomeEnvelopeClassification worldBounds temperatureBias wetnessBias coldLoad stormStress coastalDecayStress seasonalityBias predictabilityBias',
    'drynessStress heatStress seasonalityStress biomeEnvelopeStress roundedClimateStress');
function control(land,macroSeed){
    const decaySeed=cl.deriveSubSeed(macroSeed,cl.buildNamespace('stormDecaySeasonality'));
    const worldBounds={width:256,height:128};
    const classificationIndices=Array(N).fill(-1),classificationLegend=[];
    const biomeEnvelopeClassification={...worldBounds,classificationIndices,classificationLegend};
    const classes=new Map();
    const local=land.map(([id,n,u,elevation,temperature,wetness,seasonality,predictability])=>{
        assert(Number.isSafeInteger(id)&&id>=0&&id<N&&classificationIndices[id]===-1);
        assert(Number.isSafeInteger(n)&&Number.isSafeInteger(u)&&n>=u&&u>=0&&n<=4);
        for(const v of [elevation,temperature,wetness,seasonality,predictability])metric(v,'climate');
        assert(elevation>=.5);
        const envelopeType=classifyBiomeEnvelope({temperature,wetness,seasonality,elevation});
        if(!classes.has(envelopeType)){
            const classIndex=classes.size;
            classes.set(envelopeType,classIndex);
            classificationLegend.push({classIndex,envelopeType});
        }
        classificationIndices[id]=classes.get(envelopeType);
        const shorelineAdjacency=(n/4)*.72+((u+(n-u)*.5)/4)*.28;
        return {id,x:id%256,y:Math.floor(id/256),decaySeed,elevation,wetness,shorelineAdjacency,coldLoad:1-temperature,
            temperatureBias:temperature,wetnessBias:wetness,seasonalityBias:seasonality,predictabilityBias:predictability,
            maritimeContextAvailable:n>0,oceanExposure:0,shelfExposure:0,marinePenetration:0};
    });
    function climateFields(storm,perturb=false,omitMaritime=false){
        const decay=Array(N).fill(null),stress=Array(N).fill(null);
        let atCoast=0,nudge=0,total=0;
        for(const v of local){
            const stormPressure=metric(storm[v.id],'storm');
            const w=wear({...v,stormPressure});
            assert(v.shorelineAdjacency>0||w.burden===0);
            const t=thermal({...v,stormStress:omitMaritime?0:stormPressure,coastalDecayStress:omitMaritime?0:w.burden,
                biomeEnvelopeClassification,worldBounds});
            assert(t.biomeEnvelopeStress!==.35&&t.biomeEnvelopeStress>0,'unresolved climate class');
            decay[v.id]=metric(w.burden,'decay');
            stress[v.id]=metric(t.roundedClimateStress,'stress');
            if(perturb&&v.maritimeContextAvailable){
                const comparison=wear({...v,stormPressure,maritimeContextAvailable:false});
                nudge+=Math.abs(comparison.burden-w.burden);
                atCoast++;
            }
            total+=w.burden;
        }
        return {decay,stress,nudge:atCoast?nudge/atCoast:null,total};
    }
    return {climateFields,biomeEnvelopeClassification};
}
function hazard(body,macroSeed,sample=2){
    const {anchor,cells,boundary,open,compactness,enclosure,samples}=body;
    const stage=hyd.deriveSubSeed(macroSeed,hyd.buildNamespace(hyd.PIPELINE_STEP_ID,'seaNavigability'));
    const sid=hyd.buildNamespace(hyd.PIPELINE_STEP_ID,'seaRegions','seaRegion'+anchor);
    const seed=hyd.deriveSubSeed(stage,hyd.buildNamespace(sid,'navigability'));
    const residual=hyd.deterministicUnitNoise(seed,anchor+1+cells)*.06;
    const shorelineComplexity=hyd.roundFieldValue(boundary/(4*Math.sqrt(cells)));
    const elongationRatio=hyd.roundFieldValue(samples[sample]);
    const q={geometryMetrics:{compactness,shorelineComplexity,elongationRatio},
        classificationSignals:{enclosureScore:enclosure,edgeExposureRatio:0},
        seaRegionFlags:{isEdgeConnected:false,isFullyEnclosed:!open},
        cellCount:cells,basinType:open?'open_ocean':'inland_sea',normalizedArea:cells/N};
    const rough=hyd.buildSeaNavigabilitySignals(q,seed,anchor).hazardRoughness;
    const terms={shore:.34*Math.min(shorelineComplexity/2,1),rim:.22*enclosure,
        long:.1*Math.min((elongationRatio-1)/4,1),enclosed:open?0:.08};
    const real=Object.values(terms).reduce((a,b)=>a+b,0);
    assert.equal(rough,hyd.roundFieldValue(real+residual));
    return {seed,terms,residual,rough,real};
}
function recordSea(taggedSeaRegionClusters,storm){
    return buildSeaRegionRecords({intermediateOutputs:{seaNavigabilityTagging:{taggedSeaRegionClusters}},
        climateEnvelope:{outputs:{fields:{stormCorridorField:{values:storm}}}}});
}
module.exports={control,hazard,recordSea,digest,N};
