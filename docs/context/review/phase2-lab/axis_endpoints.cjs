'use strict';
// Use the actual inland support, fragmentation and endpoint owners only after full access measurement.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const WX=require('./weather_read.cjs');
const {metric}=require('./opportunity_owner.cjs');
const origins=require('./evidence/route-origins.json');
const axes=require('./evidence/axis-reach.json');
const hyd=C.owner('macro/continental-cohesion-analyzer.js',
    'buildSegmentCorePotentialSummary,buildSegmentFracturedPeripherySummary,summarizeSegmentHydrologyBurden');
const net=C.owner('macro/connectivity-graph-builder.js',
    'createInlandLandNode,selectMajorRouteEndpoints,scoreMajorRouteEndpoint,MAX_MAJOR_ROUTE_ENDPOINTS');

function source(out,i){
    const bundle=WX.source(out,i),{v,q,e}=bundle;
    const item=origins.find(r=>r.i===i);
    const raw=v.w.blob('origins');
    assert.equal(C.rawHash(raw),item.sha);
    const u=JSON.parse(raw);
    for(const [name,value] of Object.entries(u))
        if(!['drainage','contacts','cores','bodies'].includes(name))assert.deepEqual(value,item[name]);
    const reach=axes.find(r=>r.i===i);
    assert.equal(u.version,'lab-transport-support-1');
    assert.equal(u.reach,reach.proof);
    assert.equal(u.anchors,reach.summary.total);
    assert.equal(u.landfalls,reach.summary.landfall);
    assert.equal(u.steps,reach.summary.steps);
    assert.equal(u.clock,q.clock);
    assert.equal(u.origin,q.origin);
    assert.equal(u.measure,q.bearing);
    assert.equal(u.weather,e.proof.sha);
    assert.equal(u.pressure,e.proof.records);
    assert.equal(u.coordinates,q.coordinates);
    assert.equal(u.seed,v.w.seed);
    assert.equal(u.steps,4*v.w.support.steps);
    assert.equal(u.profiles,v.prepared.profiles.length);
    return {...bundle,u,item};
}

function context(u,mesh){
    const {geometry,upstream}=u.drainage;
    const size=mesh.drainage.length;
    assert.equal(geometry.length,upstream.length);
    assert.equal(geometry.length,mesh.drainage.filter(k=>k>=0).length);
    const values=Array(size).fill(null);
    const watershedByCell=new Map(),riverLineCells=new Set(),waterFringeCells=new Set();
    for(const [k,[cell,basin,flow,fringe]] of geometry.entries()){
        assert(Number.isSafeInteger(cell)&&cell>=0&&cell<size&&values[cell]===null);
        assert.equal(mesh.drainage[cell],basin);
        assert(basin>=0&&mesh.body[cell]>=0);
        values[cell]=metric(upstream[k],'water lens');
        watershedByCell.set(cell,{watershedId:'drain_'+basin});
        assert([0,1].includes(flow)&&[0,1].includes(fringe));
        if(flow)riverLineCells.add(cell);
        if(fringe)waterFringeCells.add(cell);
    }
    assert.equal(riverLineCells.size,u.drainage.riverCells);
    assert.equal(waterFringeCells.size,u.drainage.fringeCells);
    return {size,flowAccumulationField:{values},hydrologyLookups:{watershedByCell,riverLineCells,waterFringeCells}};
}
function coreInputs(b){
    const {u,v}=b,mesh=v.w.support.mesh;
    const env=context(u,mesh);
    const work=new Map(),seen=new Set();
    const land=v.t.land,regions=new Map(land.map(r=>[r[0],r]));
    const mainland=new Set(b.g.continents.map(q=>q.continentId));
    for(const [anchor,body] of Object.entries(u.bodies)){
        const cells=land.filter(r=>String(mesh.body[r[0]])===anchor);
        assert.equal(cells.length,body.area);
        assert.equal(body.isMain,mainland.has('body_'+anchor));
        const all=hyd.summarizeSegmentHydrologyBurden(cells.map(q=>q[0]),env);
        const avg=f=>cells.reduce((a,c)=>a+f(c),0)/cells.length;
        for(const k of ['coast','stress','temperature','humidity','season','storm','decay'])metric(body[k],k);
        const meanSeasonalityStress=avg(q=>q[6]*.72+(1-q[7])*.28);
        work.set(+anchor,{...env,continentSegmentCount:body.sectors,continentBody:{coastalCellRatio:body.coast},
            continentStressSummary:{meanClimateStress:body.stress,meanDrynessStress:1-body.humidity,
                meanStormStress:body.storm,meanCoastalDecayStress:body.decay,meanSeasonalityStress},
            continentClimateSummary:{meanTemperatureBias:body.temperature,meanHumidityBias:body.humidity,meanSeasonalityBias:body.season},
            continentPassabilitySummary:{meanHydrologySupport:all.hydrologySupport},
            leadingCorePotentialScore:0});
    }
    const incomplete=u.cores.map((a,index)=>{
        const c=work.get(a.body),body=u.bodies[a.body],n=a.cells.length;
        assert.equal(a.index,index);
        assert(a.cells.includes(a.cell)&&a.cells.includes(a.access)&&a.cells[0]===a.access);
        assert.equal(mesh.rock[a.cell],a.rock);
        for(const k of a.cells){
            assert(regions.has(k)&&mesh.body[k]===a.body&&!seen.has(k));
            seen.add(k);
        }
        assert(a.cellTime>0&&a.cellTime<=body.area*u.steps);
        const size=a.cellTime/(body.area*u.steps);
        const segment={regionalSegmentId:'access_'+a.access,segmentIndex:index,cellIndices:a.cells,cellCount:n,
            continentBodyId:'body_'+a.body,continentId:body.isMain?'body_'+a.body:'',continentCellRatio:n/body.area,
            meanInteriorPassability:metric(a.passability,'slope'),meanClimateStress:metric(a.stress,'stress'),
            barrierContactCellRatio:metric(a.barriers/n,'barrier'),exteriorEdgeCount:a.outside,
            barrierSeparatedNeighborSegmentIds:a.adjacent.map(k=>'access_'+k),
            reliefTypeMix:[{reliefType:'coast',cellRatio:metric(a.coast,'coastal fraction')}]};
        const corePotential=hyd.buildSegmentCorePotentialSummary(segment,c);
        metric(corePotential.corePotentialScore,'core');
        c.leadingCorePotentialScore=Math.max(c.leadingCorePotentialScore,corePotential.corePotentialScore);
        return {a,segment,corePotential,c,size};
    });
    return incomplete.map(({a,segment,corePotential,c,size})=>{
        const fracture=hyd.buildSegmentFracturedPeripherySummary(segment,{...c,corePotential});
        metric(fracture.fracturedPeripheryScore,'separation');
        const inland=net.createInlandLandNode(segment,corePotential,fracture,{meanContinentalCohesion:size});
        const score=net.scoreMajorRouteEndpoint(inland);
        return {access:a.access,body:a.body,index:a.index,token:a.token,cell:a.cell,role:inland.nodeRole,
            id:inland.nodeId,continentId:segment.continentId,relief:'relief_'+a.rock,
            passability:inland.meanInteriorPassability,core:inland.corePotentialScore,
            fracture:inland.fracturedPeripheryScore,cohesion:inland.meanContinentalCohesion,score};
    });
}

function targets(b,cores){
    const {u,g,v}=b;
    const bySupport=new Map(cores.map(r=>[r.access,r]));
    const byPort=g.coastalOpportunityMap;
    const profile=v.prepared.profiles;
    const coast=byPort.map((r,j)=>{
        const h=profile[j],k=bySupport.get(h.access);
        assert.equal(h.coastalNodeId,r.coastalNodeId);
        assert(k&&k.body===h.area);
        assert.equal(u.cores[k.index].cells.length,h.accessibleCount);
        const transfer=h.values.coreTransfer;
        return {j,id:r.coastalNodeId,access:h.access,sea:r.seaRegionId,area:h.area,main:h.isMain,
            interval:transfer,opportunity:r.coastalOpportunityScore,weight:transfer*r.coastalOpportunityScore,
            group:r.geographicGroupId,landmark:h.bank.tokens[0],watermark:h.bank.tokens[1],pick:null,km:h.km};
    });
    const ids=new Set();
    const mesh=v.w.support.mesh;
    const usages=new Map();
    const widths=new Float64Array(coast.length);
    for(const [j,a] of u.contacts.entries()){
        const q=coast[a.profile];
        assert(q&&q.area===mesh.body[a.land]&&'sea_'+mesh.sea[a.water]===q.sea);
        assert.equal(Math.floor(a.bank/64),a.land);
        assert.equal(Math.floor(a.sea/64),a.water);
        assert(a.width>0&&a.km>0&&a.slope>=0&&a.ticks.length===4);
        const pair=a.land*mesh.body.length+a.water;
        assert(!ids.has(pair));
        ids.add(pair);
        widths[a.profile]+=a.width;
        const [open,other,core,through]=a.ticks;
        assert(a.ticks.every(k=>Number.isSafeInteger(k)&&k>=0&&k<=u.steps));
        assert(open>=core&&open>=other&&Math.min(other,core)>=through);
        if(!through)continue;
        const prev=u.contacts[q.pick];
        if(!prev||through>prev.ticks[3]||(through===prev.ticks[3]&&(a.slope<prev.slope||
           (a.slope===prev.slope&&(a.km<prev.km||(a.km===prev.km&&a.bank<prev.bank))))))q.pick=j;
    }
    for(const k of coast){
        assert(Math.abs(widths[k.j]-k.km)<1.e-6);
        assert.equal(k.interval>0,k.pick!==null);
        if(k.pick!==null)usages.set(k.access,true);
    }
    // One physical candidate per island body. All of its other coasts remain available in transit.
    const ordered=coast.filter(x=>!x.main&&x.pick!==null).sort((a,b)=>
        b.weight-a.weight||b.interval-a.interval||b.km-a.km||a.area-b.area||a.access-b.access||a.j-b.j);
    const islands=[],unique=new Set();
    const supports=new Map();
    for(const l of ordered){
        if(unique.has(l.area))continue;
        unique.add(l.area);
        const nodeId='bank_'+l.id;
        const d=u.contacts[l.pick];
        supports.set(nodeId,{token:d.bank,cell:d.land,body:l.area,access:l.access,
            index:bySupport.get(l.access).index,profile:l.j,role:'bank',transfer:l.interval});
        islands.push({nodeId,nodeRole:'coastal_land_terminal',nodeType:'coastal_terminal',islandId:'island_'+l.area,
             reliefRegionId:'relief_'+mesh.rock[d.land],seaRegionId:l.sea,islandGroupId:l.group,
             coastalOpportunityScore:l.opportunity,sourceCoastalNodeId:l.id});
    }
    const mainland=cores.filter(r=>r.continentId&&usages.has(r.access)).map(r=>{
        supports.set(r.id,{token:r.token,body:r.body,cell:r.cell,access:r.access,index:r.index,role:'interior'});
        return {nodeId:r.id,continentId:r.continentId,nodeType:'inland_region',nodeRole:r.role,
            corePotentialScore:r.core,meanContinentalCohesion:r.cohesion,meanInteriorPassability:r.passability,
            fracturedPeripheryScore:r.fracture,sourceRegionalSegmentId:'access_'+r.access,reliefRegionId:r.relief};
    });
    const selected=net.selectMajorRouteEndpoints({nodes:[...mainland,...islands]});
    const ends=selected.map(r=>({...r,...supports.get(r.nodeId)}));
    assert.equal(new Set(ends.map(r=>r.token)).size,ends.length);
    const mainPool=[...new Set(mainland.map(r=>r.continentId))];
    const missed=mainPool.filter(k=>!selected.some(v=>v.continentId===k));
    return {ends,coast,pool:{cores:cores.length,usable:usages.size,mainland:mainPool.length,
        allMainland:g.continents.length,missed,island:unique.size,
        shores:coast.length,transfer:coast.filter(r=>r.pick!==null).length,limit:net.MAX_MAJOR_ROUTE_ENDPOINTS}};
}
module.exports={source,coreInputs,targets};
