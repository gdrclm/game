'use strict';
// A separate root-bound interpretation. Does not write into historical packages.
const assert=require('node:assert/strict');
const {index,owner,hash}=require('./carriers.cjs');
const {names,createMeasuredOwner}=require('../atlas5/water5.cjs');
const pressure=owner('phase2/pressure/index.js',
    'HYDROLOGY_BURDEN_CONTRAST_POLICY,applyThresholdContrast,roundValue,buildHydrologyScoreEntry');
const previous=createMeasuredOwner(pressure);
const P=pressure.HYDROLOGY_BURDEN_CONTRAST_POLICY;
const total=a=>a.reduce((u,v)=>u+v,0);
const int=x=>Number.isSafeInteger(x)&&x>=0;
const prob=x=>Number.isFinite(x)&&x>=0&&x<=1;
const close=(x,y)=>Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x-y)<=2e-11*Math.max(Math.abs(x),Math.abs(y),1e-80);
const VERSION='water-fields-1';
const measures=['dry','anyLocal','locallyBacked','bank','renewed','paths','newPaths','flowing','opportunity',
    'exchanged','positive','unmet','exposed','drought','rain','thaw','snowEnd','exit','exitWarm','exitRenewed'];

function check(r,n) {
    const {cells,variation}=r;
    assert(int(n)&&n>0&&int(cells)&&cells>0&&int(cells*4*n)&&prob(variation));
    assert.deepEqual(Object.keys(r).sort(),[...measures,'id','cells','variation'].sort());
    for(const k of measures) {
        const a=r[k];
        assert(Array.isArray(a)&&a.length===4&&a.every(x=>Number.isFinite(x)&&x>=0),k);
    }
    for(let i=0;i<4;i++) {
        const [dry,any,local,bank,renewed,paths,newPaths,flowing,D,E,positive,unmet,exposed,drought,
                rain,thaw,snow,exit,warm,backed]=measures.map(k=>r[k][i]);
        assert([dry,any,local,bank,renewed,paths,newPaths,flowing,positive,exposed].every(int));
        assert(paths<=n*cells&&paths<=dry&&dry<=n*cells&&newPaths<=paths&&newPaths>=renewed);
        assert(any<=paths&&local<=any&&bank<=local&&renewed<=local&&local<=bank+renewed);
        assert(renewed<=flowing&&flowing<=any&&any<=flowing+bank&&any-local<=flowing-renewed);
        assert(positive<=cells&&exposed<=positive&&unmet<=positive&&drought<=exposed);
        assert((D>0)===(positive>0)&&E<=D&&backed<=warm&&warm<=exit);
        assert(exposed<=Math.floor(dry/n));
        if(D===0)assert(unmet===0&&drought===0);
        if(positive&&E===0)assert.equal(unmet,positive);
        if(positive&&rain+thaw===0)assert.equal(drought,exposed);
        assert(Number.isFinite(rain+thaw+snow+warm));
    }
    const dry=total(r.dry)/(4*n*cells);
    assert(variation<=4*dry*(1-dry)+1e-12);
}

function bind(r,b,obs,world,coverage){
    const {areaM2,dt,steps}=world;
    assert(r.id===b.riverBasinId&&obs.id===r.id&&r.cells===obs.cells&&obs.cells===coverage.riverBasins[r.id].landCellCount);
    assert(close(areaM2*r.cells,obs.areaM2)&&close(dt,obs.stepSeconds)&&4*steps===obs.steps&&close(dt*steps,90*86400));
    check(r,steps);
    previous(obs,b); // Preserve the earlier dimensional and reference checks in full.
    for(const [a,k] of [['dry','dryCellSeconds'],['anyLocal','localSeconds'],['paths','reachableSeconds'],
                        ['flowing','flowSeconds'],['bank','bankSeconds']])
        assert(close(total(r[a])*dt,obs[k]),a);
    for(const [a,k] of [['opportunity','opportunityKg'],['exchanged','exchangedKg'],['exit','outletKg'],
                        ['exitWarm','outletWarmKg'],['exitRenewed','renewalWarmKg']])
        assert(close(total(r[a])*areaM2,obs[k]),a);
    assert(close(r.variation,obs.lakeVariation)&&close(r.snowEnd[3]*areaM2,obs.coldEndKg));
}

function calibrate(raw,b){
    assert([3,4].includes(raw.length)&&raw.every(prob));
    const brittle=b.basinType.includes('endorheic')||b.basinContinuity<.45;
    const stable=b.basinType.includes('exorheic')&&b.terminalSeaRegionIds.length>0&&b.basinContinuity>.62;
    const policy=[
        [P.reliabilityThreshold,brittle?P.brittleExponent:P.stableExponent],
        [P.stressThreshold,brittle?P.brittleExponent:P.contrastExponent],
        [P.droughtThreshold,brittle?P.brittleExponent:P.contrastExponent],
        [P.floodThreshold,stable&&!b.basinType.includes('deltaic')?P.stableExponent:P.contrastExponent]
    ];
    const values=raw.map((v,j)=>pressure.roundValue(pressure.applyThresholdContrast(v,...policy[j])));
    assert(values.every(prob));
    return values;
}

function measure(r,b,n) {
    check(r,n);
    const quarter=r.dry.map((count,j)=>[ (count-r.locallyBacked[j])/(n*r.cells),
        r.unmet[j]/r.cells,r.drought[j]/r.cells ]);
    const numerator=[total(r.dry)-total(r.locallyBacked),total(r.unmet),total(r.drought),r.variation*r.cells];
    const weight=[4*r.cells*n,4*r.cells,4*r.cells,r.cells];
    const exposure=[total(r.dry),total(r.positive),total(r.exposed),r.cells];
    const raw=numerator.map((v,k)=>v/weight[k]);
    const conditional=numerator.map((v,k)=>exposure[k]?v/exposure[k]:null);
    assert(raw.every(prob)&&conditional.every(x=>x===null||prob(x)));
    const values=calibrate(raw,b);
    return {id:r.id,quarter,numerator,exposure,weight,conditional,raw,values};
}

function interpret(data,coverage) {
    const {groups:g,streams,support:w,measured}=data;
    assert.equal(w.version,VERSION);
    const table=index(w.rows,'id');
    const observed=index(measured,'id');
    const basins=index(g.riverBasins,'riverBasinId');
    assert.equal(basins.size,table.size);
    assert.equal(observed.size,table.size);
    const decisions=g.riverBasins.map(b=>{
        const r=table.get(b.riverBasinId);
        assert(r);
        bind(r,b,observed.get(r.id),w,coverage);
        return measure(r,b,w.steps);
    });
    const domain={};
    for(const [j,key] of names.entries()){
        const perBasinScores=g.riverBasins.map((b,k)=>{
            const item=decisions[k];
            const base=pressure.buildHydrologyScoreEntry(b,key,item.values[j]);
            // Retain original area and drainage references. Additional raw inputs stay in the separately bound ledger.
            return base;
        });
        const values=perBasinScores.map(x=>x.value);
        domain[key]={type:'phase2ScalarField',fieldId:key,domainId:'hydrology',ownership:'pressure',
            deterministic:true,derivationMode:VERSION,sourceRecordType:'riverBasins',
            sourceFieldIds:['basinType','basinContinuity','terminalSeaRegionIds'],supportRecordTypes:['riverBasins'],
            supportFieldIds:[['dry','locallyBacked'],['opportunity','exchanged','unmet'],
                ['exposed','drought','rain','thaw'],['variation']][j],hydrologyGenerationRebuilt:false,
            mixesTimingSemantics:false,contrastPolicy:P.policyId,deterministicSeedUsed:streams.pressureSeed,
            description:'Exposed natural burden at the recorded basin over 360 days, '+key+'.',
            perBasinScores,summary:{recordCount:values.length,mean:pressure.roundValue(total(values)/values.length),
                   min:Math.min(...values),max:Math.max(...values)}};
    }
    return {domain,decisions,ledger:hash(decisions)};
}

module.exports={VERSION,names,check,bind,measure,interpret,total,P,calibrate};
