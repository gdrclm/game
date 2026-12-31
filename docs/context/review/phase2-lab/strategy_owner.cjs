'use strict';
// Capture pre-filter candidates as well as actual outputs. Only the lab copy
// consumes the verified line to section relation in both directions.
const assert=require('node:assert/strict');
const {compileFunction}=require('node:vm');
const F=require('./strategy_context.cjs');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const macro='macro/strategic-region-synthesizer.js';
const source=F.source('strategic-region-synthesizer');
const version='lab-segment-strategy-1';
const families=['imperialCoreCandidates','tradeBeltCandidates','fragilePeripheryCandidates','disputedStrategicRegionCandidates'];
const api=C.owner(macro,'buildStrategicRegionCandidatesOutput,describeStrategicRegionDependencyAvailability');
const packaging=C.owner('macro/macro-geography-package-builder.js','buildStrategicRegionRecords');
const checks=C.owner('macro/macro-validation-and-rebalance.js',
    'buildValidationOutputs,describeMacroValidationDependencyAvailability,FAIL_THRESHOLD,buildValidationContext');
const threshold=checks.FAIL_THRESHOLD;
assert.equal(threshold,.30);

function once(text,from,to){
    assert.equal(text.split(from).length,2,from);
    return text.replace(from,to);
}
function revision(){
    const a=once(source,
        'const linkedChokepointIds = uniqueStrings(linkedArchipelagos.flatMap((macroZone) => macroZone.linkedChokepointIds || []));',
        'const linkedChokepointIds = uniqueStrings(corridorRow.sourceChokepointIds);');
    const b=once(a,
        'const routeIds = uniqueStrings(linkedArchipelagos.flatMap((macroZone) => macroZone.macroRouteIds || []));',
        'const routeIds = uniqueStrings(link.measuredRouteIds);');
    const c=once(b,
        'const corridorIds = uniqueStrings(linkedArchipelagos.flatMap((macroZone) => macroZone.macroCorridorIds || []));',
        'const corridorIds = uniqueStrings(link.measuredCorridorIds);');
    // Keep a role hint available to report completeness. A descriptive name has no physical weight.
    return once(c,"+ ((macroZone.roleSeedHints && macroZone.roleSeedHints.primaryRoleSeed === 'fragile_outpost_chain') ? 0.1 : 0)",'');
}
const corrected=revision();
const definition=C.hash([source,corrected]);
function inspect(text){
    const lo=text.indexOf('    function buildImperialCoreCandidates(');
    const hi=text.indexOf('    function getStrategicRegionSynthesizerDescriptor(',lo);
    assert(hi>lo&&lo>0);
    const body=text.slice(lo,hi);
    const required='normalizeString,normalizeInteger,normalizeNumber,clampUnitInterval,roundValue,uniqueStrings,computeMean,'+
        'getNestedValue,normalizeWorldBounds,isPlainObject,intersectsStringLists,findInputIntermediateOutput,averageUnit,'+
        'maxUnit,selectTopWeightIds,buildCohesionLookups,buildRouteContextLookups,buildCoastalLookups,buildChokepointLookups,'+
        'buildIsolationLookups,buildArchipelagoLookups,getLinkedRouteRowsForContinent,getLinkedCorridorRowsForRouteIds,'+
        'getArchipelagosLinkedToRoutesAndCorridors,getArchipelagosLinkedToPeriphery,uniqueRecordsById,createStrategicCandidate,'+
        'STRATEGIC_REGION_CANDIDATES_OUTPUT_ID,CANDIDATE_STAGE_ID,CANDIDATE_MODEL_ID,cloneValue,INTENTIONALLY_ABSENT,DEFAULT_WORLD_BOUNDS';
    const funcs=C.owner(macro,required);
    const script=compileFunction('"use strict";\n'+body+';return buildStrategicRegionCandidatesOutput;',
        Object.keys(funcs),{filename:macro+'#measured-section'});
    return (input,flags)=>{
        const records=[];
        const createStrategicCandidate=q=>{
            const v=funcs.createStrategicCandidate(q);
            records.push(v);
            return v;
        };
        const candidates=script(...Object.values({...funcs,createStrategicCandidate}))(input,flags);
        return {candidates,records};
    };
}
const initial=inspect(source),revised=inspect(corrected);
const list=a=>families.flatMap(k=>a[k]);
const links=require('./strategy_links.cjs');
function run(input,mode='corrected'){
    assert(['original','corrected'].includes(mode));
    const sorted=links.canonical(input);
    return inspectRun(mode==='original'?sorted:links.direct(sorted),mode);
}
// Test-only path. Hold every other owner and incidence fixed. This is not a
// new closure measurement or a packet eligible for intake.
function withhold(input,choke,route){
    const args=links.direct(links.canonical(input));
    const t=args.intermediateOutputs.chokepointRecords.recordLinks.find(v=>v.chokepointId===choke);
    assert(t.measuredRouteIds.includes(route));
    t.measuredRouteIds=t.measuredRouteIds.filter(k=>k!==route);
    if(!t.measuredRouteIds.length)t.measuredCorridorIds=[];
    return inspectRun(args,'corrected');
}
function inspectRun(args,mode){
    const flags=api.describeStrategicRegionDependencyAvailability(args);
    assert(Object.values(flags).every(f=>f.ready&&f.dependencies.every(k=>k.available)));
    const {candidates,records}=(mode==='original'?initial:revised)(args,flags);
    if(mode==='original')assert.deepEqual(api.buildStrategicRegionCandidatesOutput(args,flags),candidates);
    assert.equal(candidates.sourceOutputIds.length,12);
    const outputs={...args.intermediateOutputs,strategicRegionCandidates:candidates};
    const request={worldBounds:args.worldBounds,intermediateOutputs:outputs};
    const available=checks.describeMacroValidationDependencyAvailability(request);
    assert(Object.values(available.groups).flat().every(r=>r.available));
    const result=checks.buildValidationOutputs(request,available);
    const selected=list(candidates);
    assert.equal(candidates.summary.totalCandidateCount,selected.length);
    const all=C.index(records,'strategicCandidateId');
    const drafts=selected.map(t=>{
        assert.deepEqual(t,all.get(t.strategicCandidateId));
        const v=t.recordDraftHints;
        assert.equal(v.type,t.type);
        assert.deepEqual(v.valueMix,t.valueMix);
        assert.equal(v.stabilityScore,t.stabilityScore);
        assert.equal(v.expansionPressure,t.expansionPressure);
        assert([t.candidateScore,t.expansionPressure,t.stabilityScore,...Object.values(t.valueMix)].every(M.unit));
        return v;
    });
    // Preserve a measured zero. The optional draft fallback uses truthiness in the old path.
    const pack=packaging.buildStrategicRegionRecords({records:{strategicRegions:drafts}});
    assert.deepEqual(pack,drafts);
    C.index(pack,'regionId');
    return {selected,records,candidates,pack,outputs,result};
}
module.exports={run,withhold,source,definition,version,families,threshold,checks,api,packaging,list};
