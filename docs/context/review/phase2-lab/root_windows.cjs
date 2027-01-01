'use strict';
// Half-open spans within one model year. Touching edges have zero duration.
// A direct opening without a model gale says nothing about unrelated hazards.
const assert=require('node:assert/strict');
const M=require('./route_metric.cjs');
const N=require('./navigation_clock.cjs');

function intervals(list,year){
    assert(Number.isSafeInteger(year)&&year>0);
    const runs=[];
    let duration=0,longest=0;
    for(const [a,b] of list){
        assert(Number.isSafeInteger(a)&&Number.isSafeInteger(b)&&a>=0&&a<b&&b<=year);
        const last=runs.at(-1);
        assert(!last||a>=last[1],'overlapping or reversed observations');
        if(last&&a===last[1])last[1]=b;
        else runs.push([a,b]);
        duration+=b-a;
        longest=Math.max(longest,b-runs.at(-1)[0]);
    }
    return {runs,duration,longest,count:runs.length,left:runs[0]?.[0]===0,right:runs.at(-1)?.[1]===year};
}
function except(a,b,year){
    const rows=[];
    let i=0;
    for(const [first,end]of a.runs){
        let start=first;
        while(i<b.count&&b.runs[i][1]<=start)i++;
        for(let j=i;j<b.count&&b.runs[j][0]<end;j++){
            const [low,high]=b.runs[j];
            if(start<low)rows.push([start,low]);
            start=Math.max(start,high);
            if(start>=end)break;
        }
        if(start<end)rows.push([start,end]);
    }
    return intervals(rows,year);
}
function ledger(clock,ticks,slots){
    assert.equal(clock.version,N.version);
    assert.deepEqual(clock.levels,[17.2,24.5]);
    assert.equal(clock.observedSlots.length,2);
    const year=ticks/4*slots;
    const all=intervals([[0,year]],year);
    function open(value){
        M.readClock(value,ticks);
        const r=intervals(value.windows.map(([a,b])=>[a*slots/4,b*slots/4]),year);
        assert.equal(r.duration,value.steps*slots/4);
        return r;
    }
    const direct=open(clock.direct),network=open(clock.network);
    assert.equal(except(direct,network,year).duration,0);
    const [strong,storm]=clock.observedSlots.map((hits,j)=>{
        const stats=N.observed(clock.direct,hits,ticks,slots);
        assert.deepEqual(stats,j?clock.storm:clock.strong);
        const exposure=intervals(hits.map(t=>[t*ticks/4,(t+1)*ticks/4]),year);
        const below=except(all,exposure,year);
        const usable=except(direct,exposure,year);
        assert.equal(stats.usable,usable.duration);
        assert.equal(stats.longest,usable.longest);
        assert.equal(exposure.duration+below.duration,year);
        return {level:clock.levels[j],exposure,below,usable};
    });
    assert.equal(except(storm.exposure,strong.exposure,year).duration,0);
    return {year,scale:'fraction_of_360_day_year',source:clock.source,calendar:clock.calendar,
        direct,network,strong,storm};
}
module.exports={ledger,intervals,except};
