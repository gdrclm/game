'use strict';
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const V=require('./profile_runs.cjs');
const K=require('./recovery_checks.cjs');
const N=require('./navigation_clock.cjs');
const M=require('./route_metric.cjs');
const A=require('./navigation_owner.cjs');
const {join}=require('node:path');
function toy(){
    // Exhaust both co-prime subclocks against a fine-grid oracle.
    let compared=0;
    for(const [ticks,slots] of [[4,8],[8,4],[4,12],[12,4],[8,8]]){
        for(let mask=0;mask<2**ticks;mask++){
            const row=M.clock(Buffer.from([mask&255,mask>>>8]).subarray(0,Math.ceil(ticks/8)),ticks);
            for(let w=0;w<2**slots;w++){
                const bits=Array.from({length:slots},(_,j)=>j).filter(j=>w&(1<<j));
                const a=N.observed(row,bits,ticks,slots);
                let used=0,run=0,longest=0;
                for(let j=0;j<a.year;j++){
                    const open=mask&(1<<Math.floor(4*j/slots));
                    const gale=w&(1<<Math.floor(4*j/ticks));
                    if(open&&!gale){used++;run++;longest=Math.max(longest,run);}
                    else run=0;
                }
                assert.equal(a.usable,used);
                assert.equal(a.longest,longest);
                compared++;
            }
        }
    }
    const mask=M.clock(Buffer.from([15]),8);
    const measure=(a,hits)=>N.values(N.observed(a,hits,8,8));
    const clear=measure(mask,[]),outside=measure(mask,[4,5,6]),hit=measure(mask,[1]);
    const split=measure(M.clock(Buffer.from([0b11000011]),8),[]);
    assert.deepEqual(clear,outside);
    assert.deepEqual(clear,{navigationWindowReliability:.5,blockedIntervalFrequency:.5,safeRouteIntervalStrength:.5});
    assert.equal(hit.blockedIntervalFrequency,clear.blockedIntervalFrequency);
    assert.equal(hit.navigationWindowReliability,.375);
    assert.equal(split.navigationWindowReliability,.5);
    assert.equal(split.safeRouteIntervalStrength,.25);
    for(const hits of [[-1],[8],[1,1],[5,4],[.5]])assert.throws(()=>measure(mask,hits));
    assert.throws(()=>measure({...mask,steps:6},[]));
    return {compared,clear,hit,split,outside,negative:6};
}
function site(out,i){
    const source=K.load(out,i);
    const t=A.prepare(source);
    const {bound,control,nav,owner}=t;
    const {x}=bound;
    const {rhythmSeed}=x.c.v.w.streams;
    const previous=require(join(out,'profile-reentry-'+i+'.json'));
    const read=k=>V.read(out,previous,k,'reentry');
    const before=read('environmentalRhythmPackage');
    const input={inputBundle:control.input,phase2InputBundle:control.input,phase2RecordBindingLayer:control.binding};
    const api=x.p.createNavigationWindowGenerator({deterministicSeed:rhythmSeed});
    const y=api.run(input).domain;
    const n=nav.intervals.size;
    assert.equal(owner.used.calls,1);
    assert.equal(owner.used.rows,3*n);
    const rows=[];
    for(const [id,q] of nav.intervals){
        const {clock,scores}=q,old={},updated={};
        for(const [k,d] of Object.entries(y)){
            const at=domain=>domain[k].perRouteScores.find(p=>p.recordId===id);
            const a=at(before.domains.navigation),b=at(y);
            const {coarse,coarsePath,value,clock:proof,...raw}=b.pathTiming;
            assert.deepEqual(proof,clock);
            assert.deepEqual(a,{...b,value:coarse,pathTiming:{...raw,value:coarsePath}});
            assert.equal(value,b.value);
            assert(Math.abs(value-scores[k])<=5.001e-7);
            old[k]=a.value;updated[k]=b.value;
        }
        const {direct,network,strong,storm}=clock;
        assert(direct.steps<=network.steps&&strong.usable<=storm.usable);
        const closed=strong.available<strong.year;
        assert.equal(updated.blockedIntervalFrequency>0,closed);
        assert(updated.safeRouteIntervalStrength<=updated.navigationWindowReliability);
        rows.push({id,direct:direct.steps,network:network.steps,closed,gale:strong.available-strong.usable,
            storm:storm.available-storm.usable,longest:strong.longest,old,updated});
    }
    const calls=owner.api.bind(input,rhythmSeed);
    const a=x.p.bindMacroRouteCarriers(source.bound.g.macroRoutes,control.binding)[0];
    calls(a,"blockedIntervalFrequency");
    assert.throws(()=>calls({...a,through:['invalid']},'blockedIntervalFrequency'),'wrong trace');
    assert.throws(()=>owner.api.bind(input,rhythmSeed^1));
    assert.throws(()=>owner.api.bind({...input,inputBundle:{}},rhythmSeed));
    const {w}=x.c.v;
    const aggregate=w.blob('line-wind'),hits=w.blob('nav-clock');
    const bind=(ref,h,l)=>N.bind(bound,control.space,ref,h,l);
    assert.throws(()=>bind(nav.ref,hits,Buffer.from('{}')));
    const altered=JSON.parse(hits);
    altered.records[0].marine[0]=-1;
    const tampered=Buffer.from(JSON.stringify(altered));
    assert.throws(()=>bind({...nav.ref,sha:C.rawHash(tampered)},tampered,aggregate));
    const replay=api.run(input).domain;
    assert.deepEqual(replay,y);
    const fields=Object.fromEntries(Object.entries(y).map(([k,v])=>[k,v.summary.mean]));
    return {seed:previous.seed,i,mask:nav.ref.sha,ticks:nav.ref.ticks,slots:nav.ref.slots,negative:5,
        input:C.hash(input.inputBundle),hash:C.hash(y),n,closed:rows.filter(v=>v.closed).length,
        exposed:rows.filter(v=>v.gale>0).length,fields,rows};
}
if(require.main===module){
    const [out,...sites]=process.argv.slice(2);
    console.log(JSON.stringify({toy:toy(),worlds:sites.map(k=>site(out,+k))},null,1));
}
module.exports={toy,site};
