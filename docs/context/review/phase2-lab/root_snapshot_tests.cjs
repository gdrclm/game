'use strict';
// Normative keys come from the original contracts, independently of generator metadata.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const {p}=C;
const S=require('./root_snapshots.cjs');
const doc=name=>fs.readFileSync(join(__dirname,'../../../../tasks/worldgen_docs_phase2/docs',name+'.md'),'utf8');
const lists=(text,id)=>{
    const section=text.split(new RegExp('^# '+id+'[.] ','m'));
    assert.equal(section.length,2,'missing section '+id);
    return [...section[1].split(/^# /m)[0].matchAll(/^- `(\w+)`\s*$/gm)].map(q=>q[1]);
};
const fields=doc('Phase_2_Field_Contracts_updated');
const types=Object.fromEntries([...doc('Phase_2_Record_Binding_Contract').matchAll(/^- `(\w+)` -> `(\w+)`/gm)]
    .map(q=>[q[1],q[2]]));
const ownKeys=(got,expected)=>assert.deepEqual(Object.keys(got).sort(),[...expected].sort());
const norm=v=>assert(Number.isFinite(v)&&v>=0&&v<=1);
function contract(family){
    const pressure=family==='pressure',pkg=doc(pressure?'PressureFieldPackage':'EnvironmentalRhythmPackage');
    const domain=lists(pkg,5),axes=lists(pkg,6),summaries=lists(pkg,9),meta=lists(pkg,10);
    assert.deepEqual(domain,lists(fields,pressure?8:10));
    assert.deepEqual(axes,lists(fields,pressure?9:11));
    assert.deepEqual([domain.length,axes.length,summaries.length,meta.length],
        [pressure?36:20,7,4,pressure?6:7]);
    return {domain,axes,summaries,meta};
}

function inspect(w){
    assert.equal(Object.keys(types).length,12);
    const expected=new Set(),counts={};
    for(const [type,key] of Object.entries(types)){
        if(['continents','strategicRegions'].includes(type))continue;
        counts[type]=w.phase1[type].length;
        for(const row of w.phase1[type]){
            assert(typeof row[key]==='string'&&row[key]);
            const id=type+':'+row[key];
            assert(!expected.has(id));
            expected.add(id);
        }
    }
    const ids=new Set(),summary={},fingerprints=[];
    function check(v,pkg,options){
        assert(v.snapshotId&&v.snapshotType&&v.fieldOrProfileName&&v.summary);
        assert.equal(v.phaseId,'PHASE_2');
        assert.equal(v.sourcePackageId,pkg.packageId);
        assert.equal(v.seedContext.seed,options.seedContext.seed);
        assert.equal(v.seedContext.baseSeed,w.seed);
        assert(v.supportOnly&&Object.isFrozen(v)&&v.canonicalGameplayTruth===false);
        assert(!ids.has(v.snapshotId),'duplicate debug id');
        ids.add(v.snapshotId);
        fingerprints.push(C.hash(v));
    }
    for(const family of ['pressure','rhythm']){
        const {pkg,options,groups}=S.source(w,family);
        const {domain,axes,summaries,meta}=contract(family);
        const pressure=family==='pressure';
        (pressure?p.assertPressureFieldPackage:p.assertEnvironmentalRhythmPackage)(pkg);
        const actual=Object.values(pkg.domains).flatMap(g=>Object.keys(g));
        assert.deepEqual(actual.sort(),[...domain].sort());
        ownKeys(pkg.synthesized,axes);
        ownKeys(pkg.summaries,summaries);
        ownKeys(pkg.validationMeta,meta);
        assert(Object.values(pkg.validationMeta).every(v=>v==='pass'));
        assert.deepEqual(w.phase2.summaries[family].recordBoundProfiles,pkg.regionalProfiles);
        assert.deepEqual(w.phase2.summaries[family][family].summaries,pkg.summaries);
        const index=S.index(w,family);
        assert.equal(index.fields.length,domain.length+axes.length);
        const addresses=Object.create(null);
        let rows=0;
        for(const request of index.fields){
            const [group,key]=request.split('.');
            const raw=groups[group][key];
            const snap=S.snapshot(w,family,request);
            check(snap,pkg,options);
            assert.equal(snap.fieldOrProfileName,[family,group,key].join('_'));
            assert.deepEqual(snap.payload.fieldArtifact.payload.field,raw);
            assert(!Object.isFrozen(raw));
            norm(raw.summary.mean);
            if(group==='synthesized'){
                assert(raw.components.length>0);
                for(const v of raw.components){
                    assert(domain.includes(v.fieldId),v.fieldId);
                    norm(v.value);
                }
                continue;
            }
            const list=Object.keys(raw).filter(k=>k.endsWith('Scores'));
            assert.equal(list.length,1);
            const observed=new Set();
            for(const row of raw[list[0]]){
                const id=row.recordType+':'+row.recordId;
                assert(row.recordType===raw.sourceRecordType&&expected.has(id)&&!observed.has(id),id);
                observed.add(id);
                norm(row.value);
                assert(row.sourceTruth&&Object.keys(row.sourceTruth).length);
            }
            assert.equal(observed.size,counts[raw.sourceRecordType]);
            addresses[key]=observed.size;
            rows+=observed.size;
        }
        const profiles=S.snapshot(w,family,'profiles');
        check(profiles,pkg,options);
        assert.equal(profiles.payload.profileCount,expected.size);
        assert.equal(profiles.payload.profilePreviews.length,expected.size);
        assert.equal(index.profiles.length,expected.size);
        assert.deepEqual(new Set(index.profiles),expected);
        const coverage=profiles.payload.coverageByRecordType;
        for(const k of Object.keys(types))assert.equal(coverage[k],counts[k]??0);
        const active=family+'Signals',other=pressure?'rhythmSignals':'pressureSignals';
        for(const [i,row] of pkg.regionalProfiles.entries()){
            const address=row.recordType+':'+row.recordId;
            assert.equal(row.profileId,address);
            assert.equal(row.sourcePackageId,pkg.packageId);
            assert.deepEqual(row[other],{});
            const snap=p.createPhase2RecordProfileSnapshot(row,options);
            check(snap,pkg,options);
            assert.equal(snap.fieldOrProfileName,p.buildPhase2RecordProfileSnapshotName(row));
            assert.equal(snap.payload.profilePreview.recordId,row.recordId);
            assert.equal(snap.payload.profilePreview.profileId,address);
            assert.equal(snap.payload.profilePreview.recordType,row.recordType);
            assert.deepEqual(snap.payload.profilePreview,profiles.payload.profilePreviews[i]);
            assert.deepEqual(snap.payload.profilePreview[active],row[active]);
            assert.equal(snap.summary,row.summary);
            for(const [key,value]of Object.entries(row[active])){
                assert(domain.includes(key),key);
                norm(value);
            }
            if(!i)assert.deepEqual(S.snapshot(w,family,address),snap);
        }
        summary[family]={fields:domain.length,axes:axes.length,summaries:Object.keys(pkg.summaries),validation:Object.keys(pkg.validationMeta),
            profiles:index.profiles.length,rows,addresses};
    }
    const f=w.phase2.pressureFieldPackage.domains.climate.coldPressure;
    const direct=p.createPhase2FieldSnapshot(f,{fieldId:f.fieldId,domainId:f.domainId,snapshotFamily:'pressure'});
    const fallback=direct.payload.fieldArtifact.payload;
    const negative=[];
    for(const [label,family,request] of [
        ['invalid owner','both','profiles'],['missing address','pressure','seaRegions:noRecord'],
        ['cross-family','rhythm','climate.coldPressure'],['inherited property','pressure','constructor.name'],
        ['absent channel','pressure','climate.hidden']]){
        assert.throws(()=>S.snapshot(w,family,request));
        negative.push(label);
    }
    assert.throws(()=>S.fieldSnapshot(f,{...S.source(w,'pressure').options,seedContext:{seed:-1}},'climate','coldPressure'));
    negative.push('foreign stream');
    return {seed:w.seed,source:w.packet,counts,summary,snapshots:ids.size,sha256:C.hash(fingerprints),
        direct:{kind:fallback.snapshotType,values:fallback.values?.length??null,
          descriptorKeys:Object.keys(fallback.descriptor||{}),records:f.perBandScores.length},negative};
}

if(require.main===module){
    const [out,pin]=process.argv.slice(2);
    assert.throws(()=>S.open(out,'untrusted'));
    const w=S.open(out,pin);
    const answer=inspect(w);
    assert.equal(C.rawHash(Buffer.from(JSON.stringify(w))),pin,'debug changed canonical data');
    console.log(JSON.stringify({...answer,pin},null,1));
}
module.exports={contract,inspect};
