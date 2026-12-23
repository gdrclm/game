'use strict';
// A separate laboratory owner. No simulation, name inference, admission rule or defaulted field.
// The host supplies the exact Phase 2 contrast policies. No hooks are installed in production.
const unit=x=>{
    if(!Number.isFinite(x)||x<0||x>1)throw new RangeError('Observed value outside [0,1]');
    return x;
};
function cyclic(series) {
    if(!Array.isArray(series)||series.length!==12)
        throw new TypeError('Expected three complete years of observations');
    const years=[];
    for(let i=0;i<3;i++){
        const raw=Array.from(series.slice(i*4,i*4+4));
        if(!raw.every(v=>Number.isFinite(v)&&v>=0))throw new RangeError('Unknown precipitation');
        const total=raw.reduce((x,v)=>x+v,0);
        if(!Number.isFinite(total))throw new RangeError('Invalid annual precipitation');
        if(!total){
            years.push({total,share:null,concentration:null});
            continue;
        }
        const share=raw.map(x=>x/total);
        // Twice the TV distance to uniform, divided by its maximum 2*(1 - 1/4).
        const concentration=Math.min(1,share.reduce((x,v)=>x+Math.abs(v-.25),0)/1.5);
        years.push({total,share,concentration:unit(concentration)});
    }
    const overlap=years.slice(1).map((b,j)=>{
        const a=years[j];
        if(!a.total||!b.total)return null;
        return unit(Math.min(1,b.share.reduce((v,k,i)=>v+Math.min(k,a.share[i]),0)));
    });
    const coherent=overlap[1]===null ? 0 :
        overlap[1]*Math.min(years[1].concentration,years[2].concentration);
    return {years,overlap,coherent:unit(coherent),present:overlap[1]!==null};
}

function createObservedOwner(pressure,rhythm){
    const c=pressure.CLIMATE_BURDEN_CONTRAST_POLICY;
    const r=rhythm.SEASONALITY_TIMING_POLICY;
    function support(row){
        if(!Array.isArray(row.seaRegionIds)||new Set(row.seaRegionIds).size!==row.seaRegionIds.length||
            !row.seaRegionIds.every(v=>typeof v==='string'&&v.trim()))
            throw new RangeError('Invalid marine support');
        return row.seaRegionIds.length;
    }
    function burden(row){
        const {applyThresholdContrast:response,applyContrastCurve:curve,roundValue:round,clamp01:clip}=pressure;
        const t=unit(row.temperatureBias), h=unit(row.humidityBias), count=support(row);
        const cold=response(clip((c.coldPivot-t)/c.coldPivot),.08,c.contrastExponent);
        const heat=response(clip((t-c.heatPivot)/(1-c.heatPivot)),.08,c.contrastExponent);
        const humidity=response(clip((h-c.humidityPivot)/(1-c.humidityPivot)),.12,c.contrastExponent);
        const dryness=curve(clip((1-h)*.72),c.contrastExponent,.5);
        const exposure=curve(clip(Math.max(cold,heat)*.56+humidity*.16+dryness*.2+(count ? .08 : 0)),
            c.exposureExponent,.48);
        return {coldSignal:round(cold),heatSignal:round(heat),humiditySignal:round(humidity),
            drynessSignal:round(dryness),climateExposureSignal:round(exposure)};
    }
    function cycle(row,humidityCycleSupport) {
        const {applyThresholdContrast:response,roundValue:round,clamp01:clip}=rhythm;
        const s=unit(row.seasonalityBias),t=unit(row.temperatureBias),n=support(row);
        const thermal=clip(Math.abs(t-.5)*1.3);
        const continentality=n?Math.max(0,.3-n*.08):.24;
        const maritime=n ? .06 : 0;
        const seasonal=clip(s*.52+thermal*.16+continentality*.14-maritime);
        const annual=clip(s*.38+thermal*.28+continentality*.18-maritime*.5);
        const clarity=clip(s*.36+unit(humidityCycleSupport)*.18+continentality*.1+maritime);
        const strength=clip(seasonal*.46+annual*.34+clarity*.2);
        const weak=response(clip(1-strength),r.weakCycleThreshold,r.weakCycleExponent);
        const strong=response(strength,r.strongCycleStart,r.strongCycleExponent);
        const read=response(annual,r.annualSwingReadabilityThreshold,r.strongCycleExponent);
        const seasonalityStrength=clip(response(seasonal,r.seasonalityThreshold,r.seasonalityExponent)*
            (1-weak*.36)+strong*.16);
        const annualSwingStrength=clip(response(annual,r.annualSwingThreshold,r.annualSwingExponent)*
            (1-weak*.28)+strong*.18+read*.12);
        const environmentalCycleClarity=clip(response(clarity,r.cycleClarityThreshold,r.clarityExponent)*
            (1-weak*.22)+strong*.12);
        return {seasonalityStrength:round(seasonalityStrength),annualSwingStrength:round(annualSwingStrength),
                environmentalCycleClarity:round(environmentalCycleClarity)};
    }
    // Preserve the earlier continuous moisture proxy only in the single-factor contrast.
    function ablateTiming(row){
        return cycle(row,rhythm.clamp01(1-Math.abs(unit(row.humidityBias)-.5)*1.1));
    }
    function timing(row,series){
        return cycle(row,cyclic(series).coherent);
    }
    return Object.freeze({burden,timing,ablateTiming});
}
module.exports={cyclic,createObservedOwner};
