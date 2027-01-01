'use strict';
// Deliberately separate regression oracle. Never imported by the single-root path.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const R=require('./root_bound.cjs');
const E=require('./root_engine.cjs');
const W=require('./root_records.cjs');
const S=require('./strategy_binding.cjs');
const P=require('./profile_space.cjs');

const get=(d,k)=>JSON.parse(fs.readFileSync(join(d,k+'.json')));
function tests(out,archive,i){
    const source=R.boundFrom(out);
    const {bound,receipts:d}=source;
    const {g,x,header:h}=bound;
    const f=E.prepare(source);
    const rejected=[];
    function fail(name,call){
        assert.throws(call);
        rejected.push(name);
    }
    const check=S.gate(bound);
    const foreign={...bound.proof,streams:bound.proof.W};
    fail('different streams',()=>check(g,foreign));
    const u=structuredClone(g);
    u.climateBands[0].climateBandId='absent';
    fail('unbound climate band',()=>check(u,bound.proof));
    const calendar=structuredClone(g);
    calendar.marineRouteSurvey.origin.clock=bound.proof.W;
    fail('changed route clock',()=>check(calendar,bound.proof));
    for(const k of ['riverBasins','strategicRegions','environmentalCoverage','validationReport']){
        const partial={...g};
        delete partial[k];
        fail('missing '+k,()=>check(partial,bound.proof));
    }
    const rock=get(out,'solid'),air=get(out,'climate'),records=get(out,'records');
    fail('other world',()=>W.reopen(out,{...rock,seed:(rock.seed^1)>>>0},air,records));
    for(const [stage,k] of [['wind-sphere','context'],['wind-series-owner','stream'],
        ['wind-series-owner','W'],['wind-series-owner','width'],['wind-lines','innovations'],
        ['wind-lines','source'],['wind-addresses','sha']]){
        const v={...d,[stage]:{...d[stage],[k]:null}};
        fail(stage+'.'+k,()=>E.wind(x.c,v));
    }
    assert(check(g,bound.proof).intake.isValid);
    const result={seed:h.seed,header:h,receiptCount:R.stages.length,rejected,
        physical:C.hash(d),sameRoot:{streams:h.streams,W:h.W,origin:h.origin},
        entries:f.control.space.receipt.total,profiles:f.control.space.receipt.derivation,
        wind:C.hash([...f.context.entries]),navigation:f.nav.intervals.size};
    if(archive){
        const old=S.load(archive,i);
        assert.equal(old.header.seed,h.seed);
        const measurements=q=>{
            const {marineRouteSurvey:{origin,...survey},...rest}=q;
            return {survey,rest};
        };
        assert.deepEqual(measurements(old.g),measurements(g));
        const diff=Object.keys(h).filter(k=>C.hash(h[k])!==C.hash(old.header[k]));
        assert.deepEqual(diff,['i','parent','edge','packet']);
        const prior=P.load(old);
        assert.equal(prior.receipt.derivation,result.profiles);
        const expected=require('./evidence/wind-sphere.json').find(v=>v.i===i);
        const sky=d['wind-sphere'];
        for(const k of ['law','innovations','origin','W','streams','context','clock','coordinates'])
            assert.equal(sky[k],expected[k]);
        for(const k of ['series','signature'])assert.equal(sky.arms.conditional[k],expected.arms.conditional[k]);
        const data=(x,k)=>JSON.parse(x.c.v.w.blob(k));
        for(const [name,field] of [['wind-regions','regions'],['storm-expectation','sums'],['nav-clock','records'],
                ['site','data'],['supply','primary'],['horizon','rise'],['footprints','groups']])
            assert.deepEqual(data(old.x,name)[field],data(x,name)[field]);
        assert.deepEqual(data(old.x,'line-wind').lines.conditional,data(x,'line-wind').lines.conditional);
        result.paired={index:i,packet:old.header.packet,headerDifferences:diff,common:C.hash(measurements(g)),
            wind:sky.arms.conditional,oldOrigin:old.g.marineRouteSurvey.origin,newOrigin:g.marineRouteSurvey.origin};
    }
    return result;
}
if(require.main===module){
    const [out,archive,i]=process.argv.slice(2);
    console.log(JSON.stringify(tests(out,archive,+i),null,1));
}
module.exports={tests};
