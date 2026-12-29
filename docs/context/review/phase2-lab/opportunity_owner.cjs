'use strict';
// Reuse the unchanged five component and profile expressions. Supply measured spherical
// support rather than invoking a rectangular raster scan on unrelated seam neighbours.
const assert=require('node:assert/strict');
const {join}=require('node:path');
const fs=require('node:fs');
const {compileFunction}=require('node:vm');
const C=require('./carriers.cjs');
const file='macro/coastal-opportunity-analyzer.js';
const source=fs.readFileSync(join(__dirname,'../../../../js/worldgen',file),'utf8');
const env=C.owner(file,'roundFieldValue,clampUnitInterval,scoreMidrangeSupport,deriveDominantDriverIds,COASTAL_OPPORTUNITY_COMPONENT_WEIGHTS');
const {scoreBasinShelter}=C.owner(file,'scoreBasinShelter');
const {roundFieldValue:round}=env;
const {classifyShelfDepthZone}=C.owner('macro/hydrosphere-generator.js','classifyShelfDepthZone');
const blocks={};
function metric(x,k){
    if(!Number.isFinite(x)||x<0||x>1)throw new RangeError('missing or invalid '+k);
    return x;
}
function expression(id,first,after,fields,values){
    const from=source.indexOf('const '+first+' = ');
    const to=source.indexOf('const '+after+' = ',from);
    assert(from>0&&to>from&&source.lastIndexOf('const '+first+' = ')===from,first+' owner moved');
    const script=source.slice(from,to);
    const names=fields.split(' '),results=values.split(' ');
    const evaluate=compileFunction('"use strict";\n'+script+'\nreturn {'+results.join(',')+'};',
        [...Object.keys(env),...names],{filename:file+'#'+id});
    blocks[id]=C.hash({script,names,results});
    return function(input){
        const args=names.map(k=>k==='componentScores'?input[k]:metric(input[k],k));
        const result=evaluate(...Object.values(env),...args);
        for(const [k,v] of Object.entries(result)){
            if(k==='dominantDriverIds')assert(Array.isArray(v));
            else metric(v,k);
        }
        return result;
    };
}
const harbor=expression('harbor','shelterSupport','harborQualityClass',
    'basinShelter enclosureSupport edgeExposure meanShelfScore shallowShelfRatio navigabilitySupport hazardRoughness meanStormExposure meanCoastalDecayBurden',
    'shelterSupport approachSupport climateStability harborQualityScore');
const landing=expression('landing','approachDepthSupport','landingEaseClass',
    'shelfApproachBias shallowShelfRatio coastalSlopeRatio offshoreTransitionRatio edgeExposure enclosureScore navigabilitySupport hazardRoughness',
    'approachDepthSupport exposureWindowSupport maneuverSupport landingEaseScore');
const fishing=expression('fishing','thermalProductivitySupport','fishingPotentialClass',
    'meanTemperatureBias meanHumidityBias meanSeasonalityBias basinShelter enclosureScore adjacentLandEdgeRatio meanShelfScore shelfCellRatio shallowShelfRatio coastalSlopeRatio offshoreTransitionRatio navigabilitySupport hazardRoughness',
    'thermalProductivitySupport seasonalityMixSupport basinHabitatSupport shelfBiologySupport waterConditionSupport climateProductivitySupport coastalNutrientSupport fishingPotentialScore');
const defense=expression('defense','containmentSupport','shoreDefenseClass',
    'basinShelter enclosureScore edgeExposure shorelineComplexity meanShelfScore shallowShelfRatio coastalSlopeRatio navigabilitySupport hazardRoughness meanStormExposure meanCoastalDecayBurden',
    'containmentSupport approachFrictionSupport shorelinePersistenceSupport shoreDefenseScore');
const inland=expression('inland','hydrologyAnchorSupport','inlandLinkClass',
    'candidateCountSupport watershedCountSupport meanDischarge meanCandidateScore meanMouthAccumulation normalizedWatershedArea meanBasinContinuity meanHeadwaterScore meanContinentalCohesion meanInteriorPassability meanShelfScore',
    'hydrologyAnchorSupport riverMouthSupport watershedReachSupport interiorCohesionSupport coastalNodeProxySupport inlandLinkBase inlandLinkBonusScore');
const complete=expression('composite','dominantDriverIds','cellIndices','componentScores',
    'dominantDriverIds topDriverMean baseComposite coastalOpportunityScore exceptionalityScore');

function settings(row,transport,metres){
    const v=row.values;
    if(!['open_component','inland_component'].includes(row.waterType))throw new Error('unknown water type');
    const analog=row.waterType==='open_component'?'open_ocean':'inland_sea';
    const {mean,ratios}=row.shelf[String(metres/1000)];
    const [shallowShelfRatio,coastalSlopeRatio,offshoreTransitionRatio]=ratios;
    assert.equal(ratios.length,3);
    assert(Math.abs(ratios.reduce((a,b)=>a+b,0)-1)<1e-12);
    const bounded=ratios.map(x=>Math.min(x,1));
    return {...v,...transport,basinShelter:scoreBasinShelter(analog),enclosureSupport:v.enclosureScore,
        meanShelfScore:round(mean),shelfApproachBias:round(mean),shallowShelfRatio:round(bounded[0]),
        shelfCellRatio:round(bounded[0]),coastalSlopeRatio:round(bounded[1]),offshoreTransitionRatio:round(bounded[2])};
}

function profile(values,storm,wear){
    const v={...values,meanStormExposure:metric(storm,'wind'),meanCoastalDecayBurden:metric(wear,'decay')};
    const trace={...harbor(v),...landing(v),...fishing(v),...defense(v),...inland(v)};
    const componentScores={harborQuality:trace.harborQualityScore,landingEase:trace.landingEaseScore,
        fishingPotential:trace.fishingPotentialScore,shoreDefense:trace.shoreDefenseScore,inlandLink:trace.inlandLinkBonusScore};
    return {...trace,...complete({componentScores})};
}

function limits(values){
    const low=profile(values,1,1);
    const high=profile(values,0,0);
    for(const k of Object.keys(low))if(typeof low[k]==='number')assert(low[k]<=high[k],k);
    return {low,high};
}

module.exports={profile,settings,limits,blocks,metric,round,classifyShelfDepthZone,owner:C.hash(source)};
