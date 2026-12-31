'use strict';
// A physically observed model year is an input to timing, not an estimate of
// the long-run return rate. Keep conditional quantities separate.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const W=require('./wind_binding.cjs');
const {changed}=require('./recovery_owner.cjs');
const {close}=require('./route_metric.cjs');
const version='lab-year-onset-support-1';
const fields=['stormCadence','stormBurstClustering','calmToStormTransitionSharpness'];
function measured(signals,cells){
    assert(Number.isSafeInteger(cells)&&cells>0);
    const {rise,renewed,full,sharp,left,right,amount,peak,possible}=signals;
    const source=W.ratios([rise,renewed,full,sharp,left,right,amount,peak,possible],cells,3);
    const opportunities=(1440-40)/2*cells;
    assert(amount<=1440*cells&&rise+left<=amount&&right<=rise+left&&full<=opportunities);
    assert(rise===0?sharp===0:sharp>0);
    // Each observed upward crossing requires a previous sample below threshold.
    // Count repeated transitions only inside the complete 40-slot lookback.
    // A year with no crossing has no observed jump. Conditional magnitude is undefined.
    const scores=[rise/possible,renewed/opportunities,rise?sharp/rise:0];
    assert(scores.every(v=>Number.isFinite(v)&&v>=0&&v<=1));
    return {scores:Object.fromEntries(fields.map((k,j)=>[k,scores[j]])),
        observed:{cells,slots:1440,width:40,level:24.5,possible,opportunities,rise,full,renewed,
            hours:6*amount,peakCells:peak,left,right,jumps:sharp,
            conditionalRepeat:source.levels[1],conditionalJump:source.levels[2]}};
}
function bind(bound,wind,ref,raw){
    const {header:h}=bound;
    assert.equal(C.rawHash(raw),ref.sha);
    assert.equal(ref.seed,h.seed);
    assert.equal(ref.version,version);
    const q=JSON.parse(raw);
    for(const k of Object.keys(q))if(!['sums','ids'].includes(k))assert.deepEqual(q[k],ref[k]);
    for(const [a,b] of Object.entries({i:'i',seed:'seed',physical:'origin',mask:'certificate',
        wind:'fields',clock:'clock',law:'law',coordinates:'coordinates',streams:'streams',W:'W'}))
        assert.equal(q[a],wind.ref[b],a);
    assert.equal(q.threshold,24.5);
    assert.deepEqual(wind.ref.axes,['all','upper','strong','storm']);
    assert.equal(wind.ref.width,40);
    assert.equal(wind.ref.slots,1440);
    assert.equal(wind.ref.hours,6);
    assert.deepEqual(wind.ref.limits,[17.2,24.5]);
    const {climate}=wind.readings;
    assert.deepEqual(q.ids.map(j=>'band_'+j),[...climate.keys()]);
    assert.equal(q.sums.length,climate.size);
    assert.deepEqual(q.keys,['starts','hours','supportedStarts','supportedHours','supportSteps']);
    let total=0;
    const entries=new Map(q.ids.map((v,j)=>{
        const id='band_'+v;
        const row=climate.get(id);
        const data=measured(row.signals[3],row.cells);
        const support=W.confidence(['hours','outside','starts','full','renewed','local'].map(k=>row.trust[1][k]),row.signals[3]);
        assert.deepEqual(support,row.trust[1]);
        const values=q.sums[j];
        assert(values.length===q.keys.length&&values.every(x=>Number.isFinite(x)&&x>=0));
        const [starts,hours,inside,local,pairs]=values;
        assert(inside<=starts+1e-10&&local<=hours+1e-10&&pairs<=1439*row.cells&&Number.isSafeInteger(pairs));
        if(row.signals[3].amount)assert(hours>0);
        if(data.observed.rise)assert(starts>0);
        if(support.starts)assert(inside>0);
        total+=starts;
        return [id,{...data,support,expected:values}];
    }));
    close(total,ref.summary.sum);
    return {entries,ref,wind};
}
function load(bound){
    const {c}=bound.x;
    const ref=require('./evidence/storm-source.json').worlds.find(x=>x.i===bound.header.i);
    return bind(bound,W.load(c),ref,c.v.w.blob('storm-expectation'));
}
function patch(source,context){
    const {x,g}=source.bound;
    const {entries,ref}=context;
    const expected=C.hash(x.p.createPhase2InputBundle({macroGeographyPackage:g}));
    const used={calls:0};
    const api=Object.freeze({
        check(input,seed){
            assert.equal(seed,x.c.v.w.streams.rhythmSeed);
            const {phase2InputBundle,inputBundle}=input;
            assert.equal(C.hash(inputBundle??phase2InputBundle),expected,'wrong weather context');
            if(phase2InputBundle&&inputBundle&&inputBundle!==phase2InputBundle)
                assert.equal(C.hash(phase2InputBundle),expected);
            used.calls++;
        },
        row(id,k){
            const q=entries.get(id);
            assert(q&&Object.hasOwn(q.scores,k));
            return {score:q.scores[k],snapshot:{observed:q.observed,source:ref.sha,support:q.support,
                expected:Object.fromEntries(ref.keys.map((name,j)=>[name,q.expected[j]]))}};
        }
    });
    function apply(file,text){
        if(file!=='phase2/rhythm/index.js')return text;
        const marker='return createStormCadenceInterpreterOutputSkeleton({';
        text=changed(text,marker,'yearStorm.check(input,deterministicSeed);\n                '+marker);
        const a=text.indexOf('timingContextSnapshot: Object.freeze({',text.indexOf('function buildStormCadenceScoreEntry('));
        const b=text.indexOf('\n            })',a);
        assert(a>0&&b>a&&text.slice(a,b).includes('monsoonPulse'));
        text=text.slice(0,a)+'timingContextSnapshot: Object.freeze(signals)'+text.slice(b+'\n            })'.length);
        text=changed(text,'const signals = inferStormCadenceSignals(climateBand, seaRegionIndex);',
            'const {score,snapshot} = yearStorm.row(climateBand.climateBandId,signalKey);');
        text=changed(text,'return buildStormCadenceScoreEntry(climateBand, signalKey, signals[signalKey], signals);',
            'return buildStormCadenceScoreEntry(climateBand,signalKey,score,snapshot);');
        text=changed(text,"derivationMode: 'coarse_climate_and_sea_timing_interpretation'",
            "derivationMode: 'model_year_storm_onsets_and_complete_repeats'");
        const m=text.indexOf('supportRecordTypes:',text.indexOf('function buildStormCadenceRhythmField('));
        const n=text.indexOf('rebuildsHazardGeneration:',m);
        assert(m>0&&n>m&&text.slice(m,n).includes("'basinType'"));
        text=text.slice(0,m)+[
            "supportRecordTypes: Object.freeze(['seaRegions']),",
            "sourceFieldIds: Object.freeze(['climateBandId','humidityBias','seasonalityBias']),",
            "supportFieldIds: Object.freeze(['observed','support','expected']),"
        ].join('\n            ')+'\n            '+text.slice(n);
        const policy='contrastPolicy: STORM_CADENCE_TIMING_POLICY.policyId';
        assert.equal(text.split(policy).length,3);
        text=text.replaceAll(policy,"contrastPolicy: 'measuredYearStormTransitions'");
        assert.equal(text.split('implemented_coarse_storm_cadence_interpretation').length,3);
        text=text.replaceAll('implemented_coarse_storm_cadence_interpretation','observed_storm_cadence_interpretation');
        text=changed(text,'Coarse storm recurrence timing from completed climate and sea truth only.',
            'Count of observed in-year storm onsets per available onset opportunity.');
        text=changed(text,'Coarse grouped storm-burst timing from completed climate and sea truth only.',
            'Concentration of repeated onsets in the complete lookback part of the observed year.');
        return changed(text,'Coarse calm-to-storm transition timing from completed climate and sea truth only.',
            'Observed normalized pressure rise at storm onset. Conditional magnitude is retained separately.');
    }
    return {name:'yearStorm',api,apply,used};
}
function prepare(source,more=[]){
    const context=load(source.bound);
    const owner=patch(source,context);
    return {...require('./navigation_owner.cjs').prepare(source,[owner,...more]),
        weather:{context,owner}};
}
module.exports={load,patch,bind,prepare,measured,version,fields};
