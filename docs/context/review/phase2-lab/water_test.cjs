'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {gunzipSync}=require('node:zlib');
const C=require('./carriers.cjs');
const W=require('./water_fields.cjs');
const chain=require('./water_chain.cjs');
const cases=require('./evidence/water-physical.json');
const results=require('./evidence/water-chain.json');

function fixture(){
    // Distinct exposures. A quarter has four cells, eight steps per cell.
    const all=x=>Array(4).fill(x);
    const r={id:'drain_1',cells:4,variation:0,dry:all(24),anyLocal:all(22),
        locallyBacked:all(21),bank:all(12),renewed:all(12),paths:all(24),newPaths:all(20),flowing:all(16),
        opportunity:all(8),exchanged:all(4),positive:all(4),unmet:all(2),
        exposed:all(3),drought:all(1.5),rain:all(4),thaw:all(0),snowEnd:all(0),
        exit:all(3),exitWarm:all(2),exitRenewed:all(1)};
    const row={basinType:'exorheic',basinContinuity:.7,terminalSeaRegionIds:['sea_3']};
    const evaluate=obj=>W.measure(obj,row,8);
    const start=evaluate(r);
    const variants=[
        {...r,locallyBacked:all(14),renewed:all(8),flowing:all(16)},
        {...r,exchanged:all(2),unmet:all(3)},
        {...r,rain:all(2),drought:all(2.25)},
        // Four always-wet cell-quarters can be distributed between two cells.
        {...r,variation:.5,exposed:all(2),drought:all(1.5)}
    ];
    const controls=[];
    for(const [j,test] of variants.entries()){
        const next=evaluate(test);
        assert(next.values[j]>start.values[j],W.names[j]);
        const same=x=>x.filter((_,k)=>k!==j);
        assert.deepEqual(same(next.values),same(start.values));
        assert.deepEqual(same(next.raw),same(start.raw));
        controls.push({field:W.names[j],from:start.values[j],to:next.values[j]});
    }
    const zero=evaluate({...r,opportunity:all(0),exchanged:all(0),exposed:all(0),
                         positive:all(0),unmet:all(0),drought:all(0)});
    assert.equal(zero.conditional[1],null);
    assert.equal(zero.conditional[2],null);
    assert.equal(zero.exposure[1],0);
    const constraints=[
        {locallyBacked:all(10)}, {newPaths:all(28)}, {variation:1.1},{drought:all(4)},
        {positive:all(5)},{rain:all(Infinity)},{exchanged:all(9)},{unmet:all(NaN)},
        {renewed:all(16),bank:all(0)}, {exitWarm:all(3.1)}, {rain:all(-1)}, {drought:[]},
        {opportunity:all(0)},{locallyBacked:all(.5)}, {exposed:all(4)}, {stray:0}
    ];
    for(const mod of constraints)assert.throws(()=>evaluate({...r,...mod}));
    for(const field in r)if(field!=='id'){
        const thin={...r};
        delete thin[field];
        assert.throws(()=>evaluate(thin));
    }
    assert.deepEqual(evaluate(r),start);
    return {controls,malformed:constraints.length,removed:Object.keys(r).length-1};
}

function run(q,out,item,full){
    const file=join(out,item.seed+'-chain.json.gz');
    const data=JSON.parse(gunzipSync(fs.readFileSync(file)));
    const ref=results.find(v=>v.seed===item.seed);
    assert.equal(C.hash(data),ref.script);
    const w=C.source(q,out,item);
    C.confirm(w.groups,w.support.mesh,data.coverage);
    const basins=C.index(w.groups.riverBasins,'riverBasinId');
    let reordered=0,annualChanges=0;
    for(const r of w.support.rows){
        const basin=basins.get(r.id);
        const first=W.measure(r,basin,w.support.steps);
        const edit=Object.fromEntries(Object.entries(r).map(([k,a])=>[k,Array.isArray(a)?
            [a[0],a[2],a[1],a[3]]:a]));
        const alt=W.measure(edit,basin,w.support.steps);
        if(first.quarter[1].some((v,j)=>v!==alt.quarter[1][j]))reordered++;
        if(first.values.some((v,j)=>v!==alt.values[j]))annualChanges++;
    }
    assert(reordered>0);
    assert.equal(annualChanges,0);
    const seaOnly={};
    for(const fields of [data.food,data.scarcity])for(const [k,v] of Object.entries(fields)){
        seaOnly[k]=v.perBandScores.filter(r=>!data.coverage.climateBands[r.recordId].landCellCount&&r.value>0).length;
    }
    const result={seed:item.seed,changedOrder:reordered,annualChanges,seaOnly};
    if(!full)return result;
    const coverage=data.coverage;
    const altered=structuredClone(coverage);
    const keys=Object.keys(altered.climateBands);
    const other=keys.find(k=>altered.climateBands[k].landCellCount>0);
    delete altered.climateBands[other].riverBasinCells;
    // The historical contract permits uncovered records. Exact-coverage mode has a stronger obligation.
    assert.deepEqual(C.m.validateEnvironmentalCoverage({...w.groups,environmentalCoverage:altered}),[]);
    assert.throws(()=>C.confirm(w.groups,w.support.mesh,altered));
    const check=src=>W.interpret({...w,support:{...w.support,rows:src}},coverage);
    const rows=w.support.rows;
    const before=check(rows);
    assert.equal(before.ledger,ref.measured);
    assert.equal(C.hash(check(rows.slice().reverse()).domain),C.hash(before.domain));
    assert.deepEqual(before.domain,data.fields);
    const fake={...rows[0],variation:rows[0].variation===0?.1:0};
    for(const trial of [rows.slice(1),[...rows,rows[0]],[rows[1],...rows.slice(1)],[fake,...rows.slice(1)]])
        assert.throws(()=>check(trial));
    // Controlled intervention on one basin supplied to actual food and rhythm owners.
    const input=chain.sources(w,coverage);
    const old=input.apply(before.domain);
    assert.deepEqual(old.cadence,data.scarcity);
    assert.deepEqual(old.load,data.food);
    const chosen=rows.find(v=>W.total(v.positive)>0&&W.total(v.unmet)>0&&
        before.decisions.find(u=>u.id===v.id).values[1]>.5);
    assert(chosen);
    const basin=basins.get(chosen.id);
    // End-state response when the measured exchange request is covered in full.
    const saturated={...chosen,unmet:[0,0,0,0],exchanged:chosen.opportunity.slice()};
    const shifted=W.measure(saturated,basin,w.support.steps);
    const injected=structuredClone(before.domain);
    const target=injected.waterStress.perBasinScores.find(v=>v.recordId===chosen.id);
    assert.equal(shifted.values[1],0);
    target.value=shifted.values[1];
    const changed=input.apply(injected);
    const affected=Object.keys(coverage.climateBands).filter(k=>coverage.climateBands[k].riverBasinCells?.[chosen.id]);
    assert(affected.length>0);
    const local=chain.domains(old,changed,id=>affected.includes(id));
    const rest=chain.domains(old,changed,id=>!affected.includes(id));
    assert(Object.values(rest).every(a=>a.changed===0));
    assert(local.foodStress.changed&&local.scarcityCadence.changed);
    const restored=input.apply(before.domain);
    assert.deepEqual(restored.cadence,data.scarcity);
    assert.deepEqual(restored.load,data.food);
    result.effects={basin:chosen.id,bands:affected.length,local,rest,
                    orderRestored:true,partialCoverageRejected:true,invalidBindings:4};
    console.error(item.seed,chosen.id,affected.length);
    return result;
}

const [q,out,...ids]=process.argv.slice(2);
const tests=fixture();
const select=ids.length?ids.map(t=>cases.find(r=>r.seed===+t)):cases;
console.log(JSON.stringify({tests,worlds:select.map(item=>run(q,out,item,cases.indexOf(item)<2))},null,1));
