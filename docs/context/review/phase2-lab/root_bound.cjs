'use strict';
// Reconstruct each owner from the running world. No cohort ordinals or saved answers.
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const R=require('./root_transport.cjs');
const D=require('./supply_binding.cjs');
const E=require('./axis_endpoints.cjs');
const I=require('./isolation_owner.cjs');
const P=require('./site_profile.cjs');
const B=require('./site_binding.cjs');
const L=require('./island_access.cjs');
const G=require('./archipelago_owner.cjs');
const A=require('./archipelago_checks.cjs');
const T=require('./strategy_cohesion.cjs');
const U=require('./strategy_observation.cjs');
const S=require('./strategy_binding.cjs');
const Q=require('./recovery_source.cjs');

const stages=('axis-reach route-origins axis-price axis-routes cut-clock cut-routes cut-verify cut-records '+
    'approach-loss route-cells route-guard supply-keys supply-search strategy-land site-resource island-lines '+
    'profile-footprints recovery-surface wind-sphere wind-series-owner wind-addresses wind-lines '+
    'navigation-support storm-source').split(' ');
function read(out){
    return Object.fromEntries(stages.map(k=>[k,JSON.parse(fs.readFileSync(join(out,k+'.json')))]));
}
function supply(x,d){
    const c=x.c;
    assert.deepEqual(E.coreInputs(c),c.price.cores);
    const {rows,proof}=D.measured(x,d['supply-keys'],d['route-guard'],d['supply-search']);
    const delivery={rows,proof,...D.validate(c,rows,proof)};
    return {...x,delivery};
}
function land(x,d){
    let islandSource;
    const a=I.build(x,u=>islandSource=u);
    const {c}=x;
    const isolationReceipt={sha:C.hash({from:x.delivery.proof.sha,owner:I.definition,annual:a.isolation,
        measurements:a.h.links.evidence,ground:C.hash(a.g)})};
    const y=B.bind(c,c.v.w.blob('site'),d['site-resource'],d['route-origins']);
    const sites=P.build({...a,isolationReceipt},y);
    const siteReceipt={...sites.proof,sha:C.hash(sites.payload)};
    return {...a,islandSource,isolationReceipt,site:sites.payload,waterSites:y,siteReceipt};
}
function groups(x,d){
    const {c}=x;
    const {data,ref}=L.source(c,d['island-lines']);
    const groups=L.evaluate(x,data);
    const communication={version:L.version,seed:ref.seed,i:ref.i,lines:ref.sha,sites:x.siteReceipt.sha,
        environment:c.u.origin,calendar:c.u.active,sea:c.coast.coordinates,groups};
    const localReceipt={sha:C.hash(communication)};
    const joined=G.build({...x,communication,localReceipt});
    const {bytes}=A.packet(joined,d['wind-sphere']);
    // Direct generation selects the actual exterior sector when pricing.
    // No archival core selection to redo after building isolation.
    const edgeReceipt={version:'lab-direct-exterior-1',i:c.u.i,seed:c.u.seed,
        parent:C.rawHash(bytes),isolation:x.isolationReceipt.sha,prices:c.hashes.prices,
        routeSource:c.hashes.routes,selected:C.hash(c.axes.terminals),package:C.hash(joined.g)};
    const continental=T.evaluate(joined,U.load(joined,d['strategy-land']));
    return {...joined,edgeReceipt,continental};
}
function boundFrom(out,d=read(out)){
    const b=R.ground(out,d);
    for(const k of stages){
        assert(Object.hasOwn(d,k)&&d[k].seed===b.u.seed&&d[k].i===b.u.i,'missing or foreign receipt '+k);
    }
    const route=R.current(b,d,'bound');
    const x=groups(land(supply(route,d),d),d);
    const bound=S.assemble(x);
    S.gate(bound)(bound.g,bound.proof);
    const seal=d['recovery-surface'];
    const projection=Q.build(bound,seal);
    return {bound,seal,projection,receipts:d};
}
if(require.main===module){
    const source=boundFrom(process.argv[2]);
    console.log(JSON.stringify({header:source.bound.header,projection:source.projection.proof},null,1));
}
module.exports={stages,read,boundFrom,supply,land,groups};
