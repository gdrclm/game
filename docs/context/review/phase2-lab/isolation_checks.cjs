'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const L=require('./supply_binding.cjs');
const I=require('./isolation_owner.cjs');
const S=require('./route_survey.cjs');
const A=require('./isolation_access.cjs');
const {inferIsolationSignals:signals}=C.owner('phase2/pressure/index.js','inferIsolationSignals');
const axes=['isolationPressure','peripheralExposure','supportDelayBurden','accessFragility'];
const numbers=['distanceFromCore','resupplyCost','weatherAdjustedIsolation','autonomousSurvivalScore',
    'culturalDriftPotential','lossInCollapseLikelihood','peripheryScore'];
const sum=x=>x.reduce((s,n)=>s+n,0);
function compare(a,b){
    assert.equal(a.rows.length,b.rows.length);
    const byKey=Object.fromEntries(numbers.map(k=>[k,a.rows.filter((z,j)=>z[k]!==b.rows[j][k]).length]));
    const relevant=a=>new Set(a.isolatedZones.flatMap(x=>x.nodeIds));
    const u=relevant(a),v=relevant(b);
    const count=(p,q)=>[...p].filter(k=>!q.has(k)).length;
    // Zone IDs are local projection labels. Track equal membership sets, never relative ranks.
    const before=new Map(a.isolatedZones.map(z=>[C.hash(z.nodeIds),signals(z)]));
    const equal=b.isolatedZones.filter(z=>before.has(C.hash(z.nodeIds)));
    const shift=Object.fromEntries(axes.map(k=>[k,equal.filter(z=>signals(z)[k]!==before.get(C.hash(z.nodeIds))[k]).length]));
    return {nodes:byKey,lost:count(u,v),formed:count(v,u),matched:equal.length,shift};
}
function evidence(x){
    const {c,h,delivery:d,isolation:a}=x;
    const project=k=>I.project(x,h,k);
    assert.deepEqual(project('annual'),a);
    const best=project('best'),instant=project('instant'),local=project('noIncidence');
    const before=project('paired'),loss=project('withdrawal');
    const impact=compare(local,a);
    assert.equal(impact.nodes.distanceFromCore,0);
    assert.equal(impact.nodes.weatherAdjustedIsolation,0);
    assert.equal(impact.nodes.resupplyCost,0);
    for(const [j,z] of a.rows.entries()){
        assert(numbers.every(k=>M.unit(z[k])));
        assert(z.distanceFromCore>=best.rows[j].distanceFromCore);
        assert(z.resupplyCost>=best.rows[j].resupplyCost);
        assert(z.weatherAdjustedIsolation>=best.rows[j].weatherAdjustedIsolation);
        assert(loss.rows[j].resupplyCost>=before.rows[j].resupplyCost);
        assert(loss.rows[j].weatherAdjustedIsolation>=before.rows[j].weatherAdjustedIsolation);
    }
    const ids=new Set(a.isolatedZones.flatMap(z=>z.nodeIds));
    const qualifying=a.rows.filter(r=>r.weatherAdjustedIsolation>=.58||r.culturalDriftPotential>=.56||
        r.lossInCollapseLikelihood>=.58||(r.autonomousSurvivalScore>=.66&&r.distanceFromCore>=.46));
    assert.deepEqual(ids,new Set(qualifying.map(r=>r.nodeId)));
    const only=qualifying.filter(r=>r.weatherAdjustedIsolation<.58&&r.culturalDriftPotential<.56&&r.lossInCollapseLikelihood<.58);
    const tiny=new Set(c.price.cores.filter(q=>c.u.bodies[q.body].area===1).map(a=>a.id));
    const exposed=new Set(h.links.evidence.map(q=>q.nodeId));
    const shore=h.links.coverage;
    const all=a.mapping.flatMap(m=>m.cells);
    assert(all.length===new Set(all).size&&all.every(k=>c.mesh.body[k]>=0));
    const potential=a.isolatedZones.map(signals);
    for(const z of potential)assert(axes.every(k=>M.unit(z[k])));
    const labels=a.isolatedZones.map(z=>signals({...z,type:'remote'}));
    const labelsOnly=Object.fromEntries(axes.map(k=>[k,potential.filter((z,j)=>labels[j][k]!==z[k]).length]));
    const strict=S.gate(x);
    assert.deepEqual(strict.missing,['archipelagoRegions','strategicRegions']);
    const observed={from:d.proof.sha,core:d.summary,active:C.hash(d.results),measured:C.hash(h.links.evidence),
        annual:C.hash(a),owner:I.definition,pressure:C.hash(potential),ground:C.hash(x.g)};
    const changes={season:compare(best,a),last:compare(instant,a),withdrawal:compare(before,loss),impact,labelsOnly};
    const values=a.rows.map((v,k)=>[c.u.cores[k].cell,v.distanceFromCore,v.resupplyCost,v.weatherAdjustedIsolation,
         v.autonomousSurvivalScore,v.lossInCollapseLikelihood,v.availableSteps,ids.has(v.nodeId),exposed.has(v.nodeId),
         best.rows[k].distanceFromCore,loss.rows[k].distanceFromCore-before.rows[k].distanceFromCore]);
    return {observed,changes,values,strict,
        groups:{cores:a.rows.length,land:all.length,dry:c.mesh.body.filter(k=>k>=0).length,
            tiny:tiny.size,selectedTiny:qualifying.filter(q=>tiny.has(q.nodeId)).length,
            sole:only.length,soleTiny:only.filter(q=>tiny.has(q.nodeId)).length,zones:a.isolatedZones.length,
            qualified:ids.size,clusters:a.clusters.length,neighbors:sum([...h.links.adjacency.values()].map(q=>q.length)),
            inland:shore.support.filter(q=>q.proofs.some(t=>t.cells.length>1)).length,
            annualProofs:sum(shore.support.map(x=>x.proofs.length)),
            reduced:shore.summaries.filter(q=>q.usable.steps<q.all).length,active:shore.projections.length,
            edges:h.links.evidence.length,exposed:exposed.size,
            coastal:a.isolatedZones.filter(z=>z.type==='coastal_periphery').length}};
}
function negative(x){
    const {c,delivery:d}=x;
    const failures=[];
    const fail=(name,fn)=>{
        assert.throws(fn,assert.AssertionError);
        failures.push(name);
    };
    const q=d.rows.primary.find(r=>r.options.length>1&&r.options[0].landfall.length);
    const copy=fn=>{
        const z=structuredClone(q);
        fn(z.options[0],z);
        L.row(c,z,z.k,d.rows.goals);
    };
    fail('wrong destination',()=>copy(r=>{r.goal=-1;}));
    fail('wrong source',()=>copy((r,z)=>z.token++));
    fail('doubled plan',()=>copy((r,z)=>z.options.push(r)));
    fail('fabricated fare',()=>copy(r=>{r.total*=.5;}));
    fail('broken shoreline',()=>copy(r=>r.landfall.pop()));
    fail('cross-calendar',()=>copy(r=>r.use.steps++));
    fail('moved arrival',()=>copy(r=>r.tokens.pop()));
    fail('loop',()=>copy(r=>r.tokens.splice(1,0,r.tokens[0])));
    fail('sea relabelled',()=>copy(r=>r.wetKm=0));
    const self=d.rows.primary[d.rows.goals[0]];
    const z=structuredClone(self);
    z.options[0].priceDistance=1;
    fail('core charges itself',()=>L.row(c,z,self.k,d.rows.goals));
    const bank=c.axes.terminals.find(t=>t.role==='bank');
    fail('wrong shore',()=>A.walk(c,c.price.cores[bank.index],{...bank,access:-1}));
    fail('unknown intervention',()=>I.project(x,x.h,'nominal'));
    const f=x.h.climate,cell=c.u.cores[0].cell;
    const incomplete={...f,values:f.values.slice()};
    incomplete.values[cell]=null;
    fail('absent climate',()=>I.project(x,{...x.h,climate:incomplete}));
    assert.deepEqual(I.project(x,x.h),x.isolation);
    return failures;
}
function save(out,i){
    const x=I.build(L.load(out,i));
    const q=evidence(x);
    const errors=negative(x);
    const {c,h,isolation:a,delivery:d}=x;
    const header={version:I.version,i,seed:c.u.seed,origin:c.u.origin,clock:c.u.clock,...q.observed};
    const blob=Buffer.from(JSON.stringify({...header,...a,delivery:d.results,coverage:h.links.coverage,
        contacts:h.links.contacts,incidence:h.links.evidence}));
    fs.writeFileSync(join(c.v.prepared.directory,c.u.seed+'-isolation.json'),blob);
    console.error(i,q.groups,q.changes);
    return {...header,sha:C.rawHash(blob),errors,strict:q.strict,groups:q.groups,changes:q.changes,values:q.values};
}
function load(out,i){
    const x=I.build(L.load(out,i));
    const ref=require('./evidence/isolation-checks.json').find(row=>row.i===i);
    const raw=x.c.v.w.blob('isolation');
    assert.equal(C.rawHash(raw),ref.sha);
    assert.equal(ref.annual,C.hash(x.isolation));
    assert.equal(ref.ground,C.hash(x.g));
    assert.equal(ref.owner,I.definition);
    assert.equal(ref.from,x.delivery.proof.sha);
    return {...x,isolationReceipt:ref};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify((args.length?args.map(Number):[5,6,10,11]).map(i=>save(out,i)),null,1));
}
module.exports={load,negative,evidence};
