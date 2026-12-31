'use strict';
// Reference and acceleration arms use exactly the same seven serialized outputs.
// All runs are on saved surfaces. No re-simulation and no change of binding semantics.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const zlib=require('node:zlib');
const C=require('./carriers.cjs');
const W=require('./profile_walk.cjs');
const T=require('./profile_engine.cjs');
const V=require('./profile_runs.cjs');
const tree=require('./profile_copy.cjs');
const D=require('./profile_census.cjs');
const read=f=>JSON.parse(fs.readFileSync(f));
const unzip=f=>zlib.gunzipSync(fs.readFileSync(f));

function historical(folder,id){
    const w=read(join(folder,id+'.wire'));
    const ref=require('../atlas4/evidence/runtime.json').fixtures
        .find(v=>v.generationVersion===w.generationVersion&&v.seed===Number(id.split('-').at(-1)));
    assert(ref);
    assert.equal(C.hash(w),ref.hash);
    const input=C.p.createPhase2InputBundle({macroGeographyPackage:w.phase1.macroGeographyPackage});
    const b=C.p.createPhase2RecordBindingLayer(input);
    const graph=W.graph(b);
    const addresses=graph.vertices.filter(q=>!['strategicRegions','continents'].includes(q.type)).length;
    const log=[];
    for(const name of ['Pressure','Rhythm']){
        const y=w.phase2[name==='Pressure'?'pressureFieldPackage':'environmentalRhythmPackage'];
        const index=D.domains(name,y),get=W.aggregate(graph,index);
        for(const row of y.regionalProfiles){
            const {recordType:t,recordId:s}=row;
            const refs=W.api.collectPressureSourceRefs(b,t,s);
            assert.equal(JSON.stringify(graph.references(t,s)),JSON.stringify(refs));
            const truth=W.api['buildRecord'+name+'Entries'](t,s,index,b);
            assert.deepEqual(get(t,s),truth);
            log.push([name,t,s,C.hash(refs),C.hash(truth)]);
        }
        assert.equal(addresses,y.regionalProfiles.length);
    }
    return {id,hash:ref.hash,addresses,vertices:graph.vertices.length,views:log.length,compared:C.hash(log)};
}
function one(out,i){
    const data=read(join(out,'profile-indexed-'+i+'.json'));
    const proof=require('./evidence/strategy.json').find(v=>v.i===i);
    assert.equal(data.packet,proof.header.packet);
    assert.equal(data.source,proof.sha);
    const normal=join(out,'profile-original-'+i);
    // The very first instrumented run predates profile_runs. Its seven raw outputs
    // and complete validation report are retained with the original field names.
    const early=i===5&&!fs.existsSync(normal+'.json');
    const baseline=read(early?join(out,'profile-result-5.json'):normal+'.json');
    if(early){
        const walk=read(join(out,'phase2-fast-5.json'));
        assert.equal(walk.packet,data.packet);
        assert.deepEqual(baseline.executionOrder,data.order);
        for(const other of [baseline,walk]){
            assert.deepEqual(other.hashes,data.hashes);
            assert.deepEqual(other.stageResults,data.stageResults);
            assert.equal(other.exported,data.exported);
        }
    }else assert.deepEqual(baseline,data);
    assert.equal(data.total,37);
    assert.equal(Object.keys(data.checks).length,7);
    assert.deepEqual(data.problems.map(q=>q.checkId),
        ['phase2.distribution.relief_presence','phase2.gameplay.relief_relevance']);
    assert.equal(data.status,'fail');
    assert.equal(data.exported,false);
    for(const k of T.outputs){
        const file='-'+k+'.gz';
        const bytes=unzip(join(out,'profile-indexed-'+i+file));
        assert(bytes.equals(unzip(early?join(out,'phase2-full-5'+file):normal+file)),k);
        assert.equal(C.rawHash(bytes),data.hashes[k]);
        if(early)assert(bytes.equals(unzip(join(out,'phase2-fast-5'+file))),k);
    }
    const report=V.read(out,data,'validationReport');
    if(early)assert.deepEqual(report,baseline.report);
    const result=C.p.createPhase2ExportEnvelopeShell().run({validationReport:report});
    if(!early)assert.deepEqual(result,JSON.parse(unzip(normal+'-exportResult.gz')));
    assert(result.blocked&&!result.exported&&result.bundle===null);
    assert.deepEqual(Object.keys(result),data.summaryExportKeys);
    assert.deepEqual(V.family(report).checks,data.checks);
    const census=fs.existsSync(join(out,'census-'+i+'.json'))?
        read(join(out,'census-'+i+'.json'))[0]:D.main(out,i);
    assert.equal(census.binding,data.hashes.phase2RecordBindingLayer);
    assert.equal(census.packet,data.packet);
    for(const name of ['Pressure','Rhythm'])assert.equal(Object.values(census[name].groups).reduce((a,r)=>a+r.records,0),data.entries);
    assert(census.Pressure.witness&&census.Rhythm.witness);
    return {receipt:data,report,blockedShellReplay:result,census};
}
if(require.main===module){
    const [out,folder,...ids]=process.argv.slice(2);
    const controls=['causal-2027808484','legacy-3224355349'].map(id=>historical(folder,id));
    const worlds=(ids.length?ids.map(Number):[5,6,10,11]).map(k=>one(out,k));
    const count=worlds.reduce((n,v)=>n+v.receipt.entries,0);
    console.log(JSON.stringify({version:'lab-profile-parity-1',checks:tree.checks(),controls,count,worlds},null,1));
}
module.exports={historical,one};
