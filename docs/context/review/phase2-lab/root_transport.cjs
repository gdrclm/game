'use strict';
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const W=require('./root_records.cjs');
const E=require('./axis_endpoints.cjs');
const T=require('./axis_price.cjs');
function ground(out,receipts){
    const read=k=>JSON.parse(fs.readFileSync(join(out,k+'.json')));
    const rock=read('solid'),air=read('climate');
    const current=W.reopen(out,rock,air,read('records'));
    const areas=E.measured(current,receipts['route-origins'],receipts['axis-reach']);
    assert.equal(areas.u.i,rock.seed);
    return areas;
}
const cuts=require('./cut_owner.cjs');
const K=require('./cut_records.cjs');
const routes=require('./route_metric.cjs');
const survey=require('./route_survey.cjs');
const guard=require('./route_guard.cjs');
const cores=require('./supply_keys.cjs');
function current(b,data,step){
    const read=key=>{
        assert(Object.hasOwn(data,key)&&data[key].seed===b.u.seed&&data[key].i===b.u.i,key);
        return data[key];
    };
    const owners=cuts.measured(b,read);
    if(step==='cut-records')return K.record(owners);
    const packet=K.checked(owners,read('cut-records'));
    const x=survey.measured(routes.measured(packet,read));
    if(step==='supply-keys'){
        const source=guard.record(x);
        return {source,keys:cores.record(x,source)};
    }
    const source=read('route-guard');
    const C=require('./carriers.cjs');
    assert.equal(source.sha,C.rawHash(x.c.v.w.blob('route-packet')));
    assert.equal(source.records,C.hash(x.g));
    assert.equal(source.owner,C.hash(x.b));
    return x;
}
function execute(op,out,data){
    const b=ground(out,data);
    if(op==='axis-price')return T.measure(b);
    if(op==='cut-records'||op==='supply-keys')return current(b,data,op);
    throw new Error('Unrecognised transport owner');
}
if(require.main===module){
    const [op,out]=process.argv.slice(2);
    console.log(JSON.stringify(execute(op,out,JSON.parse(fs.readFileSync(0,'utf8')))));
}
module.exports={ground,execute,current};
