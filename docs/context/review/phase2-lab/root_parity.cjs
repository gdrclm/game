'use strict';
// Pair a current root with the archived quantitative observations and labelled control arms.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const V=require('./profile_runs.cjs');
const C=require('./carriers.cjs');
const R=require('./root_bound.cjs');
const load=(d,k)=>JSON.parse(fs.readFileSync(join(d,k+'.json')));
function observed(r,refs){
    const paths={};
    for(const [family,values,owner,entries] of [
        ['storms','perBandScores','storm-source','climateBands'],
        ['navigation','perRouteScores','navigation-support','macroRoutes']]){
        const ref=refs[owner];
        for(const [k,v] of Object.entries(r.domains[family])){
            if(!Array.isArray(v?.[values]))continue;
            for(const a of v[values]){
                const witness=family==='storms'?a.timingContextSnapshot:a.pathTiming.clock;
                assert.equal(witness.source,ref.sha);
                delete witness.source;
            }
            paths[k]={owner,entries,readings:v[values].length};
        }
    }
    assert.equal(Object.keys(paths).length,6);
    return paths;
}
function compare(out,d,i){
    const y=load(out,'engine');
    const old=load(d,'profile-address-'+i);
    const ref=y.data,scope=R.read(out);
    for(const k of ['seed','entries','status','checks','problems','total','order','exported','relevance','relief'])
        assert.deepEqual(ref[k],old[k],k);
    const different=Object.keys(old.hashes).filter(k=>old.hashes[k]!==ref.hashes[k]);
    const field='environmentalRhythmPackage';
    assert.deepEqual(different,[field]);
    const before=V.read(d,old,field,'address'),after=V.read(out,ref,field,'root');
    const evidence={};
    for(const name of ['navigation-support','storm-source']){
        evidence[name]=require('./evidence/'+name+'.json').worlds.find(x=>x.i===i);
    }
    const paths=observed(after,scope);
    assert.deepEqual(observed(before,evidence),paths);
    assert.deepEqual(after,before);
    const {entries,seed,hashes,order,checks,total,relief,problems,status,exported}=ref;
    return {seed,entries,hashes,order,checks,total,relief,problems,status,exported,
        output:y.result,digest:y.exportDigest,compared:{i,different,paths,commonRhythm:C.hash(after)},
        session:{origin:y.header.origin,W:y.header.W,streams:y.header.streams,receiptCount:R.stages.length},
        source:y.header.packet};
}
if(require.main===module){
    const [out,d,i]=process.argv.slice(2);
    console.log(JSON.stringify(compare(out,d,+i),null,1));
}
module.exports={compare};
