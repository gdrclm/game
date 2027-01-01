'use strict';
// Reconstruct possible recipients from measured terrestrial legs, certified cuts and dry sites.
// Interventions stop at the input to recovery. They never authorize an export or mutate a world.
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const R=require('./root_bound.cjs');
const E=require('./root_engine.cjs');
const V=require('./profile_runs.cjs');
const D=require('./recovery_probe.cjs');
const axes=require('./joined_axes.cjs');
const check=C.owner('phase2/validation/index.js','measureTensionRelief');
const fields=[
    ['travel','routeReliabilityInverse','perRouteScores','routeIds'],
    ['chokepoints','chokepointPressure','perChokepointScores','chokepointIds'],
    ['isolation','accessFragility','perZoneScores','isolatedZoneIds']
];

function addresses(model,domain){
    const space=model.control.space;
    const {mesh}=model.bound.x.c;
    const map=new Map();
    const counts={land:0,undersea:0,routeIds:0,chokepointIds:0,isolatedZoneIds:0};
    const sorted=a=>[...a].sort();
    for(const [id,cells] of space.cells.reliefRegions){
        const land=cells.filter(k=>mesh.body[k]>=0);
        const routes=new Set();
        const cuts=new Set();
        const zones=new Set(land.flatMap(k=>space.local[k]));
        for(const [rid,line] of space.routes){
            if(line.land.some(([k])=>'relief_'+mesh.rock[k]===id)){
                routes.add(rid);
                for(const [point,e]of space.cuts)if(e.ids.includes(rid))cuts.add(point);
            }else if(line.sea.some(([k])=>'relief_'+mesh.rock[k]===id))counts.undersea++;
        }
        const data={land:land.length,routeIds:sorted(routes),chokepointIds:sorted(cuts),isolatedZoneIds:sorted(zones)};
        map.set(id,data);
        counts.land+=land.length;
        for(const [,,,key]of fields)counts[key]+=data[key].length;
    }
    for(const layer of Object.values(domain)){
        const records=C.index(layer.perReliefScores,'recordId');
        assert.equal(records.size,map.size);
        for(const [id,q]of map){
            const s=records.get(id).supportContextSnapshot;
            assert.equal(s.landCellCount,q.land);
            for(const [,,,key]of fields)assert.deepEqual(sorted(s[key]),q[key],id+' '+key);
        }
    }
    assert.equal(counts.land,mesh.body.filter(k=>k>=0).length);
    return {map,counts};
}

function intervention(field,domains,run,base,map){
    const [group,key,rows,link]=field;
    const vector=domains[group][key][rows];
    const weights=new Map(vector.map(x=>[x.recordId,0]));
    for(const v of map.values())for(const k of v[link]){
        assert(weights.has(k));
        weights.set(k,weights.get(k)+v.land);
    }
    const target=vector.slice().sort((x,y)=>weights.get(y.recordId)-weights.get(x.recordId))[0];
    if(!target||!weights.get(target.recordId))return {key,covered:false,reason:'no terrestrial addressee'};
    const contrast=v=>Math.abs(target.value-v.value);
    const alt=vector.slice().sort((x,y)=>contrast(y)-contrast(x))[0];
    if(target.value===alt.value)return {key,covered:false,reason:'no distinct observation'};
    const changed=vector.map(t=>t===target?{...target,value:alt.value}:t);
    const altered={...domains,[group]:{...domains[group],[key]:{...domains[group][key],[rows]:changed}}};
    const next=run(altered);
    const affected=new Set(),moved=new Set(),outside=new Set(),inside=new Set();
    const hits={};
    for(const [name,table] of Object.entries(next)){
        hits[name]=0;
        const old=C.index(base[name].perReliefScores,'recordId');
        assert.equal(table.perReliefScores.length,old.size);
        for(const row of table.perReliefScores){
            const before=old.get(row.recordId);
            const scope=map.get(row.recordId);
            if(!scope[link].includes(target.recordId)){
                outside.add(row.recordId);
                assert.deepEqual(row,before,'unrelated effect '+key+' '+row.recordId);
            }else{
                inside.add(row.recordId);
                if(C.hash(row)!==C.hash(before))affected.add(row.recordId);
                if(row.value!==before.value){
                    assert(scope.land>0);
                    moved.add(row.recordId);
                    hits[name]++;
                }
            }
        }
    }
    assert(outside.size&&inside.size&&outside.size+inside.size===map.size);
    return {key,covered:true,target:target.recordId,observed:target.value,alternative:alt.recordId,
        changedTo:alt.value,inside:inside.size,outsideUnchanged:outside.size,affected:affected.size,
        valuesChanged:moved.size,hits,changedDomain:C.hash(next)};
}

function run(out){
    const {data:ref}=C.read(join(out,'engine.json'));
    const read=k=>V.read(out,ref,k,'root');
    const p=read('pressureFieldPackage'),r=read('environmentalRhythmPackage');
    const source=R.boundFrom(out),model=E.prepare(source);
    assert.equal(model.bound.header.packet,ref.packet);
    const {x}=model.bound;
    const input=read('phase2InputBundle'),binding=read('phase2RecordBindingLayer');
    const owner=x.p.createRecoveryReliefSynthesis({deterministicSeed:x.c.v.w.streams.rhythmSeed});
    const recover=domainLayers=>owner.run({phase2InputBundle:input,inputBundle:input,phase2RecordBindingLayer:binding,
        pressureSynthesisOutput:{domainLayers,synthesized:p.synthesized}}).domain;
    const base=recover(p.domains);
    assert.deepEqual(base,r.domains.recovery);
    const {map,counts}=addresses(model,base);
    const trials=fields.map(f=>intervention(f,p.domains,recover,base,map));
    assert.deepEqual(recover(p.domains),base);
    assert.equal(C.hash(p),ref.hashes.pressureFieldPackage);
    assert.deepEqual(check.measureTensionRelief(p,r),ref.relief);
    const terms=axes.axes(p,input),profile=axes.relief(r);
    const list=Object.values(terms);
    const mean=k=>list.reduce((v,t)=>v+t[k],0)/list.length;
    const limits=ref.relief.limits;
    assert.equal(mean('readable'),ref.relief.pressureStats.mean);
    assert.equal(profile.score,ref.relief.resolvedRecoveryMean);
    assert.equal(mean('readable')-profile.score,ref.relief.tensionReliefDelta);
    assert.equal(profile.land,counts.land);
    return {seed:ref.seed,packet:ref.packet,domain:C.hash(base),addresses:C.hash([...map]),restored:true,
        counts,records:map.size,trials,relief:ref.relief,terms,profile,basePressure:mean('base'),
        baseSurplus:profile.score-mean('base'),rawOver:profile.score>mean('base')+limits.maximumSurplus,raw:D.compare(base)};
}
if(require.main===module)console.log(JSON.stringify(run(process.argv[2]),null,1));
module.exports={run,addresses,intervention};
