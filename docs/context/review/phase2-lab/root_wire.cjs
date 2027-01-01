'use strict';
// A versioned envelope for the laboratory only. A supplied manifest is never its own authority.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const z=require('node:zlib');
const C=require('./carriers.cjs');
const R=require('./root_bound.cjs');
const J=require('./joined_wire.cjs');
const S=require('./strategy_binding.cjs');
const V=require('./profile_runs.cjs');
const version='paths-phase2-sphere-lab-1';
const mode='coupled-2-16-1-ticks';
const name='world.json.gz';
const utf8=v=>Buffer.from(JSON.stringify(v));
function names(seed){
    if(!Number.isInteger(seed)||seed<0||seed>0xffffffff)throw new RangeError('uint32 required');
    const files=[...R.stages,'solid','climate','records',seed+'-ground',seed+'-kinship'].map(k=>k+'.json');
    files.push('stone/'+seed+'.json','stone/'+seed+'.npz',mode+'/'+seed+'.json',mode+'/'+seed+'-chronology.json');
    const add=(folder,suffix,list)=>list.split(' ').forEach(k=>files.push(mode+'/'+folder+seed+'-'+k+suffix));
    add('','.npz','atmosphere chronology observations parts terrain timing weather wind-load');
    add('bound/','.json','access bearing cells coast detour-check detours environment exposure footprints front '+
        'group-lines horizon intersections lanes line-wind mainland mouth nav-clock origins physics prices '+
        'route-packet routes sill-clock sills site storm-expectation supply supply-keys water weather weather-records wind-regions');
    add('bound/','.npz','access bearing berths coast conditional-series detours grid local mouth physics reach seas sill-clock');
    assert.equal(files.length,new Set(files).size);
    return files.sort();
}
function manifest(out,seed){
    return Object.fromEntries(names(seed).map(k=>[k,C.rawHash(fs.readFileSync(join(out,k)))]));
}
function phase0(s,bound){
    const p=bound.x.systems.worldgenPhase0;
    const value=p.createPhase0World(s,{},p.causalStreams.version);
    assert(p.validatePhase0Export(value,p.causalStreams.version).isValid);
    assert.deepEqual(value.worldSubSeedMap,bound.x.c.v.w.streams);
    assert.equal(Object.keys(value.worldSubSeedMap).length,14);
    return value;
}
function canonical(out,bound,report,exported){
    const {seed}=bound.header;
    assert.equal(report.data.seed,seed);
    assert.deepEqual(report.header,bound.header);
    assert.equal(C.hash(bound.proof),report.data.source);
    assert.equal(C.hash(bound.g),report.data.packet);
    assert.equal(C.hash(exported),report.exportDigest);
    S.gate(bound)(bound.g,bound.proof);
    const model=J.pack(version,exported,report);
    assert.deepEqual(model.phase2.validationReport,report.report);
    const initial=phase0(seed,bound);
    const m=C.read(join(out,'stone',seed+'.json'));
    assert.equal(m.profile,C.hash(initial));
    assert.deepEqual(m.streams,initial.worldSubSeedMap);
    assert.equal(C.hash(initial.worldSubSeedMap),model.projection.streams);
    return {...model,phase0:initial,phase1:bound.g,strategy:bound.proof,
        physical:{W:m.W,geologyVersion:m.geology.version,mesh:m.mesh,files:manifest(out,seed)}};
}
function write(out,bound,report,exported){
    const doc=canonical(out,bound,report,exported);
    const raw=utf8(doc);
    const data=z.gzipSync(raw);
    fs.writeFileSync(join(out,name),data,{flag:'wx'});
    return {algorithm:version,seed:doc.seed,file:name,bytes:raw.length,stored:data.length,
        sha256:C.rawHash(raw),physical:C.hash(doc.physical),members:Object.keys(doc.physical.files).length};
}
// Trusted reference must originate independently from a known generation or an authenticated release.
// Compare before deserializing and derive every filename from the contract, never from untrusted input.
function open(out,file,seed,algorithm,reference){
    if(algorithm!==version)throw new RangeError('unsupported lab version');
    if(!reference||reference.algorithm!==algorithm||reference.seed!==seed||!Number.isSafeInteger(reference.bytes)
        ||reference.bytes<1||!/^[a-f0-9]{64}$/.test(reference.sha256))throw new Error('missing independent reference');
    const raw=z.gunzipSync(fs.readFileSync(file),{maxOutputLength:reference.bytes});
    J.preflight(raw,seed,algorithm);
    if(raw.length!==reference.bytes||C.rawHash(raw)!==reference.sha256)throw new Error('inexact world');
    const value=JSON.parse(raw);
    assert.deepEqual(value.physical.files,manifest(out,seed),'stale physical sources');
    assert.equal(C.hash(value.physical),reference.physical);
    const source=R.boundFrom(out);
    const {bound}=source;
    assert.deepEqual(source.projection.proof,value.projection);
    assert.deepEqual(phase0(seed,bound),value.phase0);
    S.gate(bound)(value.phase1,value.strategy);
    assert.equal(value.source,C.hash(value.strategy));
    assert.equal(value.packet,C.hash(value.phase1));
    assert.deepEqual(V.family(value.phase2.validationReport).problems,[]);
    assert.equal(value.phase2.validationReport.finalStatus,'pass');
    return {world:value,...source};
}
function stored(out){
    const {bound}=R.boundFrom(out);
    const report=C.read(join(out,'engine.json'));
    const record=join(out,'profile-root-'+bound.header.seed+'-exportResult.gz');
    const exported=JSON.parse(z.gunzipSync(fs.readFileSync(record)));
    return write(out,bound,report,exported);
}
if(require.main===module)console.log(JSON.stringify(stored(process.argv[2]),null,1));
module.exports={open,manifest,canonical,write,stored,version,name,names};
