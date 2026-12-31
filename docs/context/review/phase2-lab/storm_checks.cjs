'use strict';
const assert=require('node:assert/strict');
const S=require('./storm_owner.cjs');
const K=require('./recovery_checks.cjs');
const C=require('./carriers.cjs');
const W=require('./wind_binding.cjs');
const O=require('./profile_copy.cjs');
const {sum}=require('./site_binding.cjs');
const {close}=require('./route_metric.cjs');
const {samples}=require('./evidence/storm-source.json');
function toy(){
    const t=samples.map(q=>S.measured(W.ratios(q,1,3),1));
    const [silent,left,early,pair,spaced,gale,weak,strong]=t;
    assert.equal(silent.observed.conditionalJump,null);
    assert.equal(silent.observed.conditionalRepeat,null);
    assert.deepEqual(silent.scores,left.scores);
    assert.equal(left.observed.left,1);
    assert.equal(early.observed.conditionalRepeat,null);
    assert.equal(early.observed.rise,1);
    assert.equal(spaced.observed.conditionalRepeat,0);
    assert.equal(pair.scores.stormCadence,spaced.scores.stormCadence);
    assert(pair.scores.stormBurstClustering>spaced.scores.stormBurstClustering);
    assert.deepEqual(silent.scores,gale.scores);
    assert(weak.scores.calmToStormTransitionSharpness<strong.scores.calmToStormTransitionSharpness);
    const raw=W.ratios(samples[3],1,3);
    const substitutions=[{possible:0},{full:0},{rise:0},{amount:undefined},{sharp:NaN},{left:-1},{sharp:0}];
    for(const delta of substitutions)assert.throws(()=>S.measured({...raw,...delta},1));
    return {results:t.map(x=>x.scores),negative:substitutions.length};
}
function run(source,owner){
    const x=O.system(source.bound.x,[owner]);
    const inputBundle=x.p.createPhase2InputBundle({macroGeographyPackage:source.bound.g});
    const api=x.p.createStormCadenceInterpreter({deterministicSeed:x.c.v.w.streams.rhythmSeed});
    return api.run({inputBundle}).domain;
}
const scores=y=>Object.fromEntries(S.fields.map(k=>[k,y[k].perBandScores.map(q=>[q.recordId,q.value])]));
function probe(out,i){
    const source=K.load(out,i);
    const q=S.load(source.bound);
    const owner=S.patch(source,q);
    const received=run(source,owner);
    const original=scores(received);
    // A changed package must still fail intake. To isolate one descriptor
    // change the arguments directly at the private field reader, after intake.
    const {g,x}=source.bound;
    const clone=structuredClone(g);
    clone.climateBands.forEach(a=>a.bandType='humid_tropical_monsoon_arid');
    clone.seaRegions.forEach(a=>a.basinType='storm_open_ocean');
    assert.throws(()=>x.p.createPhase2InputBundle({macroGeographyPackage:clone}),/invalid_marine_route_geometry/);
    const input=structuredClone(x.p.createPhase2InputBundle({macroGeographyPackage:g}));
    input.recordCollections.physical.climateBands[0].bandType='elsewhere';
    assert.throws(()=>owner.api.check({inputBundle:input},x.c.v.w.streams.rhythmSeed));
    const revised={...owner,apply(file,text){
        const body=owner.apply(file,text);
        if(file!=='phase2/rhythm/index.js')return body;
        const needle='function buildStormCadenceRhythmField(fieldId, climateBands, seaRegionIndex, signalKey, description, deterministicSeed) {';
        assert.equal(body.split(needle).length,2);
        return body.replace(needle,needle+
            "climateBands=climateBands.map(z=>({...z,bandType:'humid_tropical_monsoon_arid'}));"+
            "seaRegionIndex=Object.fromEntries(Object.entries(seaRegionIndex).map(([k,z])=>[k,{...z,basinType:'open_storm_sea'}]));");
    }};
    assert.deepEqual(original,scores(run(source,revised)));
    const wrong=x.c.v.w.blob('storm-expectation');
    assert.throws(()=>S.bind(source.bound,q.wind,{...q.ref,forecast:'x'},wrong));
    assert.throws(()=>S.bind(source.bound,q.wind,q.ref,Buffer.from('{}')));
    const mapped=JSON.parse(wrong);
    mapped.ids[0]=mapped.ids[1];
    const duplicate=Buffer.from(JSON.stringify(mapped));
    assert.throws(()=>S.bind(source.bound,q.wind,{...q.ref,sha:C.rawHash(duplicate)},duplicate));
    const rows=[...q.entries.values()];
    const n=rows.length;
    const count=f=>rows.filter(f).length;
    const totals=f=>sum(rows.map(f));
    const active=count(r=>r.observed.rise>0),eligible=count(r=>r.observed.full>0);
    const silent=count(r=>r.observed.rise===0&&r.expected[0]>0);
    close(totals(r=>r.expected[0]),q.ref.summary.sum);
    assert.equal(active,q.ref.summary.active);
    assert.equal(silent,q.ref.summary.silent);
    const fields={};
    for(const k of S.fields){
        const {summary,perBandScores:a}=received[k];
        assert.equal(a.length,n);
        const nonzero=a.filter(z=>z.value>0).length;
        let lost=0;
        for(const z of a){
            const entry=q.entries.get(z.recordId);
            assert.deepEqual(z.timingContextSnapshot.observed,entry.observed);
            assert.deepEqual(z.timingContextSnapshot.support,entry.support);
            assert.equal(z.timingContextSnapshot.source,q.ref.sha);
            assert(Math.abs(z.value-entry.scores[k])<=5.001e-7);
            if(!z.value&&entry.scores[k]>0)lost++;
        }
        fields[k]={nonzero,lost,mean:summary.mean};
    }
    const selected=[...q.entries].find(([,e])=>e.observed.rise>0);
    const [id,live]=selected;
    const cleared=S.measured(W.ratios(samples[0].map(v=>v*live.observed.cells),live.observed.cells,3),live.observed.cells);
    const intervention={...q,entries:new Map(q.entries)};
    intervention.entries.set(id,{...live,...cleared,support:{hours:0,outside:0,starts:0,full:0,renewed:0,local:0}});
    const alt=scores(run(source,S.patch(source,intervention)));
    const effects={};
    for(const k of S.fields){
        const diffs=original[k].filter(([ref,a],j)=>a!==alt[k][j][1]);
        assert(diffs.every(row=>row[0]===id));
        effects[k]=diffs;
    }
    assert.equal(effects.stormCadence.length,1);
    assert.equal(C.hash(received),C.hash(run(source,owner)));
    return {seed:source.bound.header.seed,i,mask:q.ref.sha,sha:C.hash(received),n,active,silent,eligible,
        starts:totals(r=>r.observed.rise),repeated:totals(r=>r.observed.renewed),
        inSupport:totals(r=>r.support.starts),fields,effects,renamedUnchanged:3*n,negative:5};
}
if(require.main===module){
    const [out,...indices]=process.argv.slice(2);
    console.log(JSON.stringify({toy:toy(),worlds:indices.map(k=>probe(out,+k))},null,1));
}
module.exports={toy,probe};
