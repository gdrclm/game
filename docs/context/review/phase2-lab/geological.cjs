'use strict';
// A separate laboratory reader. All quantities are projections, never surface inputs.
const assert=require('node:assert/strict');
const {index,m,owner}=require('./carriers.cjs');
const K=owner('macro/tectonic-skeleton-generator.js','getBoundaryFracturePotential,MAX_RELATIVE_MOTION_MAGNITUDE');
const maxRel=K.MAX_RELATIVE_MOTION_MAGNITUDE;
const version='physical-geological-root-1';
const count=x=>Number.isSafeInteger(x)&&x>=0;
const positive=x=>Number.isFinite(x)&&x>0;
const prob=x=>Number.isFinite(x)&&x>=0&&x<=1;
const close=(v,w,unit=1)=>Number.isFinite(v)&&Number.isFinite(w)&&Math.abs(v-w)<=2e-12*Math.max(unit,Math.abs(v),Math.abs(w));
const total=rows=>rows.reduce((s,v)=>s+v,0);

function signal(gap,shear,q1,q2,o1=1-q1,o2=1-q2){
    assert([q1,q2].every(prob)&&[gap,shear].every(Number.isFinite));
    const relative=Math.hypot(gap,shear);
    // Compare the chord-averaged normal and true mid-edge tangential component.
    assert(relative<=maxRel+2e-6);
    const scores={collision:Math.max(-gap,0)/maxRel,divergence:Math.max(gap,0)/maxRel,
        transform:Math.abs(shear)/maxRel};
    const fracture=K.getBoundaryFracturePotential({scores,relativeMotion:{magnitude:relative}});
    const compression=scores.collision;
    assert([o1,o2].every(prob)&&close(q1+o1,1)&&close(q2+o2,1));
    const arc=compression*(o1+o2)/2;
    assert([compression,fracture,arc].every(prob)&&arc<=compression);
    return {compression,fracture,arc};
}

function kinematics(data,rows,paired=false){
    const {faces,plates,intervalM}=data;
    assert(positive(intervalM)&&rows.length===plates.length&&rows.length>=2);
    const existing=index(rows,'plateId');
    const used=new Set();
    const sites=new Map();
    const stats=plates.map(()=>({metres:0,compression:0,fracture:0,arc:0,normal:0,contacts:0}));
    // Sort only the measured faces, never read descriptors, coasts or final admission.
    for(const f of [...faces].sort((a,b)=>a[0]-b[0])){
        const [id,i,j,u,v,length,gap,shear,q1,q2]=f;
        assert(f.length===(paired?12:10)&&[id,i,j,u,v].every(count)&&positive(length));
        assert(i<j&&u!==v&&stats[u]&&stats[v]&&!used.has(id));
        used.add(id);
        for(const [x,k,q] of [[i,u,q1],[j,v,q2]]){
            if(sites.has(x))assert.deepEqual(sites.get(x),[k,q]);
            sites.set(x,[k,q]);
        }
        const values=signal(gap,shear,q1,q2,...f.slice(10));
        for(const k of [u,v]){
            const a=stats[k];
            a.metres+=length;
            a.contacts++;
            a.normal+=length*gap;
            for(const name of Object.keys(values))a[name]+=length*values[name];
        }
    }
    const records=plates.map((v,i)=>{
        const {supportM3,liftM3,lossM3,endM3,plate,cells,oceanCells,centre,drift,strainAreaM2}=v;
        assert(count(cells)&&cells>0&&count(oceanCells)&&oceanCells<=cells);
        const row=existing.get(plate);
        assert(row&&row.driftBias===drift&&prob(drift));
        assert.equal(row.plateClass,oceanCells===cells?'oceanic':!oceanCells?'continental':'mixed');
        assert.deepEqual(row.seedPoint,centre);
        const a=stats[i];
        assert(positive(a.metres)&&positive(endM3)&&positive(supportM3));
        assert(close(strainAreaM2,-0.5*intervalM*a.normal,intervalM*a.metres));
        assert(liftM3>=0&&lossM3>=0&&liftM3<=endM3&&close(supportM3+liftM3-lossM3,endM3));
        const values={upliftBias:liftM3/endM3,fractureBias:a.fracture/a.metres,
            compressionBias:a.compression/a.metres,arcFormationBias:a.arc/a.metres};
        assert(Object.values(values).every(prob)&&values.arcFormationBias<=values.compressionBias);
        for(const key of Object.keys(values))assert.equal(row[key],null);
        const result={...row,...values};
        assert(m.validatePlateRecord(result).isValid);
        existing.delete(plate);
        return result;
    });
    assert(!existing.size&&total(stats.map(a=>a.contacts))===2*faces.length);
    return {records,stats,sites:sites.size};
}

function melt(data,groups,mesh){
    const {zones,mantle,areaM2}=data;
    const reference=mantle.referenceKgM2;
    assert(positive(areaM2)&&positive(reference)&&zones.length===mantle.centres);
    assert(close(mantle.availableKg,mantle.emplacedKg+mantle.remnantKg));
    const available=index(groups.volcanicZones,'volcanicZoneId');
    const targets=index(groups.reliefRegions,'reliefRegionId');
    const plates=index(groups.plates,'plateId');
    const used=new Set();
    const overlaps=[];
    const stats=[];
    const records=[...zones].sort((a,b)=>a.peak-b.peak).map(z=>{
        const row=available.get(z.id);
        assert(row&&row.sourceType==='extensional_melt_supply'&&row.activityBias===null);
        assert.equal(z.id,'feed/'+z.peak);
        assert.deepEqual(row.plateIds,z.plates);
        assert.deepEqual(row.reliefRegionIds,z.relief);
        assert.equal(row.primaryReliefRegionId,z.relief[0]);
        z.plates.forEach(k=>assert(plates.has(k)));
        if(row.zoneContinuity===null)assert.equal(z.method,'spherical_rim');
        else assert.equal(row.zoneContinuity,z.coverage);
        const cells=[...z.records].sort((a,b)=>a[0]-b[0]);
        assert(cells.length>0&&positive(z.coverage)&&z.coverage<=1);
        let kg=0,supply=0,max=-1,head=-1,area=0;
        const by=new Map();
        for(const [id,k,stock,opening,debit] of cells){
            const key='relief_'+k;
            assert(count(id)&&count(k)&&!used.has(id)&&targets.has(key)&&mesh.rock[id]===k);
            assert(z.plates.includes(targets.get(key).primaryPlateId));
            used.add(id);
            assert(positive(stock)&&prob(opening)&&positive(debit)&&debit<=stock);
            assert(close(debit,Math.min(stock,reference)*opening,0));
            if(debit>max){max=debit;head=id;}
            kg+=debit*areaM2;
            area+=opening*areaM2;
            supply+=stock*areaM2;
            if(!by.has(k))by.set(k,{zone:z.id,relief:key,ids:[],kg:0,stockKg:0});
            const b=by.get(k);
            b.ids.push(id);
            b.kg+=debit*areaM2;
            b.stockKg+=stock*areaM2;
        }
        assert(head===z.peak&&close(kg,z.kg)&&supply>=kg);
        const ordered=[...by.keys()].sort((a,b)=>by.get(b).ids.length-by.get(a).ids.length||a-b);
        assert.deepEqual(ordered.map(k=>by.get(k).relief),z.relief);
        overlaps.push(...ordered.map(k=>by.get(k)));
        const activity=kg/(cells.length*areaM2*reference);
        assert(prob(activity)&&activity>0&&activity<=area/(cells.length*areaM2)+1e-14);
        const result={...row,activityBias:activity,zoneContinuity:z.coverage};
        assert(m.validateVolcanicZoneRecord(result).isValid);
        stats.push({id:z.id,kg,stockKg:supply,fraction:kg/supply,openedM2:area,areaM2:areaM2*cells.length,peakKgM2:max});
        available.delete(z.id);
        return result;
    });
    assert(!available.size&&used.size===mantle.active);
    assert(close(total(overlaps.map(t=>t.kg)),mantle.emplacedKg));
    assert(close(total(stats.map(t=>t.kg)),mantle.emplacedKg));
    return {records,overlaps,stats};
}

function project(data,w){
    const {support,groups,receipt,seed,certificate}=w;
    assert(data.version==='lab-geological-measurements-1'&&seed===data.seed);
    assert.equal(data.origin,certificate.origin);
    assert.equal(data.areaKeys,receipt.coordinates);
    assert.equal(data.areaM2,support.areaM2);
    assert.equal(data.macro,groups.macroSeed);
    assert.equal(total(data.drift.plates.map(v=>v.cells)),support.mesh.rock.length);
    const {records:plates,stats:plateMetrics,sites}=kinematics(data.drift,groups.plates,data.paired===true);
    const {records:volcanicZones,overlaps,stats:feeds}=melt(data,groups,support.mesh);
    return {version,seed,origin:data.origin,plates,volcanicZones,overlaps,plateMetrics,feeds,sites};
}
module.exports={version,project,kinematics,melt,signal,close,maxRel};
