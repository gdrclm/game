'use strict';
// A six-hour wind observation and a lane tick share exact integer endpoints
// in the common denominator below. No re-sampling or joining across year ends.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const {sum}=require('./site_binding.cjs');
const version='lab-route-weather-slots-1';
function observed(window,hits,ticks,slots){
    M.readClock(window,ticks);
    assert(Number.isSafeInteger(slots)&&slots>=4&&slots%4===0);
    const slot=ticks/4,step=slots/4,year=slot*slots;
    const exposed=[0,0,0,0];
    const on=new Set(hits);
    assert(Number.isSafeInteger(year)&&on.size===hits.length);
    assert(hits.every((a,k)=>Number.isInteger(a)&&a>=0&&a<slots&&(!k||a>hits[k-1])));
    let usable=0,longest=0;
    for(const [a,b] of window.windows){
        let run=0;
        for(let i=a*step;i<b*step;){
            const s=Math.floor(i/slot);
            const end=Math.min(b*step,(s+1)*slot);
            const dt=end-i;
            if(on.has(s)){
                exposed[Math.floor(s/step)]+=dt;
                run=0;
            }else{
                usable+=dt;
                run+=dt;
                longest=Math.max(longest,run);
            }
            i=end;
        }
    }
    const available=window.steps*step;
    assert.equal(usable+sum(exposed),available);
    assert(longest<=window.longest*step&&longest<=usable&&available<=year);
    return {year,available,exposed,usable,longest};
}
function values(q){
    const {available,year,usable,longest}=q;
    assert(year>0&&longest>=0&&longest<=usable&&usable<=available&&available<=year);
    return {navigationWindowReliability:usable/year,blockedIntervalFrequency:(year-available)/year,
        safeRouteIntervalStrength:longest/year};
}
function compareMetrics(window,record,line,ticks,slots){
    assert.equal(record.id,line.id);
    assert.equal(record.hits.length,2);
    assert.equal(record.marine.length,line.cells);
    assert(record.hits[1].every(k=>record.hits[0].includes(k)));
    const items=record.hits.map((hits,j)=>{
        const stats=line.metrics[j];
        const q=observed(window,hits,ticks,slots);
        assert.equal(q.available,stats.stepUnits);
        assert.equal(hits.length,stats.slots);
        assert.equal(stats.level,[17.2,24.5][j]);
        const hours=24/ticks;
        M.close(sum(q.exposed)*hours,stats.exposedHours);
        M.close(q.available*hours,stats.openHours);
        for(let k=0;k<4;k++){
            M.close(q.exposed[k]*hours,stats.exposure[k]);
            M.close(window.quarters[k]*slots/4*hours,stats.quarters[k]);
        }
        return q;
    });
    assert(items[1].usable>=items[0].usable&&items[1].longest>=items[0].longest);
    return items;
}
function bind(bound,space,ref,hits,lines){
    const {c}=bound.x,{w}=c.v;
    assert.equal(C.rawHash(hits),ref.sha);
    assert.equal(C.rawHash(lines),ref.source);
    const raw=JSON.parse(hits),rows=JSON.parse(lines);
    assert.equal(raw.version,version);
    for(const k of Object.keys(raw))if(k!=='records')assert.deepEqual(raw[k],ref[k]);
    for(const k of ['i','seed','W','streams','physical','calendar','routes'])assert.equal(raw[k],rows[k],k);
    assert.equal(raw.wind,rows.signatures.conditional);
    assert.equal(raw.physical,bound.header.origin);
    assert.equal(raw.seed,bound.header.seed);
    assert.equal(raw.W,bound.header.W);
    assert.equal(raw.streams,bound.header.streams);
    assert.equal(raw.ticks,c.axes.ticks);
    assert.equal(raw.routes,C.rawHash(w.blob('routes')));
    assert.equal(raw.calendar,c.axes.active);
    assert.equal(raw.slots,1440);
    assert.equal(raw.perQuarter,360);
    assert.deepEqual(raw.levels,[17.2,24.5]);
    const records=C.index(raw.records,'id'),measure=C.index(rows.lines.conditional,'id');
    for(const v of [records,measure])assert.equal(v.size,space.routes.size);
    const intervals=new Map();
    for(const [id,p] of space.routes){
        const {row,sea}=p;
        const data=records.get(id),line=measure.get(id);
        assert.deepEqual(data.marine,sea.map(a=>a[0]).sort((a,b)=>a-b));
        M.close(line.km,row.wetKm);
        assert.deepEqual(row.window,p.trace.window);
        M.contained(row.window,row.reachable,raw.ticks);
        const [strong,storm]=compareMetrics(row.window,data,line,raw.ticks,raw.slots);
        const clock={version,source:ref.sha,direct:row.window,network:row.reachable,
            strong,storm,levels:raw.levels,observedSlots:data.hits,calendar:raw.calendar};
        intervals.set(id,{clock,scores:values(strong)});
    }
    return {intervals,ref};
}
function load(bound,space){
    const {w}=bound.x.c.v;
    const ref=require('./evidence/navigation-support.json').worlds.find(x=>x.i===bound.header.i);
    return bind(bound,space,ref,w.blob('nav-clock'),w.blob('line-wind'));
}
module.exports={load,bind,observed,values,compareMetrics,version};
