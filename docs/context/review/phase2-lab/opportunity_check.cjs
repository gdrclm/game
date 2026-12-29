'use strict';
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const O=require('./opportunity_owner.cjs');
const P=require('./opportunity.cjs');
const seals=require('./evidence/opportunity.json');
const {buildCoastalOpportunityPackageLayer:layer}=C.owner('macro/macro-geography-package-builder.js',
    'buildCoastalOpportunityPackageLayer');
const {keys}=P;
const {classifyShelfDepthZone:zone}=O;

function change(a,b){
    assert.equal(a.length,b.length);
    return Object.fromEntries(keys.map(k=>{
        const err=a.map((r,j)=>r[k]-b[j][k]);
        const absolute=err.map(Math.abs);
        return [k,{changed:err.filter(x=>x!==0).length,max:Math.max(...absolute),
            mean:absolute.reduce((u,v)=>u+v,0)/a.length}];
    }));
}

function cover(out,i){
    const src=P.source(out,i),seal=seals[i];
    const raw=fs.readFileSync(join(src.directory,src.world.seed+'-opportunity-limits.json'));
    assert.equal(C.rawHash(raw),seal.sha);
    const saved=JSON.parse(raw);
    assert.deepEqual(saved.blocks,O.blocks);
    assert.equal(saved.owner,O.owner);
    const rows=P.apply(src);
    assert.deepEqual(rows,saved.bounds);
    assert.equal(C.hash(rows),seal.signature);
    const negative=[];
    function bad(name,f){
        assert.throws(f);
        negative.push(name);
    }
    const context=P.prepare(src);
    const measured=src.profiles;
    const anchored=rows.map(r=>r.lower);
    const isolated=layer({records:{coastalOpportunityMap:anchored}});
    assert.deepEqual(layer({intermediateOutputs:{coastalAccessTopology:{ports:anchored}}}),anchored);
    assert.deepEqual(layer({coastalOpportunityMap:anchored}),[]);
    assert.deepEqual(isolated,anchored);
    isolated[0].landingTokens[0]++;
    assert.notDeepEqual(isolated,anchored);
    for(const key of ['meanTemperatureBias','meanHumidityBias','enclosureScore','navigabilitySupport',
                      'hazardRoughness','toCore','shorelineComplexity','edgeExposure']){
        const v=measured[0];
        bad(key,()=>O.profile(O.settings({...v,values:{...v.values,[key]:null}},
              P.interior({...v,values:{...v.values,[key]:null}},context).inputs,200),1,0));
    }
    bad('pressure',()=>O.profile(rows[0].values,null,0));
    bad('wear',()=>O.profile(rows[0].values,1,1.01));
    bad('landing',()=>P.bind({...measured[0],bank:{...measured[0].bank,land:-1}},src.world));
    bad('body',()=>P.bind({...measured[0],area:-1},src.world));
    bad('type',()=>O.settings({...measured[0],waterType:'unknown'},rows[0].land.inputs,200));
    bad('mouth twice',()=>P.prepare({...src,mouths:[...src.mouths,src.mouths[0]]}));
    bad('missing mouth',()=>P.prepare({...src,mouths:src.mouths.slice(1)}));
    bad('cross sea',()=>P.prepare({...src,mouths:[{...src.mouths[0],sea:'broken'},...src.mouths.slice(1)]}));
    const k=src.mouths.findIndex(r=>r.kg.some(v=>v>0));
    assert(k>=0);
    const repeated=src.mouths.slice();
    repeated[k]={...repeated[k],kg:repeated[k].kg.map(v=>v*2)};
    bad('volume',()=>P.prepare({...src,mouths:repeated}));
    const experiments={};
    function scenario(name,fn){
        const result=rows.map((r,j)=>fn(r,j));
        const values=change(anchored,result);
        experiments[name]=values;
        return values;
    }
    for(const depth of [100,300])scenario('depth'+depth,(r,j)=>O.profile(O.settings(measured[j],r.land.inputs,depth),1,1));
    for(const [name,w,d] of [['noStorm',0,1],['noWear',1,0]]){
        const response=scenario(name,r=>O.profile(r.values,w,d));
        for(const key of keys.slice(0,5))assert.equal(response[key].changed,
            ['harborQualityScore','shoreDefenseScore'].includes(key)?rows.length:0);
    }
    // A cut on each receiving channel, never a substitution into a world.
    const impact=scenario('cutInland',(r,j)=>{
        const local=P.interior(measured[j],{...context,lines:new Map()});
        return O.profile(O.settings(measured[j],local.inputs,200),1,1);
    });
    assert(impact.inlandLinkBonusScore.changed>0);
    for(const k of keys.slice(0,4))assert.equal(impact[k].changed,0);
    const cold=scenario('temperatureOnly',r=>O.profile({...r.values,meanTemperatureBias:0},1,1));
    for(const k of keys.slice(0,5))if(k!=='fishingPotentialScore')assert.equal(cold[k].changed,0);
    assert(cold.fishingPotentialScore.changed>0);
    for(const name of ['navigabilitySupport','enclosureScore','hazardRoughness']){
        scenario(name,r=>O.profile({...r.values,[name]:0},1,1));
    }
    let checks=0;
    for(const r of rows){
        for(let j=0;j<=4;j++)for(let k=0;k<=4;k++){
            const item=O.profile(r.values,j/4,k/4);
            for(const field of keys)assert(r.lower[field]<=item[field]&&r.upper[field]>=item[field]);
            checks++;
        }
    }
    assert.equal(C.hash(P.apply(src)),seal.signature);
    console.error(seal.seed,seal.mode,checks,negative.length);
    return {report:{seed:seal.seed,mode:seal.mode,sha:seal.sha,negative,checks,experiments},
        lower:anchored,upper:rows.map(r=>r.upper),sites:rows.map(r=>r.id)};
}

if(require.main===module){
    assert.deepEqual([.66,.33,.32,0].map(t=>zone(t)),['nearshore_shelf','coastal_slope','offshore_transition','deep_or_land']);
    const cases=seals.map((_,i)=>cover(process.argv[2],i));
    const changes=[[3,0],[4,1],[0,2]].map(([i,j])=>{
        const a=cases[i],b=cases[j];
        assert.deepEqual(a.sites,b.sites);
        return {before:i,after:j,upper:change(a.upper,b.upper),lower:change(a.lower,b.lower)};
    });
    console.log(JSON.stringify({reports:cases.map(x=>x.report),changes},null,1));
}
