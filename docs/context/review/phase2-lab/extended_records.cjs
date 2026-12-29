'use strict';
// Preserve all earlier geometry and energy checks for the other two control worlds.
const assert=require('node:assert/strict');
const D=require('./environment_domains.cjs');
const P=require('./opportunity.cjs');
const A=require('./weather_checks.cjs');
const C=require('./carriers.cjs');
const batch=require('./evidence/extended-chain.json');
const weather=require('./evidence/extended-weather.json');
function extended(out,j){
    const c=batch[j],q=weather[j];
    assert.equal(c.trial,q.i);
    assert.equal(c.origin,q.origin);
    for(const k of ['access','environment','scope','shores','front','mouth','physics','bearing']){
        assert.equal(c[k].origin,q.origin);
        assert.equal(c[k].seed,q.seed);
    }
    const domains=D.run(out,c.environment,c.scope);
    const candidate=P.source(out,c.trial,c.environment,c.physics,c.mouth);
    const ports=P.trial(out,c.trial,candidate);
    const result=A.run(out,q,c);
    return {i:c.trial,seed:c.seed,receipt:C.hash(c),domains,ports,result};
}
if(require.main===module){
    const [out,...ids]=process.argv.slice(2);
    console.log(JSON.stringify((ids.length?ids.map(Number):batch.map((_,j)=>j)).map(j=>extended(out,j)),null,1));
}
module.exports={extended};
