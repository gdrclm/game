'use strict';
const assert=require('node:assert/strict');
const S=require('./wind_binding.cjs');
const W=require('./weather_read.cjs');
const C=require('./carriers.cjs');
const {sum}=require('./site_binding.cjs');

function cooccurrence(readings,bands,j){
    const hits=r=>r.signals[j].amount>0;
    const tally={linked:0,adjacentOnly:0,anyLink:0,actual:0,shared:0,overstated:0,missed:0,allInterior:0};
    for(const b of bands){
        const local=readings.climate.get(b.climateBandId);
        const here=hits(local);
        const tagged=b.seaRegionIds.some(k=>hits(readings.sea.get(k)));
        if(b.seaRegionIds.length){
            tally.linked++;
            if(!local.seas.length)tally.adjacentOnly++;
        }
        if(here)tally.actual++;
        if(tagged)tally.anyLink++;
        if(here&&tagged)tally.shared++;
        if(!here&&tagged){
            tally.overstated++;
            if(local.cells===local.land)tally.allInterior++;
        }
        if(here&&!tagged)tally.missed++;
    }
    assert.equal(tally.anyLink,tally.shared+tally.overstated);
    assert.equal(tally.actual,tally.shared+tally.missed);
    return tally;
}
function test(out,i){
    const x=W.source(out,i);
    const {v,g}=x;
    const {readings:r,ref}=S.load(x);
    const raw=JSON.parse(v.w.blob('wind-regions'));
    const changes={};
    const altered={...g};
    for(const [k,[field]] of Object.entries(S.masks)){
        const before=[...r[k].values()];
        const a=ref.stats[k];
        assert.equal(before.length,a.n);
        for(let j=0;j<4;j++){
            const sig=before.map(t=>t.signals[j]);
            assert.equal(sig.filter(s=>s.levels[1]!==null).length,a.history[j]);
            assert.equal(sig.filter(s=>s.levels[2]!==null).length,a.starts[j]);
            assert.equal(sig.filter(s=>s.amount>0).length,a.population[j]);
        }
        assert.equal(sum(before.map(t=>t.cells)),a.area);
        // Keep real area fixed. Removing the label is not a physical intervention.
        altered[field]=g[field].slice().reverse().map(t=>({...t,
            bandType:'arid',basinType:'ocean',reliefType:'polar',nameSeed:'unrelated'}));
        changes[k]=C.hash(before);
    }
    const labels=S.bind({...x,g:altered},raw,ref);
    assert.deepEqual(labels,r);
    const removed=g.climateBands.map(b=>({...b,seaRegionIds:r.climate.get(b.climateBandId).seas}));
    assert.deepEqual(S.bind({...x,g:{...g,climateBands:removed}},raw,ref),r);
    const tests=[];
    const fail=(name,op)=>{
        assert.throws(op,assert.AssertionError,name);
        tests.push(name);
    };
    const alt=(name,op)=>{
        const p=structuredClone(raw);
        op(p);
        fail(name,()=>S.bind(x,p,ref));
    };
    for(const name of ['slots','width','hours','annual','coordinates','fields','law','mask','W','streams','context','clock'])
        alt(name,p=>p[name]=null);
    const band=(name,op)=>alt(name,p=>op(p.regions.climate));
    band('lost address',a=>a.ids.pop());
    band('repeated address',a=>a.ids[0]=a.ids[1]);
    band('borrowed W4',a=>a.annual[0]+=.001);
    band('fictitious observations',a=>a.outside[0]=a.cells[0]*36+1);
    band('empty cell',a=>a.cells[0]=0);
    band('broken denominator',a=>a.sum[0][0][8]--);
    band('repeat without history',a=>a.sum[0][3][1]=a.sum[0][3][2]+1);
    band('duplicate slot',a=>a.confidence[0][0][0]+=6);
    band('unbound severity',a=>a.sum[0][3][3]=a.sum[0][3][0]+1);
    const c=g.climateBands.find(b=>r.climate.get(b.climateBandId).seas.length);
    const rows=g.climateBands.map(b=>b===c?{...b,seaRegionIds:[]}:b);
    fail('unlinked water',()=>S.bind({...x,g:{...g,climateBands:rows}},raw,ref));
    const blob=name=>name==='wind-regions'?Buffer.concat([v.w.blob(name),Buffer.from(' ')]):v.w.blob(name);
    fail('altered bytes',()=>S.load({...x,v:{...v,w:{...v.w,blob}}}));
    const matches=[2,3].map(j=>cooccurrence(r,g.climateBands,j));
    console.error(i,tests.length,matches.map(t=>[t.overstated,t.missed]));
    return {i,seed:ref.seed,version:S.version,from:ref.sha,fields:changes,tests,matches};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify((args.length?args.map(Number):W.trials).map(k=>test(out,k)),null,1));
}
module.exports={cooccurrence,test};
