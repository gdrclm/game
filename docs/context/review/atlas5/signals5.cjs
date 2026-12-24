'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {hash,version:previous}=require('../atlas4/core.cjs');
const {owner,systems}=require('../atlas4/private-owner.cjs').session();
const {cyclic,createObservedOwner}=require('./observed5.cjs');
const pressure=owner('phase2/pressure/index.js',
    'CLIMATE_BURDEN_CONTRAST_POLICY,applyContrastCurve,applyThresholdContrast,roundValue,clamp01,inferClimateSignals');
const rhythm=owner('phase2/rhythm/index.js',
    'SEASONALITY_TIMING_POLICY,applyThresholdContrast,roundValue,clamp01,inferSeasonalitySignals');
const models=createObservedOwner(pressure,rhythm);
const subset=(v,t)=>Object.fromEntries(Object.keys(t).map(k=>[k,v[k]]));
const selected=(r,s)=>({...models.burden(r),...models.timing(r,s)});
const earlier=(row,template)=>subset({...pressure.inferClimateSignals(row),
                                    ...rhythm.inferSeasonalitySignals(row)},template);

function requireSources({seed,streams,signature,version,owner}){
    assert([previous,'worldgen-v1-06a2m-atlas-5'].includes(version));
    assert.equal(owner,'atlas5-observed-climate-1');
    assert(Number.isInteger(seed)&&seed>=0&&seed<=4294967295);
    assert(typeof signature==='string'&&/^[a-f0-9]{64}$/.test(signature));
    const p=systems.worldgenPhase0;
    assert.deepEqual(streams,p.createPhase0World(seed,{},p.causalStreams.version).worldSubSeedMap);
}

function controls(){
    const row={temperatureBias:.5,humidityBias:.72,seasonalityBias:.5,seaRegionIds:[],bandType:'wet_temperate'};
    const dry=[0,0,0,0],flat=[1,1,1,1],p=[4,0,0,0],q=[0,4,0,0];
    const aligned=[...flat,...p,...p];
    const shifted=[...flat,...p,...q];
    assert.equal(cyclic(aligned).coherent,1);
    assert.equal(cyclic(shifted).coherent,0);
    assert.equal(cyclic([...flat,...q,...q]).coherent,1);
    assert.equal(cyclic([...flat,...flat,...flat]).coherent,0);
    assert.equal(cyclic([...flat,...dry,...p]).overlap[1],null);
    assert.equal(cyclic([...flat,...dry,...p]).coherent,0);
    assert.deepEqual(selected(row,aligned.map(v=>v*1e-42)),selected(row,aligned));
    assert.deepEqual(selected(row,aligned),selected({...row,bandType:'arid'},aligned));
    assert.deepEqual(models.timing({...row,humidityBias:.05},aligned),models.timing(row,aligned));
    assert.notDeepEqual(models.timing(row,aligned),models.timing(row,shifted));
    assert.notDeepEqual(models.burden(row),models.burden({...row,humidityBias:.05}));
    const original=selected(row,aligned);
    assert.notDeepEqual(earlier(row,original),earlier({...row,bandType:'humid_temperate'},original));
    const grid=Array.from(new Set([0,1,...[.16,.34,.52,.72].flatMap(h=>[h-1.e-8,h,h+1.e-8]),
                         ...Array.from({length:1001},(_,i)=>i/1000)])).sort((a,b)=>a-b);
    let transitions=0;
    for(const n of [0,1,2,4])for(const t of [0,.48,.5,.52,1]){
        let a=null;
        for(const h of grid){
            const r={...row,temperatureBias:t,humidityBias:h,seaRegionIds:Array.from({length:n},(_,i)=>'sea_'+i)};
            const v=selected(r,aligned);
            if(a){
                assert(v.humiditySignal>=a.humiditySignal&&v.drynessSignal<=a.drynessSignal);
                transitions++;
            }
            const base={...models.burden(r),...models.ablateTiming(r)};
            // This comparison alone excludes all nominal bonuses in the historic code.
            // Neither record nor production interpreter is used as output of this test.
            assert.deepEqual(earlier({...r,bandType:'temperate'},base),base);
            a=v;
        }
    }
    const edge=[.16,.34,.52,.72].map(h=>[h-1.e-8,h].map(v=>({h:v,...selected({...row,humidityBias:v},aligned)})));
    for(const [a,b] of edge){
        assert(Math.abs(a.drynessSignal-b.drynessSignal)<=.0000011);
        assert(Math.abs(a.humiditySignal-b.humiditySignal)<=.0000011);
    }
    for(const k of ['temperatureBias','humidityBias','seasonalityBias']){
        for(const v of [undefined,NaN,null,-.001,1.001,Infinity])assert.throws(()=>selected({...row,[k]:v},aligned));
    }
    for(const series of [null,aligned.slice(1),aligned.concat(1),[...aligned.slice(1),null],
            [...aligned.slice(1),-1],[...aligned.slice(1),Infinity],Array(12)])assert.throws(()=>selected(row,series));
    for(const v of [null,[''],['q','q']])assert.throws(()=>selected({...row,seaRegionIds:v},aligned));
    assert.deepEqual(selected(row,aligned),original);
    const seed=3185,p0=systems.worldgenPhase0;
    const source={seed,version:previous,owner:'atlas5-observed-climate-1',signature:hash(original),
        streams:p0.createPhase0World(seed,{},p0.causalStreams.version).worldSubSeedMap};
    requireSources(source);
    const wrong=[{seed:seed+1},{version:undefined},{owner:'other'},{signature:'short'},
        {streams:{...source.streams,rhythmSeed:source.streams.pressureSeed}}];
    for(const config of wrong)assert.throws(()=>requireSources({...source,...config}));
    return {transitions,edge,invalid:28,rejectedSources:wrong.length,aligned:original,shifted:selected(row,shifted),restored:true,
            pressure:pressure.CLIMATE_BURDEN_CONTRAST_POLICY.policyId,
            timing:rhythm.SEASONALITY_TIMING_POLICY.policyId};
}

function project(payload){
    const {rows,seed,streams,signature,seaIds}=payload;
    assert.equal(new Set(seaIds).size,seaIds.length);
    requireSources(payload);
    assert(Array.isArray(rows)&&rows.length>0);
    const check=systems.worldgenMacro.validateClimateBandRecord;
    const ids=new Set();
    const seen=new Set(seaIds);
    const projections=[];
    const stats={label:0,temporal:0,arid:0,wet:0,heating:0,drying:0,shift:0,missing:0,onlyTrace:0,return:0};
    for(const {record,series,cells,overlap,concentration,source} of rows){
        const id=record.climateBandId;
        assert(check(record).isValid&&!ids.has(id));
        assert(record.seaRegionIds.every(key=>seen.has(key)));
        assert(Number.isInteger(cells)&&cells>0&&source===signature);
        ids.add(id);
        const v=selected(record,series);
        const raw=earlier(record,v);
        const before={...models.burden(record),...models.ablateTiming(record)};
        const cycle=cyclic(series);
        for(const [a,b] of [...cycle.overlap.map((k,j)=>[k,overlap[j]]),
                ...cycle.years.map((k,j)=>[k.concentration,concentration[j]])]){
            if(a===null||b===null)assert.equal(a,b);
            else assert(Math.abs(a-b)<1.e-13);
        }
        const renamed={...record,bandType:'arid_wet_humid_dry_seasonal_monsoon'};
        assert.deepEqual(selected(renamed,series),v);
        assert.deepEqual(earlier({...record,bandType:'temperate'},v),before);
        const moisture={...record,humidityBias:record.humidityBias===0 ? 1 : 0};
        const d=selected(moisture,series);
        assert.deepEqual(models.timing(moisture,series),models.timing(record,series));
        assert.equal(d.coldSignal,v.coldSignal);
        assert.equal(d.heatSignal,v.heatSignal);
        const temp={...record,temperatureBias:record.temperatureBias>.5 ? 0 : 1};
        const h=selected(temp,series);
        assert.equal(h.humiditySignal,v.humiditySignal);
        assert.equal(h.drynessSignal,v.drynessSignal);
        const moved=series.slice(0,8).concat(series.slice(9),series[8]);
        const shift=selected(record,moved);
        for(const k of Object.keys(models.burden(record)))assert.equal(shift[k],v[k]);
        for(const x of Object.values(v))assert(Number.isFinite(x)&&x>=0&&x<=1);
        stats.shift+=Number(hash(shift)!==hash(v));
        stats.heating+=Number(h.coldSignal!==v.coldSignal||h.heatSignal!==v.heatSignal);
        stats.drying+=Number(d.drynessSignal!==v.drynessSignal||d.humiditySignal!==v.humiditySignal);
        stats.missing+=Number(!cycle.present);
        stats.onlyTrace+=Number(cycle.present&&cycle.years.slice(1).some(y=>y.total<1.e-9));
        stats.wet+=Number(record.bandType.startsWith('wet_')&&v.humiditySignal!==raw.humiditySignal);
        stats.arid+=Number(record.bandType.startsWith('arid_'));
        stats.label+=Number(hash(before)!==hash(raw));
        stats.temporal+=Number(hash(v)!==hash(before));
        assert.deepEqual(selected(record,series),v);
        stats.return++;
        projections.push({id,cells,raw,before,value:v,cycle:cycle.coherent});
    }
    const ordered=projections.slice().sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
    const fields=Object.keys(projections[0].value);
    const order=rows.slice().reverse().map(({record,series})=>({id:record.climateBandId,
        value:selected(record,series)})).sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
    assert.equal(hash(order),hash(ordered.map(({id,value})=>({id,value}))));
    const physical={climateBands:rows.map(v=>v.record)};
    const legacy={};
    const p=systems.worldgenPhase2;
    const table=new Map(ordered.map(v=>[v.id,v.raw]));
    for(const interpreter of [p.createClimateBurdenInterpreter({deterministicSeed:streams.pressureSeed}),
             p.createSeasonalityInterpreter({deterministicSeed:streams.rhythmSeed})]){
        const bare=interpreter.run({inputBundle:{recordCollections:{physical}}});
        for(const [k,v] of Object.entries(bare.domain)){
            assert.equal(v.perBandScores.length,table.size);
            for(const r of v.perBandScores)assert.equal(r.value,table.get(r.recordId)[r.signalKey]);
            legacy[k]=hash(v.perBandScores);
        }
    }
    return {signature,seed,stats,legacy,fields,hash:hash(ordered),projections};
}

if(require.main===module){
    let out;
    if(process.argv[2]==='controls')out=controls();
    else{
        const buf=fs.readFileSync(0);
        assert.equal(createHash('sha256').update(buf).digest('hex'),process.argv[2]);
        out=project(JSON.parse(buf));
    }
    process.stdout.write(JSON.stringify(out,null,1)+'\n');
}
module.exports={controls,project,selected};
