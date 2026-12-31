'use strict';
const assert=require('node:assert/strict');
const {isDeepStrictEqual:same}=require('node:util');
const C=require('./carriers.cjs');
const S=require('./strategy_owner.cjs');
const F=require('./strategy_context.cjs');
const {sets}=require('./strategy_links.cjs');
const B=require('./strategy_binding.cjs');
const address=r=>r.strategicCandidateId;
const areas=u=>u.archipelagoMacroZones.macroZones;
const included=(t,r)=>t.selected.some(v=>address(v)===address(r));
const count=t=>S.families.map(k=>t.candidates[k].length);
const cut=(a,b)=>a.filter(k=>!b.includes(k));
function delta(a,b){
    assert.equal(a.records.length,b.records.length);
    return a.records.flatMap((r,j)=>{
        const v=b.records[j];
        assert.equal(address(r),address(v));
        if(same(v,r))return [];
        const fields=Object.keys(v).filter(k=>!same(r[k],v[k]));
        return [{id:address(r),fields,score:[r.candidateScore,v.candidateScore],selected:[included(a,r),included(b,v)]}];
    });
}
function changes(a,b){
    const summary={};
    for(const [name,channel,attribute] of [['sections','candidate_disputed_region','Route'],
        ['corridors','candidate_disputed_region','Corridor'],['trade','candidate_trade_belt','Chokepoint']]){
        const rows=[];
        const field='source'+attribute+'Ids';
        a.records.forEach((v,j)=>{
            if(!address(v).startsWith(channel))return;
            const y=b.records[j],l=v[field],r=y[field];
            rows.push({target:address(v),before:l.length,after:r.length,stale:cut(l,r),missing:cut(r,l)});
        });
        const total=f=>rows.reduce((n,t)=>n+f(t),0);
        summary[name]={former:total(t=>t.before),confirmed:total(t=>t.after),stale:total(t=>t.stale.length),
            missing:total(t=>t.missing.length),rows};
    }
    return summary;
}
function withhold(input,t){
    const removed=[];
    for(const w of input.evidence)for(const route of w.ids){
        const r=S.withhold(input,w.choke,route);
        const change=delta(t,r);
        assert.equal(change.length,1);
        const id=change[0].id;
        assert(id.startsWith('candidate_disputed_region_'));
        const before=t.records.find(v=>address(v)===id),after=r.records.find(v=>address(v)===id);
        assert.deepEqual(before.sourceChokepointIds,[w.choke]);
        assert.deepEqual(before.sourceRouteIds,w.ids);
        assert.deepEqual(after.sourceRouteIds,w.ids.filter(v=>v!==route));
        assert.deepEqual(after.sourceCorridorIds,w.ids.length>1?[w.corridor]:[]);
        assert.equal(before.candidateScore,after.candidateScore);
        assert.equal(before.stabilityScore,after.stabilityScore);
        const expected=Math.round((.66*t.outputs.chokepointRecords.chokepoints.find(
            v=>v.chokepointId===w.choke).tradeDependency+.34*Math.min(1,after.sourceRouteIds.length/3))*10000)/10000;
        assert.equal(after.valueMix.routes,expected);
        if(w.ids.length<=3)assert(before.expansionPressure>after.expansionPressure);
        else assert.equal(before.expansionPressure,after.expansionPressure);
        removed.push({choke:w.choke,route,id,links:w.ids.length,signal:[before.valueMix.routes,after.valueMix.routes],
            pressure:[before.expansionPressure,after.expansionPressure],selected:change[0].selected});
    }
    return removed;
}
function weight(input,body){
    const copy=structuredClone(input);
    const u=copy.intermediateOutputs;
    for(const b of body){
        const change=(group,key,prior,area)=>{
            const q=u[group].continentSummaries.find(z=>z.continentId==='body_'+b.body);
            assert.equal(q[key],prior);
            q[key]=Math.round(area*10000)/10000;
        };
        for(const z of ['continentalCohesionSummaries','corePotentialAnalysis'])
            change(z,'meanCorePotential',b.core,b.coreByArea);
        for(const z of ['continentalCohesionSummaries','fracturedPeripheryAnalysis'])
            change(z,'meanFracturedPeriphery',b.periphery,b.peripheryByArea);
    }
    const a=S.run(input),b=S.run(copy);
    const changed=delta(a,b);
    assert(changed.every(r=>r.id.startsWith('candidate_imperial_core')));
    const order=t=>t.candidates.imperialCoreCandidates.map(r=>r.sourceContinentIds[0]);
    return {changed,first:order(a),byArea:order(b),scores:b.result.predicateEvidence.rawScores};
}
function rename(input,t){
    const next=structuredClone(input);
    for(const v of areas(next.intermediateOutputs)){
        v.roleSeedHints.primaryRoleSeed='fragile_outpost_chain';
        v.roleProfile='alternate presentation';
        v.morphologyType='uninterpreted';
    }
    const b=S.run(next);
    assert.deepEqual(b.records,t.records);
    assert.deepEqual(b.selected,t.selected);
    assert.deepEqual(b.result.predicateEvidence,t.result.predicateEvidence);
    const test=structuredClone(input),island=areas(test.intermediateOutputs)[0];
    // Synthetic threshold control. Neither state is a model observation.
    Object.assign(island,{fragility:.55,collapseSusceptibility:.55,connectiveValue:.44});
    const trial=(name,mode)=>{
        island.roleSeedHints.primaryRoleSeed=name;
        const u=S.run(test,mode);
        const q=u.records.find(t=>address(t).startsWith('candidate_fragile_archipelago')&&t.sourceArchipelagoIds.includes(island.archipelagoId));
        return [q.candidateScore,included(u,q)];
    };
    const obs=mode=>['neutral_label','fragile_outpost_chain'].map(q=>trial(q,mode));
    const historical=obs('original'),corrected=obs('corrected');
    assert.deepEqual(historical,[[.4968,false],[.5968,true]]);
    assert.deepEqual(corrected,[historical[0],historical[0]]);
    return {same:areas(next.intermediateOutputs).length,fixture:{historical,corrected}};
}
function reorder(input,t){
    const copy=structuredClone(input);
    copy.evidence.reverse();
    let n=1;
    for(const [group,fields] of Object.entries(sets))for(const field of Object.keys(fields)){
        copy.intermediateOutputs[group][field].reverse();
        ++n;
    }
    const b=S.run(copy);
    assert.deepEqual(b,t);
    return n;
}
module.exports={changes,delta,count,address,withhold,weight,rename,reorder,areas};
