'use strict';
// A physically exposed surface, not a population or a budget of withdrawals.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const B=require('./site_binding.cjs');
const T=require('./site_clock.cjs');
const {sum,ratio,close}=B;
const version='lab-exposed-water-1';
const measures=['dry','anyLocal','locallyBacked','bank','renewed','paths','newPaths','flowing','pathKmTicks',
    'newKmTicks','opportunity','exchanged','film','lake','rain','thaw','snowfall','sublimated',
    'exit','exitWarm','exitRenewed'];
const joint=['exposed','free','actual','weighted','activeContact','withChannel','withRefill'];
function base(){
    return Object.fromEntries([...measures,...joint].map(k=>[k,0]));
}
function measure(d,j,t,q,n){
    for(const k of measures)q[k]+=d[k][j][t];
    q.withChannel+=Number(d.channel[j][t]>0);
    q.withRefill+=Number(d.refill[j][t]>0);
    // Bound a surface observation to a whole dry season. No lake loss in the film term.
    const D=d.opportunity[j][t];
    if(!D||d.flooded[j][t])return;
    const H=d.film[j][t];
    const contact=d.locallyBacked[j][t];
    q.exposed++;
    q.activeContact+=contact;
    q.free+=D;
    q.actual+=H;
    // Intensity for the quarter weighted by local contact time in that same cell and quarter.
    q.weighted+=contact*(H/D);
}
function report(v,ticks,n){
    const opportunity=ratio(v.actual,v.free);
    const contact=ratio(v.locallyBacked,v.dry);
    const distant=ratio(v.paths-v.anyLocal,v.dry);
    const local=ratio(v.renewed,v.dry);
    const conditional=ratio(v.weighted,n*v.exposed);
    const observed=v.weighted/ticks;
    assert([contact,distant,local,conditional,opportunity,observed].every(k=>k===null||M.unit(k)));
    assert(v.weighted<=v.activeContact&&v.activeContact<=v.locallyBacked&&v.locallyBacked<=v.dry&&v.dry<=ticks);
    return {measure:v,ticks,opportunity,contact,distant,local,
        networkKm:ratio(v.pathKmTicks,v.paths),newKm:ratio(v.newKmTicks,v.newPaths),
        coverage:v.exposed*n/ticks,observed,conditional};
}
function at(y,sites){
    assert(Array.isArray(sites)&&sites.length>0&&new Set(sites).size===sites.length);
    const {p,g}=y;
    const d=p.data,n=p.steps;
    const cells=sites.slice().sort((a,b)=>a-b);
    const ids=cells.map(k=>{
        assert(g.lookup.has(k),'foreign surface');
        return g.lookup.get(k);
    });
    const quarters=Array.from({length:4},(_,t)=>{
        const q=base();
        for(const j of ids)measure(d,j,t,q,n);
        return {...report(q,cells.length*n,n),snowEnd:sum(ids.map(j=>d.snowEnd[j][t]))};
    });
    const total=base();
    for(const k of Object.keys(total))total[k]=sum(quarters.map(h=>h.measure[k]));
    const all=report(total,4*n*cells.length,n);
    const rates=quarters.filter(z=>z.conditional!==null).map(z=>z.conditional);
    return {cells:cells.length,addresses:C.hash(cells),
        areaM2:p.areaM2*cells.length,dt:p.dt,quarters,all,validSeasons:rates.length,
        minimumMeasured:rates.length?Math.min(...rates):null,minimumAnnual:rates.length===4?Math.min(...rates):null,
        minObserved:Math.min(...quarters.map(h=>h.observed)),maxObserved:Math.max(...quarters.map(h=>h.observed)),
        sumRainKg:total.rain*p.areaM2,sumThawKg:total.thaw*p.areaM2,finalSnowKg:quarters[3].snowEnd*p.areaM2,
        filmLossKg:total.film*p.areaM2,lakeLossKg:total.lake*p.areaM2,outletKg:total.exit*p.areaM2,
        dryGap:Math.max(...ids.map(j=>d.dryGap[j])),continuous:Math.max(...ids.map(j=>d.localRun[j]))};
}
function partition(site,units){
    const {all:a,cells}=site;
    assert.equal(sum(units.map(u=>u.cells)),cells);
    for(const k of [...measures,...joint])close(a.measure[k],sum(units.map(u=>u.all.measure[k])));
    for(const k of ['areaM2','sumRainKg','sumThawKg','finalSnowKg','filmLossKg','lakeLossKg','outletKg'])
        close(site[k],sum(units.map(u=>u[k])));
}
function build(x){
    const {c,isolation:a}=x;
    const y=B.load(c);
    const clock=T.decode(c,y);
    const {p,g}=y;
    const reach=T.measure(c,y,clock);
    const by=(id,cells)=>({id,...at(y,cells)});
    const all=by('dry',p.cells);
    const bodies=[...g.regions].map(([id,cells])=>by(id,cells));
    const sectors=g.sectors.map((cells,j)=>by(c.price.cores[j].id,cells));
    const inland=g.enclosed.map(cells=>by(cells[0],cells));
    const wet=p.cells.filter((k,j)=>p.clearId[j]===-1);
    const flooded=wet.length?by('endFlooded',wet):null;
    const zones=a.mapping.map(q=>by(q.id,q.cells));
    const islands=c.coast.groups.map(group=>{
        const cells=group.members.flatMap(k=>{
            assert(!c.u.bodies[k].isMain);
            return g.regions.get(k);
        });
        const area=by(group.id,cells);
        partition(area,group.members.map(k=>bodies.find(b=>b.id===k)));
        return area;
    });
    partition(all,bodies);
    partition(all,[...sectors,...inland,...(flooded?[flooded]:[])]);
    for(const [j,z] of a.mapping.entries())partition(zones[j],z.ks.map(k=>sectors[k]));
    // Reconcile total flux and season-specific quantities, without adding repeated channel flow.
    const reference=c.v.w.support.rows;
    for(const k of ['dry','locallyBacked','paths','renewed','rain','thaw','exit','exitWarm','exitRenewed','exchanged']){
        for(const [j,q] of all.quarters.entries())close(q.measure[k],sum(reference.map(u=>u[k][j])));
    }
    const proof={version,seed:c.u.seed,i:c.u.i,source:y.ref.sha,isolation:x.isolationReceipt.sha,
        calendar:c.receipt.sha,dt:p.dt,steps:p.steps,areaM2:p.areaM2};
    const payload={...proof,all,bodies,sectors,inland,flooded,zones,islands,reach};
    return {y,clock,proof,payload};
}
module.exports={version,base,measure,report,at,partition,build};
