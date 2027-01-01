'use strict';
// Restrict the temporal observation surface before aggregation. No missing quarter is supplied.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const W=require('./water_fields.cjs');
const A=require('./cadence.cjs');
const R=C.owner('phase2/rhythm/index.js','inferScarcityCadenceSignals,createScoreMap,roundValue');
const counts=x=>Number.isSafeInteger(x)&&x>=0;
const names=W.names.slice(0,3);

function bind(table,old,n){
    const areas=new Map();
    const pairs=new Set();
    for(const [id,k,c,quarter,permanent] of table){
        const src=old[id].get(k);
        const key=id+'/'+k;
        assert(src&&src.cells===c&&!pairs.has(key));
        pairs.add(key);
        for(const a of [quarter,permanent]){
            assert(a.length===4);
            for(const [j,row] of a.entries()){
                const [cells,lost,unmet,lack]=row;
                const exposed=quarter[j][0];
                assert(row.length===4&&counts(cells)&&cells<=exposed&&exposed<=c&&n*exposed<=src.dry[j]);
                assert(counts(lost)&&lost<=cells*n&&lost<=src.dry[j]-src.locallyBacked[j]);
                assert(unmet>=0&&unmet<=cells&&unmet<=src.unmet[j]+1e-12);
                assert(lack>=0&&lack<=cells&&lack<=src.drought[j]+1e-12);
                assert(row.every((v,i)=>v<=quarter[j][i]+1e-12));
                if(a===permanent)assert.equal(cells,permanent[0][0]);
                if(exposed===c&&cells===c){
                    assert.equal(lost,src.dry[j]-src.locallyBacked[j]);
                    assert.equal(unmet,src.unmet[j]);
                    assert(Math.abs(lack-src.drought[j])<1e-12);
                }
            }
        }
        if(!areas.has(id))areas.set(id,new Map());
        areas.get(id).set(k,{quarter,permanent});
    }
    assert.equal(pairs.size,W.total(Object.values(old).map(v=>v.size)));
    return areas;
}

function read(w,item,out,receipt,coverage){
    const blob=fs.readFileSync(join(out,w.seed+'-intersections.json'));
    const old=A.intersections(blob,item,w,coverage);
    assert.equal(C.rawHash(blob),receipt.support);
    const file=fs.readFileSync(join(out,w.seed+'-exposure.json'));
    assert.equal(C.rawHash(file),receipt.sha);
    const obj=JSON.parse(file);
    assert.equal(obj.seed,w.seed);
    assert.equal(obj.origin,item.origin);
    assert.equal(obj.steps,w.support.steps);
    assert.equal(obj.support,receipt.support);
    return {areas:bind(obj.table,old,obj.steps),old,table:obj.table};
}

function scope(w,coverage,areas){
    const {groups:g,streams,support:{steps:n}}=w;
    const basins=C.index(g.riverBasins,'riverBasinId');
    const owner=C.p.createSeasonalityInterpreter({deterministicSeed:streams.rhythmSeed});
    const domain=owner.run({inputBundle:{rootSupport:{environmentalCoverage:coverage},
            recordCollections:{physical:g}}}).domain;
    const seasonalityScores=Object.fromEntries(Object.entries(domain).map(([k,v])=>[k,R.createScoreMap(v.perBandScores)]));
    function estimate(band,key){
        const id=band.climateBandId;
        const row=areas.get(id);
        const x=[],counts=[];
        for(let j=0;j<4;j++){
            const hydrologyScores=Object.fromEntries(names.map(k=>[k,{}]));
            const weights={};
            // Reuse the physical key order from the original carrier.
            for(const k of Object.keys(coverage.climateBands[id].riverBasinCells)){
                const [cells,lost,demand,deficit]=row.get(k)[key][j];
                if(!cells)continue;
                weights[k]=cells;
                const v=W.calibrate([lost/(cells*n),demand/cells,deficit/cells],basins.get(k));
                names.forEach((f,i)=>hydrologyScores[f][k]=v[i]);
            }
            const landCellCount=W.total(Object.values(weights));
            counts.push(landCellCount);
            if(!landCellCount){
                x.push(null);
                continue;
            }
            const local={climateBands:{[id]:{landCellCount,riverBasinCells:weights}}};
            const y=R.inferScarcityCadenceSignals(band,{coverage:local,seasonalityScores,hydrologyScores});
            for(const k of names){
                const sum=W.total(Object.entries(weights).map(([b,v])=>v*hydrologyScores[k][b]));
                assert.equal(y[k],R.roundValue(sum/landCellCount));
            }
            x.push(y.supportBurden);
        }
        return {counts,x,timing:x.includes(null)?null:A.timing(x)};
    }
    return g.climateBands.map(band=>{
        const id=band.climateBandId;
        const cells=coverage.climateBands[id].landCellCount;
        if(!cells)return {id,cells,permanent:null,quarter:null};
        const permanent=estimate(band,'permanent'),quarter=estimate(band,'quarter');
        if(permanent.counts[0]===cells)assert.deepEqual(permanent,quarter);
        return {id,cells,permanent,quarter};
    });
}

function run(q,out,receipt){
    const support=require('./evidence/water-physical.json');
    const item=support.find(row=>row.seed===receipt.seed),w=C.source(q,out,item);
    const coverage=C.ownership(w.groups,w.support.mesh);
    const {areas,old,table}=read(w,item,out,receipt,coverage);
    for(const change of [a=>a.pop(),a=>a.push(a[0]),a=>a[0][3][0][0]++,a=>a[0][4][1][2]=-1,
        a=>a[0][3][3][1]=NaN,a=>a[0][4].pop()]){
        const bad=structuredClone(table);
        change(bad);
        assert.throws(()=>bind(bad,old,w.support.steps));
    }
    const before=C.read(join(out,w.seed+'-cadence.json'));
    const digest=require('./evidence/cadence.json').results.find(t=>t.seed===w.seed).hash;
    assert.equal(C.hash(before),digest);
    const prior=C.index(before,'id');
    const rows=scope(w,coverage,areas);
    const all=rows.filter(v=>v.cells);
    assert.equal(W.total(all.map(v=>v.permanent.counts[0])),receipt.permanent);
    const lake=[],continuous=[],partial=[];
    for(const row of all){
        const {id,cells,permanent:x,quarter:y}=row;
        const b=prior.get(id);
        if(x.counts[0]===cells)assert.deepEqual(x.x,b.x);
        if(!W.total(b.dry)){
            assert(x.timing===null&&y.timing===null&&y.x.every(v=>v===null));
            lake.push(b);
        }else if(!x.timing)partial.push(row);
        if(x.timing)continuous.push(row);
    }
    const altered=(a,b)=>a.some((x,i)=>x!==b[i]);
    const artifact=JSON.stringify(rows);
    fs.writeFileSync(join(out,w.seed+'-terrestrial.json'),artifact);
    const result={seed:w.seed,source:receipt.sha,hash:C.hash(rows),invalid:6,marine:rows.length-all.length,
        all:all.length,lakeOnly:lake.length,lakeCells:W.total(lake.map(a=>a.cells)),
        priorOnLakes:lake.filter(a=>a.x.some(v=>v>0)).length,
        priorTimingOnLakes:lake.filter(a=>a.waterTiming.scores.some(v=>v>0)).length,
        partial:partial.map(r=>r.id),seasonal:all.filter(v=>v.quarter.timing!==null).length,
        full:continuous.length,continuousChanges:continuous.filter(v=>altered(v.permanent.x,prior.get(v.id).x)).length,
        carrierChanges:continuous.filter(v=>altered(v.permanent.x,v.quarter.x)).length,
        nonzero:[0,1,2].map(j=>continuous.filter(v=>v.permanent.timing.scores[j]>0).length)};
    console.error(w.seed,result.lakeOnly,result.full,result.partial.length,result.continuousChanges);
    return result;
}

if(require.main===module){
    const [q,out,...ids]=process.argv.slice(2);
    const rows=require('./evidence/exposure.json');
    const chosen=ids.length?ids.map(id=>rows.find(v=>v.seed===+id)):rows;
    console.log(JSON.stringify(chosen.map(t=>run(q,out,t)),null,1));
}
module.exports={bind,scope,read,run};
