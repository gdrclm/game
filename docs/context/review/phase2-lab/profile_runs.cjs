'use strict';
// A single real run including every failed family and selective revalidation.
// Keep the full working state outside git. The public evidence remains deterministic.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const zlib=require('node:zlib');
const C=require('./carriers.cjs');
const B=require('./strategy_binding.cjs');
const T=require('./profile_engine.cjs');
const tree=require('./profile_copy.cjs');
const families=['structural','causal','boundary','distribution','design','gameplay','summary'];
function family(report){
    const checks={},ids=new Set(),problems=[];
    for(const k of families){
        const {status,checks:rows}=report[k+'Checks'];
        assert(rows.length);
        for(const row of rows){
            assert(!ids.has(row.checkId));
            ids.add(row.checkId);
            if(row.status!=='pass')problems.push(row);
        }
        checks[k]={status,count:rows.length};
    }
    return {checks,problems,total:ids.size,blocking:report.blockingReasons,recommendations:report.rebalanceRecommendations};
}
function receipt(bound,result){
    const {header:h,output:y}=result;
    const checks=family(y.validationReport);
    const plan=y.rebalancePlan;
    const triggers=(plan?.triggerResponses||[]).map(t=>({
        id:t.triggerId,path:t.smallestValidLoop,status:t.revalidatedReport.finalStatus,
        problems:family(t.revalidatedReport).problems.map(q=>q.checkId),
        revalidation:C.hash(t.revalidatedReport),metadata:C.hash(t.rebalanceMetadata)
    }));
    assert.equal(triggers.length,plan?.triggerCount||0);
    assert.deepEqual(h.stageResults.map(k=>k.stageId),h.order);
    assert.equal(h.stageResults.at(-1).details.exported,h.exported);
    assert.equal(h.stageResults.at(-1).details.validationStatus,h.status);
    if(h.status!=='pass')assert(!h.exported);
    const count=k=>y[k].regionalProfiles.length;
    const pressure=count('pressureFieldPackage'),rhythm=count('environmentalRhythmPackage');
    assert.equal(pressure,rhythm);
    const p=bound.x.p;
    const {measureReliefRelevance,measureTensionRelief}=C.owner('phase2/validation/index.js',
        'measureReliefRelevance,measureTensionRelief');
    const relevance=measureReliefRelevance(y.environmentalRhythmPackage);
    const relief=measureTensionRelief(y.pressureFieldPackage,y.environmentalRhythmPackage);
    assert.equal(typeof p.createPressureSynthesis,'function');
    return {...h,entries:pressure,source:C.hash(bound.proof),...checks,triggers,relevance,relief,
        validationSignature:C.hash(y.validationReport),summaryExportKeys:Object.keys(y.exportResult)};
}
function prepare(out,i,mode){
    const bound=B.load(out,i);
    assert(['original','walk','indexed'].includes(mode));
    if(mode==='indexed'){
        const x=tree.system(bound.x);
        assert.deepEqual(B.verdict(x,bound.g),B.verdict(bound.x,bound.g));
        return {...bound,x};
    }
    return bound;
}
const file=(out,mode,i,k)=>join(out,'profile-'+mode+'-'+i+'-'+k+'.gz');
function save(out,mode,result,data){
    const y=result.output;
    assert.equal(C.hash(y.validationReport),data.validationSignature);
    if(!data.exported){
        const blocked=C.p.createPhase2ExportEnvelopeShell().run({validationReport:y.validationReport});
        assert.deepEqual(blocked,y.exportResult);
    }
    fs.writeFileSync(file(out,mode,data.i,'exportResult'),zlib.gzipSync(JSON.stringify(y.exportResult)));
    for(const k of T.outputs){
        assert.equal(C.hash(result.output[k]),data.hashes[k]);
        fs.writeFileSync(file(out,mode,data.i,k),zlib.gzipSync(JSON.stringify(result.output[k])));
    }
    fs.writeFileSync(join(out,'profile-'+mode+'-'+data.i+'.json'),JSON.stringify(data,null,1)+'\n');
}
function read(out,receipt,k,mode='indexed'){
    const v=JSON.parse(zlib.gunzipSync(fs.readFileSync(file(out,mode,receipt.i,k))));
    assert.equal(C.hash(v),receipt.hashes[k]);
    return v;
}
function test(out,i,mode){
    const start=performance.now();
    const bound=prepare(out,i,mode);
    const ready=performance.now();
    console.error(i,mode,'input',bound.header.packet,Math.round(ready-start));
    const result=T.run(bound,mode==='original'?false:undefined);
    const done=performance.now();
    const data=receipt(bound,result);
    console.error(i,mode,data.status,data.entries,data.problems.map(q=>q.checkId),Math.round(done-ready));
    save(out,mode,result,data);
    const written=performance.now();
    const stats={node:process.version,mode,i,loadMs:Math.round(ready-start),engineAndHashesMs:Math.round(done-ready),
        receiptAndCompressionMs:Math.round(written-done),...process.resourceUsage()};
    fs.writeFileSync(join(out,'profile-cost-'+mode+'-'+i+'.json'),JSON.stringify(stats,null,1)+'\n');
    return data;
}
if(require.main===module){
    const [out,j,mode='indexed']=process.argv.slice(2);
    console.log(JSON.stringify(test(out,+j,mode),null,1));
}
module.exports={prepare,test,read,save,receipt,family};
