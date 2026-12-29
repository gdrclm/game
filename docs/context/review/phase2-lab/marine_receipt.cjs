'use strict';
// Pairing by both surface and exact chronology. A physically identical shoreline cannot authenticate the weather.
const assert=require('node:assert/strict');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const R=require('./environment_records.cjs');
const D=require('./environment_domains.cjs');
const B=require('./environment_probe.cjs');
const P=require('./opportunity.cjs');
const historic=require('./evidence/opportunity.json');
function assess(out,c){
    const i=c.trial===1?1:0;
    const a=R.items[i];
    assert.equal(a.seed,c.seed);
    const {environment:v,scope,physics,mouth}=c;
    assert.equal(c.origin,v.origin);
    for(const k of ['access','environment','scope','shores','front','mouth','physics']){
        assert.equal(c[k].origin,c.origin);
        assert.equal(c[k].seed,c.seed);
    }
    assert.equal(v.certificate.mode,c.mode);
    assert.equal(v.certificate.source,'lab-marine-partition-1');
    assert.equal(a.certificate.stone,v.certificate.stone);
    const domains=D.run(out,v,scope);
    const staged=P.source(out,i,v,physics,mouth);
    const ports=P.trial(out,i,staged);
    const reference=B.source(out,i);
    const candidate=B.source(out,0,[v],[domains]);
    const changes=B.cut(reference,candidate);
    const rejected=[];
    function fail(name,test){
        assert.throws(test);
        rejected.push(name);
    }
    fail('different calendar in coverage',()=>R.recordSource(out,{...v,support:a.support}));
    fail('different certificate',()=>R.recordSource(out,{...v,certificate:a.certificate}));
    fail('different intersection',()=>R.supportAt(staged.world,R.scopes[i]));
    fail('different clock',()=>P.source(out,i,v,physics));
    fail('different approach',()=>P.source(out,i,v));
    fail('different domains',()=>B.source(out,0,[v],require('./evidence/environment-domains.json').slice(i,i+1)));
    assert.equal(C.hash(staged.world.groups),C.hash(candidate.w.groups));
    const r=JSON.parse(reference.w.blob('opportunity-limits'));
    const t=JSON.parse(candidate.w.blob('opportunity-limits'));
    assert.equal(historic[i].signature,C.hash(r.bounds));
    assert.equal(ports.signature,C.hash(t.bounds));
    assert.deepEqual(t.bounds.map(x=>x.id),r.bounds.map(x=>x.id));
    const pairs={};
    for(const field of ['lower','upper']){
        const stats={};
        for(const k of P.keys){
            const h=r.bounds.map((x,j)=>Math.abs(x[field][k]-t.bounds[j][field][k]));
            stats[k]={changed:h.filter(x=>x!==0).length,max:Math.max(...h),average:h.reduce((a,b)=>a+b)/h.length};
        }
        pairs[field]=stats;
    }
    console.error(c.seed,c.mode,changes.results.foodStress.absolute,ports.records,pairs.lower.coastalOpportunityScore);
    return {seed:c.seed,mode:c.mode,key:c.trial,origin:c.origin,packet:C.hash(c),domains,ports,pairs,rejected,changes};
}
if(require.main===module){
    const [out,...files]=process.argv.slice(2);
    console.log(JSON.stringify(files.flatMap(f=>[C.read(f)].flat()).map(c=>assess(out,c)),null,1));
}
module.exports={assess};
