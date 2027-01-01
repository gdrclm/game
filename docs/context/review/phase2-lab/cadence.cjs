'use strict';
// A lab consumer of the same observations as pressure. Only the hydrological part of timing.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const C=require('./carriers.cjs');
const W=require('./water_fields.cjs');
const R=C.owner('phase2/rhythm/index.js',
    'inferScarcityCadenceSignals,createScoreMap,applyThresholdContrast,SCARCITY_CADENCE_TIMING_POLICY,roundValue');
const policy=R.SCARCITY_CADENCE_TIMING_POLICY;
const probes=['cadence','persistence','recurrence'];
const keys=W.names.slice(0,3);
const close=(v,x)=>Math.abs(v-x)<=2e-12*Math.max(1,v,x);
const valid=x=>Number.isFinite(x)&&x>=0&&x<=1;
const count=x=>Number.isSafeInteger(x)&&x>=0;

// Integrate the binary detector for every level independently of the continuous formula.
function sampled(x){
    const y=[0,0,0];
    const cuts=[...new Set([0,...x,1])].sort((a,b)=>a-b);
    for(let i=1;i<cuts.length;i++){
        const w=cuts[i]-cuts[i-1];
        const high=x.map(z=>z>=cuts[i]);
        let groups=Number(high[0]);
        for(let j=1;j<high.length;j++){
            if(high[j]!==high[j-1])y[0]+=w/3;
            if(high[j]&&high[j-1])y[1]+=w/3;
            if(high[j]&&!high[j-1])groups++;
        }
        if(groups>=2)y[2]+=w;
    }
    return y;
}

function timing(x){
    assert(Array.isArray(x)&&x.length===4&&x.every(valid));
    let change=0,ongoing=0,again=0;
    for(let j=1;j<4;j++){
        change+=Math.abs(x[j]-x[j-1])/3;
        ongoing+=Math.min(x[j],x[j-1])/3;
        if(j>=2)again+=Math.max(0,Math.min(x[j],Math.max(...x.slice(0,j-1)))-x[j-1]);
    }
    const raw=[change,ongoing,again];
    assert(raw.every(valid));
    assert(sampled(x).every((z,j)=>close(z,raw[j])));
    const scores=probes.map((key,j)=>R.roundValue(R.applyThresholdContrast(raw[j],
        policy[key+'Threshold'],policy[key+'Exponent'])));
    return {raw,scores};
}

function verify(){
    for(let k=0;k<81;k++)timing([0,1,2,3].map(p=>Math.floor(k/3**p)%3/2));
    assert.deepEqual(timing([0,0,0,0]).raw,[0,0,0]);
    assert.deepEqual(timing([1,1,1,1]).raw,[0,1,0]);
    const fixed=[.5,.5,.5,.5],rising=[0,0,1,1],pulses=[1,0,1,0];
    assert.equal(W.total(fixed),W.total(pulses));
    assert.equal(W.total(rising),W.total(pulses));
    assert.deepEqual(timing(pulses).raw,[1,0,1]);
    assert.deepEqual(timing(fixed).raw,[0,.5,0]);
    assert.deepEqual(timing(rising).raw,[1/3,1/3,0]);
    assert.deepEqual(timing([1,0,0,1]).raw,[2/3,0,1]);
    for(const bad of [null,[0,1],[0,0,0,0,0],[1,1,0,NaN],[0,0,null,0],[2,1,1,0],[-1,0,0,0]])assert.throws(()=>timing(bad));
    return {ordered:81,invalid:7,fixed:timing(fixed),rising:timing(rising),pulses:timing(pulses)};
}

function intersections(blob,item,w,coverage){
    const pairs=require('./evidence/intersections.json');
    const {seed}=item;
    const ref=pairs.find(r=>r.seed===seed);
    return fromSource(blob,ref,item,w,coverage);
}

function fromSource(blob,ref,item,w,coverage){
    const {seed}=item;
    assert.equal(seed,ref.seed);
    assert.equal(ref.support,item.support);
    assert.equal(ref.origin,item.origin);
    assert.equal(C.rawHash(blob),ref.sha);
    const obj=JSON.parse(blob),n=w.support.steps;
    assert.equal(obj.seed,seed);
    assert.equal(obj.origin,item.origin);
    assert.equal(obj.support,item.support);
    assert.equal(obj.steps,n);
    assert.equal(obj.records.length,ref.pairs);
    const bands=Object.create(null),totals=Object.create(null);
    const fields=['dry','locallyBacked','positive','unmet','exposed','drought'];
    for(const r of obj.records){
        const {band,basin,cells}=r;
        assert(count(cells)&&cells>0&&coverage.climateBands[band].riverBasinCells[basin]===cells);
        const row=bands[band]??=new Map();
        assert(!row.has(basin));
        row.set(basin,r);
        const t=totals[basin]??=Object.fromEntries(fields.map(k=>[k,[0,0,0,0]]));
        for(const k of fields){
            assert(r[k].length===4&&r[k].every(v=>Number.isFinite(v)&&v>=0));
            for(let j=0;j<4;j++)t[k][j]+=r[k][j];
        }
        for(let j=0;j<4;j++){
            assert([r.dry[j],r.locallyBacked[j],r.positive[j],r.exposed[j]].every(count));
            assert(r.locallyBacked[j]<=r.dry[j]&&r.dry[j]<=cells*n);
            assert(r.unmet[j]<=r.positive[j]&&r.positive[j]<=cells);
            assert(r.drought[j]<=r.exposed[j]&&r.exposed[j]<=r.positive[j]&&n*r.exposed[j]<=r.dry[j]);
        }
    }
    for(const r of w.support.rows){
        for(const k of fields)assert(totals[r.id][k].every((v,j)=>close(v,r[k][j])));
    }
    return bands;
}

function quarterly(w,coverage,local){
    const {groups:g,streams,support:{steps:n,rows}}=w;
    const annual=C.index(rows,'id');
    const basins=C.index(g.riverBasins,'riverBasinId');
    const owner=C.p.createSeasonalityInterpreter({deterministicSeed:streams.rhythmSeed});
    const domain=owner.run({inputBundle:{rootSupport:{environmentalCoverage:coverage},
            recordCollections:{physical:g}}}).domain;
    const seasonalityScores=Object.fromEntries(Object.entries(domain).map(([k,v])=>[k,R.createScoreMap(v.perBandScores)]));
    function estimate(band,row,byBasin){
        const {climateBandId:id}=band;
        const support=coverage.climateBands[id];
        const refs=Object.entries(support.riverBasinCells);
        assert.equal(refs.length,row.size);
        const result=[];
        for(let j=0;j<4;j++){
            const hydrologyScores=Object.fromEntries(keys.map(k=>[k,{}]));
            const mean=[0,0,0];
            for(const [k,count] of refs){
                const m=byBasin?annual.get(k):row.get(k);
                const values=W.calibrate([(m.dry[j]-m.locallyBacked[j])/(n*m.cells),m.unmet[j]/m.cells,
                           m.drought[j]/m.cells],basins.get(k));
                keys.forEach((v,i)=>{
                    hydrologyScores[v][k]=values[i];
                    mean[i]+=values[i]*count;
                });
            }
            const y=R.inferScarcityCadenceSignals(band,{coverage,seasonalityScores,hydrologyScores});
            keys.forEach((k,i)=>assert.equal(y[k],R.roundValue(mean[i]/support.landCellCount)));
            assert(valid(y.supportBurden));
            result.push(y.supportBurden);
        }
        return result;
    }
    return g.climateBands.map(band=>{
        const id=band.climateBandId,row=local[id];
        const cells=coverage.climateBands[id].landCellCount;
        if(!cells){
            assert.equal(row,undefined);
            return {id,cells,waterTiming:null};
        }
        const x=estimate(band,row,false),regional=estimate(band,row,true);
        const swap=[x[0],x[2],x[1],x[3]];
        const dry=x.map((_,j)=>W.total([...row.values()].map(v=>v.dry[j])));
        assert(close(W.total(x),W.total(swap)));
        const waterTiming=timing(x);
        const restored=timing([swap[0],swap[2],swap[1],swap[3]]);
        assert.deepEqual(restored,waterTiming);
        return {id,cells,dry,waterTiming,x,regional,pooled:timing(regional),altered:timing(swap)};
    });
}

function run(q,out,item){
    const chain=require('./evidence/water-chain.json');
    const w=C.source(q,out,item);
    const {seed}=item;
    const coverage=C.ownership(w.groups,w.support.mesh);
    const old=chain.find(r=>r.seed===seed);
    assert.equal(C.hash(coverage),old.coverage);
    assert.equal(W.interpret(w,coverage).ledger,old.measured);
    const blob=fs.readFileSync(join(out,seed+'-intersections.json'));
    const local=intersections(blob,item,w,coverage);
    assert.throws(()=>intersections(blob.subarray(0,-1),item,w,coverage));
    const data=quarterly(w,coverage,local);
    const land=data.filter(a=>a.cells);
    assert.equal(land.length,Object.keys(local).length);
    assert.equal(W.total(land.map(a=>a.cells)),item.land);
    assert.equal(data.length-land.length,old.scope.marine);
    const changed=(a,b)=>a.some((x,j)=>x!==b[j]);
    const diff=k=>Object.fromEntries(['raw','scores'].map(group=>[group,probes.map((_,j)=>
        land.filter(row=>!close(row.waterTiming[group][j],row[k][group][j])).length)]));
    const result={seed,origin:item.origin,source:C.rawHash(blob),hash:C.hash(data),land:land.length,
            marine:data.length-land.length,alwaysUnder:land.filter(row=>!W.total(row.dry)).length,
            noDryQuarter:land.filter(row=>row.dry.includes(0)).length,
            spatial:land.filter(row=>changed(row.x,row.regional)).length,annualUnchanged:land.length,
            changedOrder:land.filter(row=>row.x[1]!==row.x[2]).length,
            nonzero:probes.map((_,j)=>land.filter(row=>row.waterTiming.scores[j]>0).length),
            aggregation:diff('pooled'),permutation:diff('altered'),
            example:land.find(row=>row.waterTiming.scores[2]!==row.altered.scores[2])??null};
    fs.writeFileSync(join(out,seed+'-cadence.json'),JSON.stringify(data));
    console.error(seed,result.land,result.changedOrder,result.permutation.scores);
    return result;
}

if(require.main===module){
    const support=require('./evidence/water-physical.json');
    const [q,out,...ids]=process.argv.slice(2);
    const chosen=ids.length?ids.map(id=>support.find(v=>v.seed===+id)):support;
    console.log(JSON.stringify({version:'quarter-exposure-1',tests:verify(),probes,results:chosen.map(i=>run(q,out,i))},null,1));
}
module.exports={timing,sampled,intersections,fromSource,quarterly,run,verify};
