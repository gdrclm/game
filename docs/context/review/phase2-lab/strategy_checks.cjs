'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const S=require('./strategy_owner.cjs');
const B=require('./strategy_binding.cjs');
const H=require('./strategy_support.cjs');
const K=require('./strategy_controls.cjs');
function negatives(bound,gate){
    const labels=[];
    const fail=(k,f)=>{
        assert.throws(f,assert.AssertionError,k);
        labels.push(k);
    };
    const alt=(k,f)=>fail(k,()=>{
        const x=structuredClone(bound.input);
        f(x.intermediateOutputs,x.evidence[0]);
        S.run(x);
    });
    const first=u=>u.macroCorridors.macroCorridors[0];
    alt('invented incidence',(u,w)=>w.ids.push('unknown'));
    alt('missing route',(u,w)=>w.ids.pop());
    alt('no service',(u,w)=>u.macroRoutes.candidateRoutes.find(q=>q.routeId===w.ids[0]).serviceSteps=0);
    alt('zero response',(u,w)=>w.zero.push(w.ids[0]));
    alt('broken edge',u=>first(u).corridorEdgeIds=[]);
    alt('passage billed twice',u=>u.macroCorridors.macroCorridors.push(first(u)));
    alt('wrong sea',u=>first(u).sourceSeaRegionIds=['elsewhere']);
    alt('missing choke',u=>u.chokepointRecords.recordLinks.pop());
    alt('missing port',u=>first(u).sourceCoastalNodeIds=[]);
    alt('wrong price',u=>first(u).meanEdgeRouteCost+=.001);
    alt('unrelated islands',(u,w)=>w.owners.push('unknown'));
    const {g,proof}=bound;
    for(const [k,f] of [
        ['foreign region',p=>p.ledger[0].regionId='unknown'],
        ['missing line',p=>p.incidence[0].ids.pop()],
        ['swapped receipt',p=>p.edge=p.input],
        ['wrong water',p=>p.W=null],
        ['wrong stream',p=>p.streams=null],
        ['downgrade',p=>p.version='unknown'],
        ['copied judgement',p=>p.predicates.rawScores.chokeValue=.3],
        ['missing body',p=>p.ledger.find(k=>k.Continent.length).Continent.pop()]
    ])fail(k,()=>{const p=structuredClone(proof);f(p);gate(g,p);});
    const from=g.archipelagoRegions.find(q=>q.strategicRegionIds.length);
    assert(from);
    const bad={...g,archipelagoRegions:g.archipelagoRegions.map(q=>q===from?{...q,strategicRegionIds:[]}:q)};
    fail('missing reverse region',()=>gate(bad,proof));
    fail('self signed',()=>gate(bad,{...proof,packet:C.hash(bad)}));
    const falseRegion={...g,strategicRegions:g.strategicRegions.slice(1)};
    fail('omitted strategy',()=>gate(falseRegion,proof));
    fail('accepted by decree',()=>gate({...g,validationReport:{isValid:true}},proof));
    const noSupport={...g,validationReport:undefined};
    const noRecords={...g,strategicRegions:undefined};
    for(const packet of [noSupport,noRecords])assert(!bound.x.p.validatePhase2MacroGeographyPackageIntake({macroGeographyPackage:packet}).isValid);
    return labels;
}
function test(out,i){
    const x=H.load(out,i);
    const b=B.assemble(x);
    const {g,input,t,proof,header}=b,u=input.intermediateOutputs;
    assert.equal(x.p.getPhase2RequiredMacroRootRecordKeys().length,13);
    const gate=B.gate(b);
    const strict=gate(g,proof);
    const prev=S.run(input,'original');
    const changed=K.delta(prev,t);
    const withhold=K.withhold(input,t);
    const labels=K.rename(input,t);
    const order=K.reorder(input,t);
    const area=K.weight(input,x.continental.diagnosis);
    const comparisons=K.changes(prev,t);
    const shore=u.exceptionalCoastalNodes;
    const bank={physical:g.coastalOpportunityMap.length,active:u.coastalAccessTopology.ports.length,
        exceptional:shore.exceptionalCoastalNodes.map(v=>v.coastalNodeId),fallback:shore.fallbackSelectionApplied};
    const reverse=g.archipelagoRegions.filter(q=>q.strategicRegionIds.length)
        .map(q=>({islands:q.archipelagoId,related:q.strategicRegionIds}));
    const fragile=t.records.filter(v=>v.type==='fragile_periphery_candidate');
    const fragility={clusters:fragile.length,withoutGroup:fragile.filter(v=>!v.sourceArchipelagoIds.length).length,
        high:Math.max(...fragile.map(v=>v.candidateScore)),groupHigh:Math.max(...K.areas(u).map(v=>
            (v.fragility+v.collapseSusceptibility+1-v.connectiveValue)/3))};
    const rejected=negatives(b,gate);
    // Compare fresh extraction including collection order. A lost zero or changed key must fail.
    const replay=B.assemble(x);
    assert.deepEqual(replay.proof,proof);
    assert.deepEqual(replay.g,g);
    const sha=C.hash(proof);
    const record={i,header,sha,strict,bank,predicates:proof.predicates,prior:prev.result.predicateEvidence,
        warnings:g.validationReport.rebalanceActions,records:t.records.length,selected:K.count(t),ledger:proof.ledger,
        reverse,comparisons,changed,fragility,area,order,labels,withhold,rejected};
    console.error(i,sha,t.records.length,K.count(t),comparisons.sections.stale,bank.active,withhold.length);
    fs.writeFileSync(join(out,header.seed+'-strategy.json'),JSON.stringify({proof,records:t.records}));
    return record;
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify((args.length?args.map(Number):[5,6,10,11]).map(k=>test(out,k)),null,1));
}
module.exports={test,negatives};
