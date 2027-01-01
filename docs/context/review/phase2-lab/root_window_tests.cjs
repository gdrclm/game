'use strict';
const assert=require('node:assert/strict');
const M=require('./route_metric.cjs');
const N=require('./navigation_clock.cjs');
const R=require('./root_windows.cjs');
const H=require('./root_projection.cjs');
function clock(n,h,g,ticks,slots){
    const direct=M.clock(Buffer.from([n]),ticks);
    const network=M.clock(Buffer.from([255]),ticks);
    const hits=bits=>Array.from({length:slots},(_,i)=>i).filter(i=>(bits>>i)&1);
    const observedSlots=[hits(h),hits(g)];
    return {version:N.version,direct,network,levels:[17.2,24.5],observedSlots,
        strong:N.observed(direct,observedSlots[0],ticks,slots),
        storm:N.observed(direct,observedSlots[1],ticks,slots)};
}
function check(){
    let tested=0;
    for(const [ticks,slots]of [[4,8],[8,4]]){
        const year=ticks*slots/4;
        for(let mask=0;mask<2**ticks;mask++)for(let wind=0;wind<2**slots;wind++){
            const item=clock(mask,wind,wind&85,ticks,slots);
            const ledger=R.ledger(item,ticks,slots);
            for(const [field,w]of [[ledger.strong,wind],[ledger.storm,wind&85]]){
                const values=Array.from({length:year},(_,j)=>
                    ((mask>>Math.floor(j*4/slots))&1)&&!((w>>Math.floor(j*4/ticks))&1)?1:0);
                assert.deepEqual(field.usable,Moments(values));
            }
            tested++;
        }
    }
    const zero=H.shifts([1,36,0,0,0,0]);
    assert.equal(zero.rmsChange,0);
    assert.equal(zero.scopedRmsChange,null);
    assert.throws(()=>H.shifts([1,36,1,1,1,1]));
    assert.throws(()=>R.intervals([[1,4],[3,6]],12));
    assert.throws(()=>R.intervals([[0,40]],39));
    assert.throws(()=>R.ledger(clock(9,0,1,4,8),4,8));
    const a=clock(9,0,0,4,8);
    assert.equal(R.ledger(a,4,8).direct.count,2);
    a.network=M.clock(Buffer.alloc(1),4);
    assert.throws(()=>R.ledger(a,4,8));
    const b=clock(4,3,2,4,8);
    b.strong.usable++;
    assert.throws(()=>R.ledger(b,4,8));
    const all=R.intervals([[0,36]],36);
    const x={year:36,direct:all,strong:{usable:all},storm:{usable:all}};
    const flags=Array(32768).fill(0);
    flags[0]=2**35+1;
    flags[1]=1;
    flags[2]=2**34;
    const envelope=H.coverage(x,[[0,5],[1,8]],flags);
    assert.deepEqual(envelope.allInScope.runs,[[1,35]]);
    assert.equal(envelope.outsideKm[0],13);
    assert.equal(envelope.outsideKm[35],5);
    assert.equal(envelope.outsideKm[34],0);
    flags[0]=2**36;
    assert.throws(()=>H.coverage(x,[[0,7]],flags));
    return {tested,perClock:2,negative:7};
}
function Moments(values){
    const runs=[...values.join('').matchAll(/1+/g)].map(t=>[t.index,t.index+t[0].length]);
    return {runs,duration:values.reduce((s,n)=>s+n,0),longest:Math.max(0,...runs.map(([a,b])=>b-a)),
        count:runs.length,left:!!values[0],right:!!values.at(-1)};
}
if(require.main===module)console.log(JSON.stringify(check()));
module.exports={check};
