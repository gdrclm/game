'use strict';
// A projection for the private spherical registry. No planar drainage records are manufactured.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const W=require('./water_fields.cjs');
const {sum,ratio,close}=require('./site_binding.cjs');
const version='lab-exposed-recovery-1';
const count=()=>[0,0,0,0];

function horizon(x,raw,seal){
    const {p,ref}=x.waterSites;
    assert.equal(C.rawHash(raw),seal.sha,'changed upstream surface');
    const data=JSON.parse(raw);
    assert.equal(data.version,'lab-face-horizon-1');
    assert.equal(seal.i,p.i);
    for(const k of ['seed','origin','stone','clock','coordinates'])assert.equal(data[k],p[k],k);
    assert.equal(data.site,ref.sha);
    for(const k of ['mesh','wind','weights','surface','site','coordinates'])assert.match(data[k],/^[a-f0-9]{64}$/);
    for(const k of Object.keys(data))if(!['rise','cells','classified'].includes(k))assert.equal(data[k],seal[k],k);
    assert.deepEqual(data.cells,p.cells);
    assert.equal(data.land,p.cells.length);
    assert.equal(data.rise.length,data.land);
    assert.equal(data.classified.length,data.land);
    for(const [j,z] of data.rise.entries()){
        assert(Number.isFinite(z)&&typeof data.classified[j]==='boolean');
        if(!data.classified[j])assert.equal(z,0);
    }
    assert.equal(data.classified.filter(Boolean).length,seal.classifiedLand);
    assert.equal(data.rise.filter(z=>z>0).length,seal.sheltered);
    return data;
}

function blank(){
    return {landCellCount:0,classifiedLandCells:0,shelteredLandCells:0,wateredLandCells:0,reachableCellCount:0,
        inputPotential:0,lowInputPotential:0,ordinaryInput:0,lowSeasonInput:0,unmeasuredExposure:0,
        dryTicks:0,reachableTicks:0,renewedPathTicks:0,pathKmTicks:0,sourceTicks:0,
        gross:count(),exposed:count(),sheltered:count()};
}

function add(row,d,j,n,classified,rise){
    row.landCellCount++;
    const open=d.dry[j].map(h=>h===n);
    const usable=open.every(Boolean);
    const sheltered=classified&&rise>0&&usable;
    row.classifiedLandCells+=+(classified&&usable);
    row.shelteredLandCells+=+sheltered;
    row.dryTicks+=sum(d.dry[j]);
    row.reachableCellCount+=+d.paths[j].some(v=>v>0);
    row.reachableTicks+=sum(d.paths[j]);
    row.pathKmTicks+=sum(d.pathKmTicks[j]);
    row.renewedPathTicks+=sum(d.newPaths[j]);
    row.sourceTicks+=sum(d.locallyBacked[j]);
    let low=Infinity,ordinary=0;
    for(let k=0;k<4;k++){
        // Rain and thaw are two distinct arrivals of mobile water at this address.
        // Never add channel outflows or snowfall, or move a supply between cells.
        const arrival=d.rain[j][k]+d.thaw[j][k];
        assert(Number.isFinite(arrival)&&arrival>=0);
        const here=open[k]?arrival:0;
        row.unmeasuredExposure+=+(d.dry[j][k]>0&&!open[k]);
        row.gross[k]+=arrival;
        row.exposed[k]+=here;
        if(sheltered)row.sheltered[k]+=here;
        ordinary+=here/4;
        low=Math.min(low,here);
    }
    row.inputPotential+=ordinary;
    row.lowInputPotential+=low;
    if(sheltered){
        row.ordinaryInput+=ordinary;
        row.lowSeasonInput+=low;
        row.wateredLandCells+=+(low>0);
    }
}

function measure(p,mesh,h,coverage){
    const table=Object.fromEntries(Object.keys(coverage.reliefRegions).map(k=>[k,blank()]));
    for(const [j,cell] of p.cells.entries()){
        const id='relief_'+mesh.rock[cell];
        assert(Object.hasOwn(table,id)&&mesh.body[cell]>=0&&h.cells[j]===cell);
        add(table[id],p.data,j,p.steps,h.classified[j],h.rise[j]);
    }
    for(const [id,r] of Object.entries(table)){
        assert.equal(coverage.reliefRegions[id].landCellCount,r.landCellCount);
        assert(r.lowInputPotential<=r.inputPotential&&r.ordinaryInput<=r.inputPotential);
        assert(r.lowSeasonInput<=r.ordinaryInput&&r.lowSeasonInput<=r.lowInputPotential);
        assert(r.wateredLandCells<=r.shelteredLandCells&&r.shelteredLandCells<=r.classifiedLandCells);
        assert(r.classifiedLandCells<=r.landCellCount&&r.reachableCellCount<=r.landCellCount);
        assert(r.renewedPathTicks<=r.reachableTicks&&r.sourceTicks<=r.reachableTicks&&r.reachableTicks<=r.dryTicks);
        close(sum(r.sheltered)/4,r.ordinaryInput);
        close(sum(r.exposed)/4,r.inputPotential);
        for(let k=0;k<4;k++)assert(r.sheltered[k]<=r.exposed[k]&&r.exposed[k]<=r.gross[k]);
        // Distances are averaged over actual reachable address-times, including local access.
        r.meanDistance=ratio(r.pathKmTicks,r.reachableTicks);
        r.meanAscent=null;
        r.storageSpace=null;
    }
    return table;
}

function build(bound,seal){
    const {g,x}=bound,{p,ref}=x.waterSites;
    const w=x.c.v.w;
    const h=horizon(x,w.blob('horizon'),seal);
    const coverage=g.environmentalCoverage;
    assert.deepEqual(w.groups.riverBasins,g.riverBasins);
    assert.equal(w.streams.macroGeographySeed,g.macroSeed);
    assert.deepEqual(w.coverage,coverage);
    const h2o=W.interpret(w,coverage);
    const table=measure(p,x.c.mesh,h,coverage);
    const reference=C.p.measureReplenishmentReference(table);
    assert(Number.isFinite(reference)&&reference>=0);
    const proof={version,seed:p.seed,i:p.i,geometry:C.hash(g),water:p.support,site:ref.sha,
        relief:seal.sha,exposure:C.hash(table),pressure:h2o.ledger,
        streams:C.hash(w.streams),areaM2:p.areaM2,stepSeconds:p.dt,steps:p.steps,
        units:{input:'kg/m2 per 90 days summed over equal-area cells',distance:'km',duration:'steps'},
        reference};
    return {table,reference,proof,hydrology:h2o.domain};
}
function describe(row){
    const detail=C.p.describeReliefRecoveryWater(row);
    if(!detail)return undefined;
    return Object.freeze({...detail,measurement:version,sourceAccess:Object.freeze({
        ...detail.sourceAccess,meanDistanceUnit:'km',reachableTicks:row.reachableTicks,dryTicks:row.dryTicks,
        renewedPathTicks:row.renewedPathTicks,sourceTicks:row.sourceTicks
    })});
}
module.exports={version,horizon,add,blank,measure,build,describe};
