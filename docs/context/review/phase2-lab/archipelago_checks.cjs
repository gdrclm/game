'use strict';
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const {isDeepStrictEqual:same}=require('node:util');
const I=require('./island_checks.cjs');
const A=require('./archipelago_owner.cjs');
const L=require('./archipelago_links.cjs');
const C=require('./carriers.cjs');
const {gate}=require('./route_survey.cjs');

const controls=['connectiveValue','fragility','colonizationAppeal','historicalVolatility','longTermSustainability'];
const changed=(a,b)=>controls.filter(k=>a[k]!==b[k]);
const equal=(a,b)=>assert(same(a,b),'inconsistent receipt');
function compare(d,m,canonical){
    const permuted={...d};
    for(const k of ['routes','cores','zones','groups','cuts'])permuted[k]=d[k].slice().reverse();
    equal(A.evaluate(permuted,m),canonical);
    const low=A.evaluate(d,0),high=A.evaluate(d,1);
    const without=A.evaluate({...d,routes:[],cuts:[]},m);
    const plain=A.evaluate({...d,cuts:[]},m);
    const renamed=structuredClone(d);
    for(const n of renamed.nodes)n.isolationClass=n.driftClass=n.collapseClass=n.nodeRole='renamed';
    for(const v of renamed.groups)v.physical.adjacency='changed-description';
    const alt=A.evaluate(renamed,m);
    const rows=[];
    for(const [j,z] of canonical.evidence.entries()){
        const {id,m:q,row:r,physical,measure,former}=z;
        const hits=r.macroRouteIds.length;
        const g=d.groups.find(v=>v.id===id);
        const t=A.transport(d,g);
        const any=d.routes.filter(v=>v.sea===g.sea);
        const confirmed=any.filter(v=>r.macroRouteIds.includes(v.id));
        assert.equal(confirmed.length,hits);
        assert.equal(new Set(confirmed.map(v=>v.id)).size,hits);
        const bank=new Set(z.direct.map(v=>v.routeId));
        const affected=new Set(z.sections.flatMap(v=>v.affected));
        equal(new Set(r.macroRouteIds),new Set([...bank,...affected]));
        const no=without.evidence[j],small=low.evidence[j],large=high.evidence[j];
        equal(alt.evidence[j].m,q);
        equal(alt.evidence[j].hint,z.hint);
        equal(without.evidence[j].physical,physical);
        equal(small.measure,large.measure);
        for(const y of [small,large,no,plain.evidence[j]]){
            assert.equal(y.row.longTermSustainability,r.longTermSustainability);
            assert.equal(y.m.routeQuality,q.routeQuality);
        }
        assert.equal(no.row.macroRouteIds.length,0);
        assert.equal(no.row.chokepointIds.length,0);
        assert.equal(no.m.maritimeInfluence.delta,0);
        if(!hits){
            equal(no.row,r);
            equal(small.row,large.row);
            assert.equal(former,1);
        }else assert(large.row.connectiveValue>small.row.connectiveValue);
        const intervention=(key,value)=>A.project({...g,evidence:{...measure,[key]:value}},t,z.n,m).row;
        const water=intervention('water',0),short=intervention('withinWindow',measure.renewedLongest);
        const price=intervention('localQuality',0);
        assert(changed(r,water).every(k=>k==='colonizationAppeal')&&water.colonizationAppeal<=r.colonizationAppeal);
        assert(changed(r,short).every(k=>k==='longTermSustainability'));
        assert.equal(short.longTermSustainability,measure.renewedLongest);
        assert(price.connectiveValue<=r.connectiveValue&&price.fragility>=r.fragility);
        if(measure.localQuality>0)assert(changed(r,price).length>0);
        const routeChange=changed(r,no.row);
        const cutChange=changed(r,plain.pack[j]);
        const label=r.roleProfile;
        rows.push({id,sea:g.sea,form:physical.adjacency,members:g.members.length,
            cells:physical.cells,bandCount:physical.climateBandIds.length,origins:z.n.origins.length,
            sameSea:any.length,ports:z.direct.length,used:bank.size,affected:affected.size,both:bank.size+affected.size-hits,
            cuts:z.sections.length,viaCut:hits-bank.size,routeIds:r.macroRouteIds,chokeIds:r.chokepointIds,
            measure,quality:q.routeQuality,former,label,values:controls.map(k=>r[k]),
            withoutRoutes:routeChange,withoutCuts:cutChange,withoutWater:r.colonizationAppeal-water.colonizationAppeal,
            demand:[small.row.connectiveValue,r.connectiveValue,large.row.connectiveValue]});
    }
    equal(A.evaluate(d,m),canonical);
    return rows;
}

function negatives(x) {
    const {incidence:d,archipelago:a,c}=x;
    const rejected=[];
    const fail=(label,f)=>{
        assert.throws(f,assert.AssertionError,label);
        rejected.push(label);
    };
    const effect=(label,fn)=>{
        const alt=structuredClone(d);
        fn(alt);
        fail(label,()=>A.evaluate(alt,a.maritime));
    };
    const state=(label,fn)=>{
        const candidate={...x,c:{...c,coast:{...c.coast,archipelagoGeometry:structuredClone(c.coast.archipelagoGeometry)}},
            communication:{...x.communication,groups:structuredClone(x.communication.groups)}};
        fn(candidate.c.coast.archipelagoGeometry[0],candidate.communication.groups[0]);
        fail(label,()=>L.geography(candidate));
    };
    const port=t=>t.routes.flatMap(v=>v.banks).find(v=>v.group);
    const origin=t=>t.cores.find(v=>t.groups[0].members.includes(v.body));
    state('wrong morphology',v=>v.adjacency='pair_of_geological_bodies');
    state('false climate reference',v=>v.climateBandIds[0]='absent');
    state('other area',v=>++v.bandCells[0]);
    state('foreign sea',v=>v.primarySeaRegionId='sea_none');
    state('invented quality',(_,q)=>q.service=1);
    state('removed link duration',(_,q)=>++q.possible);
    state('wrong water window',(_,q)=>q.pairs[0].renewal.steps+=1);
    state('repeated member',v=>v.islandIds.push(v.islandIds[0]));
    effect('unlinked bank',t=>port(t).group=null);
    effect('geology as group',t=>port(t).group='substrate');
    effect('unknown port',t=>port(t).id='absent');
    effect('duplicate strategy',t=>t.routes.push(t.routes[0]));
    effect('lost origin',t=>t.cores=t.cores.filter(v=>v.body!==origin(t).body));
    effect('missing physical isolation',t=>t.nodes[origin(t).index].weatherAdjustedIsolation=null);
    effect('unknown transport burden',t=>t.nodes[origin(t).index].lossInCollapseLikelihood=NaN);
    effect('water outside year',t=>t.groups[0].evidence.water=1.2);
    effect('impossible supported year',t=>t.groups[0].evidence.withinWindow=1.1);
    effect('no local measurement',t=>delete t.groups[0].evidence.localQuality);
    if(d.cuts.length){
        effect('unrelated restriction',t=>t.cuts[0].group='unregistered');
        effect('no overlap',t=>t.cuts[0].effects[0].steps=0);
        effect('no positive penalty',t=>t.cuts[0].effects[0].dependence=0);
        effect('missing controlled edge',t=>t.cuts[0].receipt.edges=0);
        effect('charge passage twice',t=>t.cuts.push(t.cuts[0]));
        effect('false shore',t=>t.cuts[0].owners=[-1]);
    }
    fail('missing maritime input',()=>A.evaluate(d,undefined));
    return rejected;
}

function run(out,i){
    return A.build(I.load(out,i));
}
function packet(x,stamp=require("./evidence/wind-sphere.json").find(q=>q.i===x.c.u.i)){
    const {c,archipelago:a}=x;
    for(const k of ["W","streams","seed","origin"])assert.equal(stamp[k],c.v.w.src.certificate[k]);
    const head={version:A.version,definition:A.definition,seed:c.u.seed,i:c.u.i,
        from:x.localReceipt.sha,origins:x.isolationReceipt.sha,routes:c.hashes.routes,cuts:c.proof.sha,
        input:c.u.origin,W:c.v.w.src.certificate.W,streams:c.v.w.src.certificate.streams,
        maritime:a.maritime,records:C.hash(a.pack)};
    return {head,bytes:Buffer.from(JSON.stringify({...head,groups:a.evidence}))};
}
function verify(x,g,stamp){
    assert(same(g.archipelagoRegions,x.archipelago.pack),'unconfirmed island projection');
    assert(same(g.isolatedZones,x.isolation.isolatedZones));
    assert(same(g.macroRoutes,x.b.macroRoutes));
    assert(same(g.chokepoints,x.c.g.chokepoints));
    const {bytes}=packet(x,stamp);
    assert.equal(C.rawHash(x.c.v.w.blob('archipelagos')),C.rawHash(bytes));
}
function test(out,i){
    const x=run(out,i);
    const {head,bytes}=packet(x);
    const sha=C.rawHash(bytes);
    const {maritime,...a}=x.archipelago;
    const rows=compare(x.incidence,maritime,a);
    const rejected=negatives(x);
    const verdict=gate(x);
    equal(verdict.missing,['strategicRegions']);
    fs.writeFileSync(join(x.c.v.prepared.directory,head.seed+'-archipelagos.json'),bytes);
    verify(x,x.g);
    const flag=(name,edit)=>{
        const rows=structuredClone(a.pack);
        edit(rows);
        assert.throws(()=>verify(x,{...x.g,archipelagoRegions:rows}),assert.AssertionError);
        rejected.push(name);
    };
    flag('copied numerical metric',r=>r[0].fragility+=.001);
    flag('unverified role',r=>r[0].roleProfile='arbitrary');
    flag('dropped cluster',r=>r.pop());
    flag('unrelated strategic line',r=>r[0].macroRouteIds.push('macro_route_missing'));
    console.error(i,rows.length,rows.filter(r=>r.routeIds.length).length,rejected.length,verdict.missing);
    return {...head,sha,window:require('./archipelago_window.cjs').controls(),fields:controls,verdict,rejected,rows};
}
function load(out,i){
    const x=run(out,i);
    const ref=require('./evidence/archipelago-checks.json').find(v=>v.i===i);
    const {head,bytes}=packet(x);
    for(const [key,value] of Object.entries(head))assert.deepEqual(value,ref[key]);
    assert.equal(ref.sha,C.rawHash(bytes));
    verify(x,x.g);
    return {...x,archipelagoReceipt:ref};
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    process.stdout.write(JSON.stringify((args.length?args.map(Number):[5,6,10,11]).map(k=>test(out,k)),null,1)+'\n');
}
module.exports={load,test,compare,verify,packet};
