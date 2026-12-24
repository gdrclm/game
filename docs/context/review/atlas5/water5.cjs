'use strict';
// A narrower observation than a gameplay water score. No substitution for missing measures.
const names=['waterReliabilityInverse','waterStress','droughtPressure','floodInstability'];
function check(ok,k){
    if(!ok)throw new RangeError('Invalid water source: '+k);
}
function range(x,lo=0,hi=1){
    return Number.isFinite(x)&&x>=lo&&x<=hi;
}
function close(a,b){
    return Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=1e-12*Math.max(1,Math.abs(a),Math.abs(b));
}
function inspect(v,row){
    check(v&&row&&v.id===row.riverBasinId&&/^drain_[0-9]+$/.test(v.id),'origin');
    const {cells:n,areaM2,stepSeconds:dt,steps,permanentLand,wetMean,flowSeconds:flow,bankSeconds:bank,
        dryCellSeconds:dry,localSeconds:local,reachableSeconds:reach,meanReachKm:km}=v;
    check(Number.isSafeInteger(n)&&n>0&&Number.isSafeInteger(steps)&&steps>0&&steps%4===0&&
        range(areaM2,1,Infinity)&&close(dt*steps,360*86400)&&dt>0&&Number.isFinite(dt),'units');
    for(const k of ['flowSeconds','bankSeconds','localSeconds','reachableSeconds','dryCellSeconds']){
        const ticks=v[k]/dt;
        check(range(v[k],0,n*360*86400+1e-7)&&close(ticks,Math.round(ticks)),k);
    }
    check(flow<=local&&bank<=local&&(local<=flow+bank||close(local,flow+bank))&&local<=reach&&reach<=dry,
        'access');
    check(reach===0?km===null:range(km,0,Infinity),'distance');
    check(close(v.footprintM2S,areaM2*dry/n)&&close(1-wetMean,dry/(n*360*86400)),'support');
    check([permanentLand,v.varyingLakeCells].every(x=>Number.isSafeInteger(x)&&range(x,0,n))&&
        permanentLand+v.varyingLakeCells<=n&&permanentLand<=dry/(360*86400)+1e-10,'permanent land');
    check(range(v.lakeVariation)&&range(wetMean)&&(v.lakeVariation>0)===(v.varyingLakeCells>0)&&
        v.lakeVariation<=4*wetMean*(1-wetMean)+1e-12&&v.lakeVariation<=v.varyingLakeCells/n+1e-12,'lake support');
    for(const k of ['exchangedKg','opportunityKg','exposedOpportunityKg','shortfallKg','exposedRainKg',
        'exposedThawKg','coldEndKg','outletKg','outletWarmKg','renewalWarmKg'])
        check(range(v[k],0,Infinity),k);
    check(v.outletWarmKg<=v.outletKg&&v.renewalWarmKg<=v.outletWarmKg,'renewal');
    check(v.exchangedKg<=v.opportunityKg&&v.exposedOpportunityKg<=v.opportunityKg&&
        v.shortfallKg<=v.exposedOpportunityKg,'liquid balance');
    const m=Math.max(0,v.exposedOpportunityKg-v.exposedRainKg-v.exposedThawKg);
    check(m<=v.shortfallKg+1e-12*v.exposedOpportunityKg,'source shortfall');
    check(permanentLand>0||v.exposedOpportunityKg+v.exposedRainKg+v.exposedThawKg===0,'exposure');
    check(['exorheic','endorheic','inland_sea'].includes(row.basinType)&&range(row.basinContinuity)&&
        Array.isArray(row.terminalSeaRegionIds)&&row.terminalSeaRegionIds.length===(row.basinType==='endorheic'?0:1),
        'drainage');
    check(Number.isSafeInteger(v.outlet)&&range(v.outlet,0,32767),'terminal cell');
}

function createMeasuredOwner(pressure){
    const P=pressure.HYDROLOGY_BURDEN_CONTRAST_POLICY;
    // Keep the published branch conditions, thresholds, exponents and output precision.
    return function measure(v,row){
        inspect(v,row);
        const t=row.basinType;
        const brittle=t.includes('endorheic')||row.basinContinuity<.45;
        const stable=t.includes('exorheic')&&row.terminalSeaRegionIds.length>0&&row.basinContinuity>.62;
        const loss=(x,n)=>n?1-x/n:null;
        const sources=[
            [loss(v.localSeconds,v.dryCellSeconds),P.reliabilityThreshold,
                brittle?P.brittleExponent:P.stableExponent],
            [loss(v.exchangedKg,v.opportunityKg),P.stressThreshold,
                brittle?P.brittleExponent:P.contrastExponent],
            [v.exposedOpportunityKg?v.shortfallKg/v.exposedOpportunityKg:null,P.droughtThreshold,
                brittle?P.brittleExponent:P.contrastExponent],
            [v.lakeVariation,P.floodThreshold,
                stable&&!t.includes('deltaic')?P.stableExponent:P.contrastExponent]];
        const raw={},observed={};
        for(const [j,[x,h,e]] of sources.entries()){
            check(x===null||range(x),names[j]);
            raw[names[j]]=x;
            observed[names[j]]=x===null?null:pressure.roundValue(pressure.applyThresholdContrast(x,h,e));
            check(x===null||range(observed[names[j]]),'response');
        }
        return {id:v.id,raw,observed};
    };
}
module.exports={names,createMeasuredOwner};
