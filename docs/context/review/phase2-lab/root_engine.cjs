'use strict';
// A single private Phase 2 session. Diagnostics are outputs, never a source of world data.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const R=require('./root_bound.cjs');
const S=require('./profile_space.cjs');
const W=require('./wind_binding.cjs');
const T=require('./storm_owner.cjs');
const H=require('./hazard_owner.cjs');
const N=require('./navigation_clock.cjs');
const M=require('./navigation_owner.cjs');
const F=require('./fact_owner.cjs');
const A=require('./address_owner.cjs');
const E=require('./reentry_checks.cjs');
const L=require('./profile_local.cjs');
const J=require('./joined_engine.cjs');
const V=require('./profile_runs.cjs');

function wind(c,d){
    const ref=d['wind-addresses'];
    const raw=c.v.w.blob('wind-regions');
    assert.equal(C.rawHash(raw),ref.sha);
    const {version,year,width,limits,axes,columns,...matched}=d['wind-series-owner'];
    const sky=d['wind-sphere'];
    assert.equal(sky.version,'lab-sphere-conditioned-series-1');
    assert.equal(version,'lab-wind-level-crossings-1');
    assert.equal(year,1440);
    assert.equal(width,40);
    assert.deepEqual(axes,['all','upper','strong','storm']);
    assert.deepEqual(limits,[17.2,24.5]);
    assert.deepEqual(columns,['count','renewed','complete','sharp','left','right','area','peak','possible']);
    assert.deepEqual(matched.signatures,{conditional:sky.arms.conditional.series});
    for(const k of Object.keys(matched))if(!['signatures','fields'].includes(k))
        assert.deepEqual(matched[k],sky[k],k);
    const w=d['wind-lines'];
    assert.equal(w.sha,C.rawHash(c.v.w.blob('line-wind')));
    assert.equal(w.signatures.conditional,sky.arms.conditional.signature);
    assert.equal(w.source,c.receipt.sha);
    assert.equal(w.law,matched.law);
    assert.equal(w.context,matched.context);
    assert.equal(w.innovations,matched.innovations);
    const frame={year,width,limits,axes,columns,worlds:[matched]};
    return {ref,readings:W.bind(c,JSON.parse(raw),ref,frame)};
}

function observations(source){
    const {bound:b,receipts:d}=source;
    const c=b.x.c,{w}=c.v;
    const space=S.space(b,d['profile-footprints']);
    const nav=N.bind(b,space,d['navigation-support'],w.blob('nav-clock'),w.blob('line-wind'));
    const context=T.bind(b,wind(c,d),d['storm-source'],w.blob('storm-expectation'));
    return {space,nav,context};
}

function prepare(source){
    const {bound:b}=source;
    const {space,nav,context}=observations(source);
    const risk=H.project(context);
    const layers=[M.patch(source,space,nav),T.patch(source,context),H.patch(risk),F.patch(b,space),A.patch(b,space)];
    const bound=E.register(source,layers);
    return {bound,control:L.configure(bound,space),nav,context,layers};
}

function execute(out,assess=false){
    const start=performance.now();
    const source=R.boundFrom(out);
    const assembled=performance.now();
    const session=prepare(source);
    const {bound,control}=session;
    const review=assess?require('./root_admission.cjs'):null;
    const admission=assess?review.survey(bound,C.read(join(out,'geography.json'))):null;
    const prepared=performance.now();
    const {result,data}=J.invoke(session);
    const y=result.output;
    const assessment=assess?review.classify(bound,result,data,admission):null;
    const tested=performance.now();
    assert.deepEqual(y.pressureFieldPackage.domains.hydrology,source.projection.hydrology);
    assert.equal(data.packet,source.projection.proof.geometry);
    V.save(out,'root',result,data);
    const report={header:source.bound.header,projection:source.projection.proof,profiles:control.space.receipt,
        used:bound.owner.used,data,report:y.validationReport,
        result:data.exported?{exported:true,bundleBytes:Buffer.byteLength(JSON.stringify(y.exportResult.bundle)),
            keys:Object.keys(y.exportResult.bundle)}:y.exportResult,exportDigest:C.hash(y.exportResult)};
    const archived=performance.now();
    const records={strategy:bound.proof};
    if(assessment){
        Object.assign(records,{admission,assessment});
        if(!data.exported&&!assessment.verified)console.error('Unclassified refusal',assessment.decision);
    }
    if(data.exported)records.world=require('./root_wire.cjs').write(out,bound,report,y.exportResult);
    records.costEngine={version:process.version,assembleMs:assembled-start,prepareMs:prepared-assembled,
        pipelineCheckMs:tested-prepared,writeMs:archived-tested,wireMs:performance.now()-archived,
        maxRSSKiB:process.resourceUsage().maxRSS};
    for(const [k,v] of Object.entries(records))
        fs.writeFileSync(join(out,k+'.json'),JSON.stringify(v,null,1)+'\n');
    return report;
}
if(require.main===module)console.log(JSON.stringify(execute(process.argv[2],process.argv[3]==='--assess')));
module.exports={wind,observations,prepare,execute};
