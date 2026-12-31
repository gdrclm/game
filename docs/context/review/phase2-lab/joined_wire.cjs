'use strict';
// G5 at the Phase 1/2 boundary. A snapshot of the validated physical input
// remains mandatory. This is not a loader for production saves.
const assert=require('node:assert/strict');
const {join}=require('node:path');
const fs=require('node:fs');
const z=require('node:zlib');
const C=require('./carriers.cjs');
const K=require('./recovery_checks.cjs');
const J=require('./joined_engine.cjs');
const V=require('./profile_runs.cjs');
const version='lab-phase2-exposed-1';
const bytes=x=>Buffer.from(JSON.stringify(x));
function checkSeed(seed){
    if(!Number.isInteger(seed)||seed<0||seed>0xffffffff)throw new RangeError('expected uint32 root');
}
function pack(algorithm,exportResult,provenance){
    const {projection,profiles,data}=provenance;
    const {seed,packet,source,hashes,status}=data;
    checkSeed(seed);
    assert.equal(packet,projection.geometry);
    assert.equal(packet,profiles.packet);
    assert.equal(seed,projection.seed);
    assert.equal(seed,profiles.seed);
    assert.equal(status,'pass');
    assert.equal(exportResult.exported,true);
    assert.equal(exportResult.blocked,false);
    const y=exportResult.bundle;
    assert.equal(y.validationReport.finalStatus,'pass');
    assert.deepEqual(V.family(y.validationReport).problems,[]);
    const required={validationReport:y.validationReport,pressureFieldPackage:y.pressureFieldPackage,
        environmentalRhythmPackage:y.environmentalRhythmPackage,pressureSummaryOutput:y.summaries.pressure,
        rhythmSummaryOutput:y.summaries.rhythm};
    for(const [key,value] of Object.entries(required))assert.equal(C.hash(value),hashes[key],key);
    return {algorithm,seed,packet,source,projection,profiles,phase2:y};
}
function preflight(raw,expected,algorithm){
    checkSeed(expected);
    if(!Buffer.isBuffer(raw))throw new TypeError('expected UTF-8 bytes');
    if(!raw.subarray(0,128).toString().startsWith('{"algorithm":'+JSON.stringify(algorithm)+',"seed":'+expected+','))
        throw new RangeError('expected version and seed');
}
function compare(raw,canonical){
    if(!canonical.equals(raw))throw new Error('inexact replay');
}
// The expected root and version come from the caller. No selection, no
// recovery by loading an alternative algorithm, no trust in file digests.
function strict(raw,out,seed,algorithm){
    if(algorithm!==version)throw new RangeError('unsupported Phase 2 version');
    preflight(raw,seed,algorithm);
    const record=require('./evidence/strategy.json').find(v=>v.header.seed===seed);
    if(!record)throw new RangeError('missing measured Phase 1 sources');
    const source=K.load(out,record.i);
    const model=J.prepare(source);
    const {bound,control}=model;
    assert.equal(bound.header.seed,seed);
    const base=bound.x.systems.worldgenPhase0;
    const phase0=base.createPhase0World(seed,{},base.causalStreams.version);
    assert(base.validatePhase0Export(phase0,base.causalStreams.version).isValid);
    assert.deepEqual(phase0.worldSubSeedMap,bound.x.c.v.w.streams);
    assert.equal(C.hash(phase0.worldSubSeedMap),source.projection.proof.streams);
    const {result,data}=J.invoke(model);
    const next=pack(algorithm,result.output.exportResult,{data,projection:source.projection.proof,
        profiles:control.space.receipt});
    compare(raw,bytes(next));
    return {next,model,data,phase0};
}
function test(){
    const root=114;
    const b=bytes({algorithm:version,seed:root,v:7});
    preflight(b,root,version);
    const negative=[()=>preflight(b,11,version),()=>preflight(b,root,'legacy'),
        ()=>preflight(b,-1,version),()=>preflight(b,2**32,version),()=>preflight(b,1.4,version),
        ()=>compare(Buffer.concat([b,Buffer.from(' ')]),b),()=>strict(b,null,root),
        ()=>strict(b,null,root,'worldgen-v1-causal-streams')];
    for(const f of negative)assert.throws(f);
    return negative.length;
}
function mutations(canonical,seed){
    const hits={};
    for(const [kind,path] of Object.entries({
        phase1:'"packet":"',profileMask:'"masks":"',streams:'"streams":"',water:'"water":"',
        record:'"recordId":"',pressure:'"pressureSignals":{',rhythm:'"rhythmSignals":{',
        validator:'"finalStatus":"',summary:'"summaries":{"pressure":',provenance:'"sourcePackageId":"'})){
        const position=canonical.indexOf(path);
        assert(position>0,kind);
        let j=position+Buffer.byteLength(path);
        if(['pressure','rhythm'].includes(kind)){
            const offset=canonical.indexOf('":0.',j);
            assert(offset>=j);
            j=offset+4;
            assert(canonical[j]>=48&&canonical[j]<=57);
        }else if(kind==='summary'){
            j=canonical.indexOf('"generatorId":"',j)+Buffer.byteLength('"generatorId":"');
            assert(j>position);
        }
        // Keep valid JSON and the header intact. Exercise the exact replay
        // comparison even with structurally plausible single-byte edits.
        const raw=Buffer.from(canonical);
        raw[j]=raw[j]===49?48:49;
        preflight(raw,seed,version);
        assert.throws(()=>compare(raw,canonical),/inexact replay/);
        hits[kind]=j;
    }
    return hits;
}
function verify(out,i){
    const unit=test(),start=performance.now();
    const proof=JSON.parse(fs.readFileSync(join(out,'reentry-engine-'+i+'.json')));
    const exported=JSON.parse(z.gunzipSync(fs.readFileSync(join(out,'profile-reentry-'+i+'-exportResult.gz'))));
    assert.equal(C.hash(exported),proof.exportDigest);
    const raw=bytes(pack(version,exported,proof));
    const hits=mutations(raw,proof.data.seed);
    const order=Buffer.from(raw);
    order[order.length-1]=32;
    assert.throws(()=>compare(order,raw));
    const seed=proof.data.seed,ready=performance.now();
    const {next,data,phase0}=strict(raw,out,seed,version);
    assert.deepEqual(data,proof.data);
    const imported=performance.now();
    const cost={version,seed,loadAndNegativeMs:Math.round(ready-start),strictMs:Math.round(imported-ready),
        maxRSS:process.resourceUsage().maxRSS};
    fs.writeFileSync(join(out,'wire-cost-'+i+'.json'),JSON.stringify(cost,null,1)+'\n');
    return {version,unit,hits,seed,phase0:C.hash(phase0),streams:next.projection.streams,
        geometry:data.packet,binding:data.hashes.phase2RecordBindingLayer,checks:data.total,
        bytes:raw.length,wire:C.rawHash(raw),bundle:C.hash(next.phase2),export:proof.exportDigest};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(i?verify(out,+i):{unit:test()},null,1));
}
module.exports={strict,preflight,pack,compare,verify,version,test};
