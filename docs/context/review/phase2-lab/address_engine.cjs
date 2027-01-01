'use strict';
const assert=require('node:assert/strict');
const S=require('./profile_space.cjs');
const H=require('./hazard_owner.cjs');
const J=require('./joined_engine.cjs');
const C=require('./carriers.cjs');
const A=require('./address_owner.cjs');
const F=require('./fact_owner.cjs');
const V=require('./profile_runs.cjs');
const P=require('./owner_probe.cjs');
function prepare(source,more=[]){
    const space=S.load(source.bound);
    const layers=[F.patch(source.bound,space),A.patch(source.bound,space)];
    const context=H.prepare(source,[...layers,...more]);
    assert.deepEqual(space.receipt,context.control.space.receipt);
    return {...context,layers};
}
function verify(out,i,proof){
    const q=P.bind(out,i,'address'),{p,r,space,bound}=q;
    const evidence=require('./evidence/address-checks.json').worlds.find(x=>x.i===i);
    assert.equal(q.stamp.packet,evidence.packet);
    assert.equal(q.space.receipt.derivation,evidence.source);
    const api=P.inspect([F.patch(bound,space),A.patch(bound,space)]);
    const replay=P.verify(q,api);
    for(const [k,v] of Object.entries(replay))assert.equal(v.altered,0,k);
    let absent=0,present=0;
    for(const a of r.predictability.predictability.perBandScores){
        const m=a.timingContextSnapshot;
        const paths=space.rows.climateBands.get(a.recordId).filter(t=>t.t==='macroRoutes');
        assert.equal(m.navigationSupport.count,paths.length);
        if(paths.length)present++;
        else absent++;
        for(const k of A.navigation){
            if(paths.length)assert(Number.isFinite(m[k]));
            else assert.equal(m[k],null);
        }
    }
    assert.equal(absent,evidence.nav.unsupported);
    assert.equal(present,evidence.nav.present);
    const old=require('./evidence/hazard-'+i+'.json').data;
    for(const [domains,key,keys] of [[p,'pressureFieldPackage',['hydrology','terrain','isolation']],
            [r,'environmentalRhythmPackage',['storms','navigation']]]){
        const ref=V.read(out,old,key,'hazard').domains;
        for(const k of keys)assert.equal(C.hash(domains[k]),C.hash(ref[k]),k);
    }
    assert.deepEqual(q.stamp,proof.data);
    return {...proof,address:{replay,absent,present,previous:old.relief}};
}
if(require.main===module){
    const [out,i]=process.argv.slice(2);
    console.log(JSON.stringify(verify(out,+i,J.run(out,+i,'address',prepare)),null,1));
}
module.exports={prepare,verify};
