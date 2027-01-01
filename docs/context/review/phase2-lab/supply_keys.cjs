'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const R=require('./route_guard.cjs');
const {selectCoreAnchorNodeIds:choose}=C.owner('macro/isolation-periphery-analyzer.js','selectCoreAnchorNodeIds');
const version='lab-primary-core-reference-1';
function nodes(c){
    return c.price.cores.map(u=>{
        const {id:nodeId,role:nodeRole,core:corePotentialScore,passability:meanInteriorPassability,
               fracture:fracturedPeripheryScore,continentId,relief:reliefRegionId,cell}=u;
        assert(c.u.bodies[u.body].isMain===Boolean(continentId));
        assert.equal(c.mesh.body[cell],u.body);
        const normalizedAnchorPoint={x:cell%256/255,y:Math.floor(cell/256)/127};
        const origin=c.u.cores[u.index];
        assert(origin.access===u.access&&origin.token===u.token&&origin.body===u.body);
        return {nodeId,nodeRole,nodeType:'land_node',sourceGraphFamily:'land',sourceRegionalSegmentId:'access_'+u.access,
          corePotentialScore,meanInteriorPassability,fracturedPeripheryScore,continentId,reliefRegionId,normalizedAnchorPoint};
    });
}
function selection(x){
    const c=x.c;
    const a=nodes(c);
    const continental=a.filter(u=>u.continentId);
    const b=C.index(a,'nodeId');
    const strong=rows=>choose(rows).slice().sort();
    const [main,all]=[continental,a].map(rows=>{
        assert(rows.length);
        const ids=strong(rows);
        assert.deepEqual(ids,strong(rows.slice().reverse()));
        assert(ids.length&&ids.every(k=>b.has(k)));
        return ids.map(id=>a.findIndex(k=>k.nodeId===id)).sort((j,k)=>j-k);
    });
    const islands=all.filter(j=>!a[j].continentId);
    const single=islands.filter(j=>c.u.bodies[c.u.cores[j].body].area===1);
    const large=main.map(j=>c.u.cores[j].body);
    assert(main.every(j=>a[j].continentId));
    const chooseByCoverage=continental.some(q=>q.corePotentialScore>=.62);
    const supports=main.map(j=>a[j].corePotentialScore);
    assert(!chooseByCoverage||supports.every(score=>score>=.62));
    return {main,all,islands,single,large,chooseByCoverage,supports,
        mainland:continental.length,total:a.length,counts:new Set(large).size};
}
function scan(out,i){
    return record(R.load(out,i),require('./evidence/route-guard.json').worlds.find(j=>j.i===i));
}
function record(x,root){
    const {c}=x,i=c.u.i;
    assert.equal(root.owner,C.hash(x.b));
    assert.equal(root.records,C.hash(x.g));
    const pick=selection(x);
    const tag={version,seed:c.u.seed,i,reach:c.u.reach,calendar:c.u.active,source:root.sha,
        origin:c.u.origin,prices:c.hashes.prices,keys:C.hash(nodes(c))};
    const bytes=Buffer.from(JSON.stringify({...tag,...pick}));
    fs.writeFileSync(join(c.v.prepared.directory,c.u.seed+'-supply-keys.json'),bytes);
    console.error(i,pick.total,pick.all.length,pick.islands.length,pick.single.length,pick.mainland,pick.main.length,pick.supports);
    return {...tag,sha:C.rawHash(bytes),main:pick.main,selected:pick.all.length,islands:pick.islands.length,
        single:pick.single.length,count:pick.counts,large:pick.large,fallback:!pick.chooseByCoverage};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify((args.length?args.map(Number):[5,6,10,11]).map(k=>scan(out,k)),null,1));
}
module.exports={record,selection,nodes};
