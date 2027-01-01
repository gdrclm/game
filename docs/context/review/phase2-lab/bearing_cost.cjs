'use strict';
// A single verified substitution. The shorter regional segment is still travelled at its own length.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const P=require('./opportunity.cjs');
const seals=()=>require('./evidence/bearing-source.json');

function source(out,i){
    const arms=require('./evidence/marine-cascades.json');
    const prior=require('./evidence/opportunity.json');
    if(i<prior.length)return P.source(out,i);
    const x=arms[i-prior.length];
    return P.source(out,i,x.environment,x.physics,x.mouth);
}
function bind(v,a,q){
    assert.equal(q.version,'lab-spherical-approach-2');
    assert.equal(v.version,q.version);
    for(const k of ['mode','origin','input','seed','clock','front','coast','mouth']){
        assert.equal(q[k],a.e[k]);
        assert.equal(q[k],v[k]);
    }
    assert.equal(a.e.sha,q.profiles);
    assert.equal(q.profiles,v.profiles);
    assert.equal(q.surface,v.surface);
    assert.equal(q.bank,v.bank);
    assert.equal(q.measure,v.measure);
    assert.equal(v.entries.length,a.profiles.length);
    assert.equal(v.entries.length,v.comparison.length);
    v.entries.forEach((r,j)=>{
        const b=a.profiles[j],c=v.comparison[j];
        assert.equal(b.coastalNodeId,c.id);
        assert.deepEqual(c.before,b.bank);
        assert.deepEqual(c.after,r.bank);
        assert.equal(c.previous,b.values.hazardRoughness);
        assert.equal(c.beforeGrade,b.values.slope);
        assert.equal(c.updated,r.values.hazardRoughness);
        assert.equal(c.grade,r.values.slope);
        for(const x of [c.now,c.was])assert(Number.isSafeInteger(x)&&x>=0&&x<=a.e.steps*4);
        assert.deepEqual(r,{...b,bank:c.after,reliefRegionId:'relief_'+a.world.support.mesh.rock[r.bank.land],
            values:{...b.values,slope:c.grade,hazardRoughness:c.updated}});
        P.bind(r,a.world);
    });
}
function get(a,q){
    const raw=fs.readFileSync(join(a.directory,a.e.seed+'-bearing.json'));
    assert.equal(C.rawHash(raw),q.sha);
    const v=JSON.parse(raw);
    bind(v,a,q);
    return {prepared:{...a,profiles:v.entries},witness:v};
}
function observe(x,y){
    return Object.fromEntries(P.keys.map(k=>{
        const values=y.map((r,j)=>r[k]-x[j][k]),n=values.length;
        const max=Math.max(...values.map(Math.abs)),j=values.findIndex(v=>Math.abs(v)===max);
        return [k,{increase:values.filter(v=>v>0).length,decrease:values.filter(v=>v<0).length,
            mean:values.reduce((t,v)=>t+v,0)/n,absolute:values.reduce((t,v)=>t+Math.abs(v),0)/n,
            maximum:max,at:y[j].coastalNodeId,before:x[j][k],after:y[j][k]}];
    }));
}
function evaluate(out,i){
    const limits=require('./evidence/marine-domains.json');
    const prior=require('./evidence/opportunity.json');
    const a=source(out,i),q=seals()[i];
    const {prepared,witness}=get(a,q);
    const base=JSON.parse(a.world.blob('opportunity-limits'));
    const proof=i<prior.length?prior[i]:limits[i-prior.length].ports;
    assert.equal(proof.signature,C.hash(base.bounds));
    assert.deepEqual(P.apply(a),base.bounds);
    const bound=P.apply(prepared);
    const rejected=[];
    const fail=(k,f)=>{assert.throws(f,assert.AssertionError,k);rejected.push(k);};
    for(const k of ['mode','origin','input','clock','surface','profiles','bank','coast','measure','front','mouth','version']){
        fail(k,()=>bind({...witness,[k]:null},a,q));
    }
    for(const k of ['bank','slope','foreign','alter','trace','port']){
        const data=structuredClone(witness);
        const first=data.entries[0];
        if(k==='bank')first.bank.tokens.reverse();
        if(k==='slope')first.values.slope=-1;
        if(k==='foreign')first.bank=data.entries.at(-1).bank;
        if(k==='alter')first.values.meanHumidityBias+=1e-5;
        if(k==='trace')data.comparison[0].before.index=-1;
        if(k==='port')data.entries.pop();
        fail(k,()=>bind(data,a,q));
    }
    const pairs={};
    for(const key of ['lower','upper']){
        const result=bound.map(r=>r[key]);
        const original=base.bounds.map(r=>r[key]);
        pairs[key]=observe(original,result);
        assert.equal(pairs[key].inlandLinkBonusScore.maximum,0);
        const g={...a.world.groups,coastalOpportunityMap:result};
        const issue=C.m.validateMacroRecordCollections(g);
        assert(issue.every(v=>v.collection==='seaRegions'&&v.message.includes('stormPressure')));
        assert.equal(issue.length,g.seaRegions.length);
    }
    // Move the anchor without changing the grade. A change to a representative
    // pair alone must not modify the five physical opportunity components.
    const reanchor=P.apply({...a,profiles:a.profiles.map((v,j)=>({...v,bank:witness.entries[j].bank,
        reliefRegionId:witness.entries[j].reliefRegionId}))});
    for(const [j,t] of reanchor.entries()){
        assert.deepEqual(t.land,base.bounds[j].land);
        assert.deepEqual(t.land,bound[j].land);
        for(const key of ['lower','upper'])for(const k of P.keys)assert.equal(t[key][k],base.bounds[j][key][k]);
    }
    console.error(i,q.seed,q.mode,q.records,pairs.lower.landingEaseScore.mean,pairs.lower.coastalOpportunityScore.mean);
    return {i,mode:q.mode,seed:q.seed,source:q.sha,clock:q.clock,before:proof.signature,
        signature:C.hash(bound),nodes:q.records,pairs,rejected};
}
if(require.main===module){
    const ids=process.argv.slice(3).map(Number);
    console.log(JSON.stringify((ids.length?ids:seals().map((v,j)=>j)).map(i=>evaluate(process.argv[2],i)),null,1));
}
module.exports={source,get,observe,get seals(){return seals();},bind};
