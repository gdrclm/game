'use strict';
// Integrate a density over physical distance. Charge a transfer once at the real interface.
const fs=require('node:fs');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const A=require('./axis_endpoints.cjs');
const {metric}=require('./opportunity_owner.cjs');
const net=C.owner('macro/connectivity-graph-builder.js',
 'buildStraitPressureContext,computeHybridNodeRoutePressure,computeHybridEdgeRouteCost,scoreHybridTransitionStrength,roundValue');
const version='lab-route-price-1';
const straits=net.buildStraitPressureContext({carvedStraitCount:0,candidateCount:0,thinCorridorCellCount:0,straitPassages:[]});
assert.equal(straits.pressureBias,0);
const field=x=>({width:1,height:1,values:[metric(x,'site')]});
const {faces}=A;
function inputs(s,omit=true){
    const {v,data}=s;
    const {body,sea}=v.w.support.mesh;
    const {stress,decay}=v.clay.climateFields(v.t.storm,false,omit);
    assert.deepEqual(decay,data.decay);
    let error=0;
    const row=body.map((id,k)=>{
        const wet=id<0;
        assert.equal(wet,sea[k]>=0);
        const storm=metric(v.t.storm[k],'wind load');
        assert.equal(stress[k]===null,wet);
        assert.equal(decay[k]===null,wet);
        if(!wet){
            const full=stress[k]+(omit?.18*storm+.12*decay[k]:0);
            error=Math.max(error,Math.abs(full-data.stress[k]));
        }
        const choke=wet?faces(k).filter(i=>body[i]>=0).length/4:0;
        return {wet,storm,choke,thermal:wet?0:stress[k],wear:wet?0:decay[k]};
    });
    assert(error<=1.000001e-6);
    return {row,error};
}
function pressure(site,node={}){
    const {choke,storm,thermal,wear}=site;
    return net.computeHybridNodeRoutePressure({...node,constrainedWaterBias:choke},
        field(thermal),field(storm),field(wear),straits);
}
function edge(a,b,sea,transfer,r,strength){
    const record=net.computeHybridEdgeRouteCost({
        edgeType:transfer?'land_sea_transition':sea?'navigable_sea_lane':'interregional_link',
        seaGraphEdge:sea,transitionEdge:transfer,landGraphEdge:!sea&&!transfer,fromNodeId:'a',toNodeId:'b',
        distanceRatio:r,coarseConnectivityStrength:strength
    },new Map([['a',a],['b',b]]),straits);
    const cost=metric(record.coarseRouteCost,'owner cost');
    assert(cost>0&&cost<1);
    return cost;
}
// Different intercepts can straddle a half-thousandth rounding tie at the owner.
// Measure its slope on the zero-driver reference and validate both intermediate points.
const slopes=[false,true].map(wet=>{
    const p=pressure({storm:0,choke:0,thermal:0,wear:0});
    const f=x=>edge(p,p,wet,false,x,1-x);
    const slope=2*(f(.5)-f(0));
    assert(Math.abs(slope-(wet?.88:.28))<1e-12);
    return slope;
});
function density(site,check=null){
    const p=pressure(site);
    const value=r=>edge(p,p,site.wet,false,r,1-r);
    // Movement price is affine before saturation. A half-unit lies in its unsaturated range.
    const fixed=value(0),slope=slopes[+site.wet];
    if(check)for(const x of [.5,.25]){
        const delta=Math.abs(fixed+x*slope-value(x));
        assert(delta<=.00100000001);
        if(delta>1e-12)check.ties++;
    }
    return Math.round(1000*(fixed+slope))/1000;
}
function toll(s,sites,entry,sea,reverse=false){
    const {u,g}=s;
    const {land,water,km,ticks,profile}=entry;
    const [open,other,core]=ticks;
    if(!open)return null;
    const shore=g.coastalOpportunityMap[profile];
    assert(!sites[land].wet&&sites[water].wet&&faces(land).includes(water));
    assert.equal(shore.seaRegionId,'sea_'+s.v.w.support.mesh.sea[water]);
    const basin=sea.get(shore.seaRegionId);
    const c={inlandLinkBonusScore:metric(shore.inlandLinkBonusScore,'inland'),
          coastalOpportunityScore:metric(shore.coastalOpportunityScore,'coast')};
    const a={...c,attachmentStrength:metric(core/open,'interior link')};
    const b={...c,attachmentStrength:metric(other/open,'sea link'),navigability:metric(basin.navigability,'water')};
    const r=metric(km/u.referenceKm,'shore length');
    // One-dimensional chart along the intervening great circle, only for the distance term.
    const strength=net.scoreHybridTransitionStrength({...a,normalizedAnchorPoint:{x:0,y:0}},
        {...b,normalizedAnchorPoint:{x:r,y:0}});
    const p=pressure(sites[land],a),q=pressure(sites[water],b);
    const cost=edge(p,q,false,true,r,strength);
    if(reverse)assert.equal(cost,edge(q,p,false,true,r,strength));
    return cost;
}
const range=xs=>[Math.min(...xs),Math.max(...xs)];
function price(out,i){
    return measure(A.source(out,i),true);
}
function measure(s,historical=false){
    const {v,g,u,item}=s,i=u.i;
    const determine=historical?A.archivedCores:A.coreInputs;
    const cores=determine(s);
    const t=A.targets(s,cores);
    const shuffled=A.targets(s,cores.slice().reverse());
    assert.deepEqual(shuffled,t);
    const sea=C.index(g.seaRegions,'seaRegionId');
    const {row,error}=inputs(s);
    const diagnostics={ties:0,slopes};
    const movement=row.map(k=>density(k,diagnostics));
    const transfer=u.contacts.map(q=>toll(s,row,q,sea,true));
    const probe=(name,inputs)=>{
        const movements=inputs.map(k=>density(k));
        const transfers=u.contacts.map(q=>toll(s,inputs,q,sea));
        const compare=(a,b)=>{
            const delta=a.map((k,j)=>k-b[j]);
            return {changed:delta.filter(k=>k!==0).length,range:range(delta)};
        };
        return {name,move:compare(movements,movement),land:compare(transfers,transfer)};
    };
    const changes=[];
    if(historical){
        changes.push(probe('previous composite',inputs(s,false).row));
        for(const key of ['storm','choke','thermal','wear'])
            changes.push(probe('without '+key,row.map(k=>({...k,[key]:0}))));
        for(const [k,c] of changes.entries())for(const d of [c.move,c.land]){
            assert(k===0?d.range[0]>=0:d.range[1]<=0);
        }
        assert(changes.every(x=>x.move.changed>0));
    }
    assert.equal(C.hash(g),u.pressure);
    assert.deepEqual(inputs(s).row,row);
    assert.deepEqual(A.targets(s,determine(s)),t);
    const spec={version,seed:u.seed,i,source:item.sha,pressure:u.pressure,reach:u.reach,
        referenceKm:u.referenceKm,limit:t.pool.limit};
    const fields={movement,transfer,choke:row.map(k=>k.choke),unique:row.map(k=>k.wet?null:k.thermal)};
    const pack={...spec,cores,...t,...fields};
    const bytes=Buffer.from(JSON.stringify(pack));
    fs.writeFileSync(join(v.prepared.directory,u.seed+'-prices.json'),bytes);
    const result={...spec,sha:C.rawHash(bytes),pool:t.pool,ends:t.ends.map(k=>k.token),cores:C.hash(cores),
        price:C.hash(fields),checks:{...diagnostics,error,symmetric:true,reversed:true,changes},
        movement:range(movement),transfer:range(transfer.filter(x=>x!==null)),inactive:transfer.filter(x=>x===null).length};
    console.error(i,u.seed,t.ends.length,result.movement,result.transfer);
    return result;
}
if(require.main===module){
    const [out,...ids]=process.argv.slice(2);
    console.log(JSON.stringify((ids.length?ids.map(Number):[5,6,10,11]).map(i=>price(out,i)),null,1));
}
module.exports={faces,price,measure,inputs,toll,density,pressure,edge};
