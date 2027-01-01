'use strict';
// Separate cause-specific intensities from comparisons between causes.
// Only the existing aggregate and the diagnostic snapshot compare risks.
const assert=require('node:assert/strict');
const S=require('./storm_owner.cjs');
const A=require('./navigation_owner.cjs');
const M=require('./route_metric.cjs');
const {changed}=require('./recovery_owner.cjs');
function project(context){
    const map=new Map();
    for(const [id,q] of context.wind.readings.rock){
        assert(q.id===id&&q.cells>0&&(q.land===0||q.land===q.cells));
        assert(M.unit(q.annual));
        map.set(id,Object.freeze({annual:q.annual,cells:q.cells,source:context.wind.ref.annual,
            mask:context.wind.ref.mask,law:context.wind.ref.annualLaw}));
    }
    return map;
}
function replace(text,a,b,body,contains){
    const i=text.indexOf(a),j=text.indexOf(b,i);
    assert(i>0&&j>i&&text.slice(i,j).includes(contains),a);
    return text.slice(0,i)+body+'\n        '+text.slice(j);
}
function independent(text){
    const items=[
        ['StormBreakRisk','storm','contrast'],
        ['VolcanicInstability','volcanic','cause'],
        ['FloodBreakRisk','flood','contrast'],
        ['DroughtBreakRisk','drought','contrast']
    ];
    for(const [index,[name,k,exponent]] of items.entries()){
        const next=items[index+1]?.[0]??'CatastrophePressure';
        const base=name.charAt(0).toLowerCase()+name.slice(1)+'Base';
        const start='const calibrated'+name+' = clamp01(';
        const end='const calibrated'+next+' = clamp01(';
        const line='applyThresholdContrast('+base+', CATASTROPHE_BURDEN_CONTRAST_POLICY.'+
            k+'Threshold, CATASTROPHE_BURDEN_CONTRAST_POLICY.'+exponent+'Exponent)';
        text=replace(text,start,end,start+line+');',k+'Specificity');
    }
    return text;
}
function patch(wind){
    const map=new Map(wind);
    const used={reads:0};
    const api=id=>{
        const q=map.get(id);
        assert(q&&M.unit(q.annual),'missing local mechanical load');
        used.reads++;
        return q;
    };
    function apply(file,text){
        if(file!=='phase2/pressure/index.js')return text;
        let s=independent(text);
        // Keep the volcanic activity and coherence components from the owner.
        // Elevation by itself, and the name of the source, supply no activity.
        s=replace(s,'const volcanicArcBonus = linkedVolcanicZones.some(',
            'const volcanicInstabilityBase = clamp01(',
            'const localLoad=hazardAt(reliefRegionId);\n        const stormBreakRiskBase=localLoad.annual;',
            'seaStormPressure * 0.24');
        s=changed(s,'const volcanicInstabilityBase = clamp01(',
            'const volcanicInstabilityBase = activityBias>0 ? clamp01(');
        s=changed(s,'+ volcanicArcBonus\n        );','):0;');
        s=changed(s,'volcanicZoneContinuity: roundValue(zoneContinuity),',
            'localLoad, volcanicZoneContinuity: roundValue(zoneContinuity),');
        s=changed(s,'stormSpecificity: signals.stormSpecificity || 0,',
            'localLoad: signals.localLoad, stormSpecificity: signals.stormSpecificity || 0,');
        return s;
    }
    return {name:'hazardAt',apply,api,used};
}
function prepare(source,more=[]){
    const context=S.load(source.bound);
    const owner=S.patch(source,context);
    const map=project(context);
    const risk=patch(map);
    const bundle=A.prepare(source,[owner,risk,...more]);
    return {...bundle,weather:{context,owner},hazard:{map,owner:risk}};
}
module.exports={patch,project,prepare,independent};
