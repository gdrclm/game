'use strict';
// A reset of attribution is not a measured loss of connectivity. Do not invent flow at an unobserved time.
const assert=require('node:assert/strict');
const M=require('./route_metric.cjs');
const {sum}=require('./site_binding.cjs');

function evidence(open,renewal,n){
    const road=M.readClock(open,n),water=M.readClock(renewal,n);
    assert(water.every((v,k)=>(v&~road[k])===0),'water observation outside the service clock');
    let best=0,seen=0;
    for(const [a,b] of open.windows){
        let count=0;
        for(let i=a;i<b;++i)count+=(water[i>>>3]>>>(i%8))&1;
        seen+=count;
        best=Math.max(best,count);
    }
    assert.equal(seen,renewal.steps);
    assert(renewal.longest<=best&&best<=Math.min(open.longest,renewal.steps));
    return best;
}
function service(group,n){
    const rows=group.pairs.map(v=>evidence(v.windows,v.renewal,n));
    return sum(rows)/group.possible;
}
function controls(){
    const clock=b=>M.clock(Buffer.from([b]),8);
    let valid=0;
    // Enumerate all ternary hours: shut/open/open and independently backed.
    for(let i=0;i<3**8;++i){
        const bits=Array.from({length:8},(_,j)=>Math.floor(i/3**j)%3);
        const asMask=k=>bits.reduce((s,v,j)=>s+((v>=k?1:0)<<j),0);
        const path=clock(asMask(1)),wet=clock(asMask(2));
        const check=Math.max(...bits.join('').split('0').map(s=>s.split('2').length-1));
        assert.equal(evidence(path,wet,8),check);
        ++valid;
    }
    const contact=clock(0b01110111);
    const joined=evidence(clock(255),contact,8),interrupted=evidence(contact,contact,8);
    assert.equal(joined,6);
    assert.equal(interrupted,3);
    assert.equal(contact.longest,3);
    assert.equal(evidence(clock(255),clock(0),8),0);
    assert.throws(()=>evidence(contact,clock(255),8),assert.AssertionError);
    return {valid,joined,interrupted,unsupported:1};
}
module.exports={evidence,service,controls};
