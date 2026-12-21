'use strict';
// Physical footprints only. No implicit plate strength, navigation or weather scores.
const assert=require('node:assert/strict');

function footprints(p) {
    const n=p.z.length,reliefRegions=[],seaRegions=[];
    function components(marine) {
        const ids=Array(n).fill(null);
        for(let i=0;i<n;i++) {
            if(ids[i] || (marine&&p.z[i]>0)) continue;
            const id=(marine?'sea_':'relief_')+i;
            const cells=[i];
            ids[i]=id;
            for(const a of cells) for(const b of p.neighbors[a]){
                const keep=marine?p.z[b]<=0:(p.plate[i]===p.plate[b]&&(p.z[i]>0)===(p.z[b]>0));
                if(!ids[b]&&keep){cells.push(b);ids[b]=id;}
            }
            const vid='plate_'+p.plate[i];
            if(marine)seaRegions.push({seaRegionId:id,climateBandIds:[],cells:cells.length,
                basinType:p.ocean[i]?'open_component':'inland_component',stormPressure:null,navigability:null});
            else reliefRegions.push({reliefRegionId:id,reliefType:p.z[i]>0?'emerged':'submerged',
                plateIds:[vid],primaryPlateId:vid,cells:cells.length,elevationBias:null,ruggednessBias:null,coastalInfluence:null});
        }
        return ids;
    }
    const relief=components(false),sea=components(true);
    function link(cells) {
        const counts=new Map(),water=new Set();
        for(const c of cells){
            const r=relief[c];
            assert(r);
            counts.set(r,(counts.get(r)||0)+1);
            if(sea[c]) water.add(sea[c]);
            else for(const b of p.neighbors[c]) if(sea[b]) water.add(sea[b]);
        }
        const ids=[...counts.keys()].sort((a,b)=>counts.get(b)-counts.get(a)||(a<b?-1:1));
        return {primaryReliefRegionId:ids[0],reliefRegionIds:ids,seaRegionIds:[...water].sort()};
    }
    return {link,sea,reliefRegions,seaRegions};
}

function connect(p, bands, basins, coverage){
    const relief=new Map(coverage.reliefRegions.map(r=>[r.reliefRegionId,r]));
    const sea=new Map(coverage.seaRegions.map(s=>[s.seaRegionId,s]));
    for(const band of bands){
        for(const r of band.reliefRegionIds)assert(relief.has(r));
        for(const id of band.seaRegionIds)sea.get(id).climateBandIds.push(band.climateBandId);
    }
    for(const row of sea.values()){
        assert(row.climateBandIds.length);
        const overlap=bands.filter(b=>b.kind.startsWith('water')&&b.seaRegionIds.includes(row.seaRegionId));
        assert.equal(overlap.reduce((a,b)=>a+b.count,0),row.cells);
        row.primaryClimateBandId=overlap.sort((a,b)=>b.count-a.count||a.id-b.id)[0].climateBandId;
    }
    for(const b of basins){
        assert(b.reliefRegionIds.every(r=>relief.has(r)));
        b.terminalSeaRegionIds=b.receiver>=0&&coverage.sea[b.receiver]?[coverage.sea[b.receiver]]:[];
    }
}
module.exports={footprints,connect};
