'use strict';
// UI-free observation of a package already verified by generation or replay.
// This is neither an importer nor a way to authorize an unknown world.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {gunzipSync}=require('node:zlib');
const C=require('./carriers.cjs');
const {p}=C;
const {version}=require('./root_wire.cjs');
const packages=new Map([['pressure','pressureFieldPackage'],['rhythm','environmentalRhythmPackage']]);

function open(folder,sha256){
    assert.match(sha256,/^[a-f0-9]{64}$/,'supply an independently trusted uncompressed world digest');
    const raw=gunzipSync(fs.readFileSync(join(folder,'world.json.gz')));
    assert.equal(C.rawHash(raw),sha256,'different canonical bytes');
    const w=JSON.parse(raw);
    assert.equal(w.algorithm,version);
    assert.equal(w.phase2.validationReport.finalStatus,'pass');
    assert.equal(w.packet,C.hash(w.phase1));
    return w;
}

function source(w,family){
    if(!packages.has(family))throw new Error('expected pressure or rhythm');
    const pkg=w.phase2[packages.get(family)];
    assert.equal(pkg.sourceMacroGeographyPackageId,w.phase2.validationReport.sourceMacroGeographyPackageId);
    const seed=w.phase0.worldSubSeedMap[family+'Seed'];
    assert(Number.isInteger(seed)&&seed>=0&&seed<=0xffffffff);
    const options={sourcePackageId:pkg.packageId,snapshotFamily:family,includeSignals:true,
        seedContext:{baseSeed:w.seed,seed,sourceNamespace:family+'Seed',sourceKind:w.algorithm}};
    const groups={...pkg.domains,synthesized:pkg.synthesized};
    return {pkg,options,groups};
}

function index(w,family){
    const {pkg,groups}=source(w,family);
    const fields=Object.entries(groups).flatMap(([domain,g])=>Object.keys(g).map(k=>domain+'.'+k));
    return {packageId:pkg.packageId,fields,profiles:pkg.regionalProfiles.map(q=>q.profileId),
        summaries:pkg.summaries};
}

function fieldSnapshot(f,options,domainId,fieldId){
    assert.equal(f.fieldId,fieldId);
    assert.equal(f.ownership,options.snapshotFamily);
    assert.equal(f.deterministicSeedUsed,options.seedContext.seed);
    if(domainId==='synthesized')assert.equal(f.synthesized,true);
    else assert.equal(f.domainId,domainId);
    // Phase 2 score rows are record-indexed. The generic grid fallback only
    // returns an empty descriptor for a deserialized phase2ScalarField.
    const name=p.buildPhase2FieldSnapshotName({...options,domainId,fieldId});
    const artifact={artifactKind:'fieldSnapshot',artifactId:name,sourceLayerId:domainId,
        payload:{fieldId,fieldType:f.type,field:f}};
    return p.createPhase2FieldSnapshot(artifact,{...options,domainId,fieldId,summary:f.description});
}

function snapshot(w,family,request){
    const {pkg,options,groups}=source(w,family);
    if(request===undefined)return index(w,family);
    if(request==='profiles')return p.createPhase2RecordProfileCollectionSnapshot(pkg.regionalProfiles,
        {...options,collectionId:family+'RegionalProfiles'});
    const parts=request.split('.');
    if(parts.length===2){
        const [domain,k]=parts;
        if(!Object.hasOwn(groups,domain)||!Object.hasOwn(groups[domain],k))throw new Error('unknown field');
        return fieldSnapshot(groups[domain][k],options,domain,k);
    }
    const rows=pkg.regionalProfiles.filter(row=>row.profileId===request);
    assert.equal(rows.length,1,'expected one canonical profile');
    assert.equal(rows[0].sourcePackageId,options.sourcePackageId);
    return p.createPhase2RecordProfileSnapshot(rows[0],options);
}

if(require.main===module){
    const [folder,pin,family,request,...extra]=process.argv.slice(2);
    assert(!extra.length,'usage: root_snapshots.cjs DIR PIN pressure|rhythm [DOMAIN.FIELD|TYPE:ID|profiles]');
    console.log(JSON.stringify(snapshot(open(folder,pin),family,request),null,1));
}
module.exports={open,source,index,fieldSnapshot,snapshot};
