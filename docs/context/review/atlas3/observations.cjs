'use strict';
// Physical records share no defaults, game scores or generated fields with a runtime package.
const fs=require('node:fs'), assert=require('node:assert/strict');
const {series,channels,hash}=require('../vertical-exchange/interface.cjs');
const {footprints,connect}=require('./regions.cjs');
const version='06a2m.physical-climate.atlas-3';
const schema={...series,convective:['kg/m2','season'],starts:['episodes','season'],activeSeconds:['s','season'],wetFraction:['1','end_area_fraction'],lake:['kg/m2','end'],
    inundated:['1','lake_any_step'],terminal:['kg/m2','direct_ocean_donor'],spill:['kg/m2','cascade_ocean_receiver']};
const contract={version,schema};
const reads={...channels,storms:[...channels.storms,'convective','starts','activeSeconds'],dryness:[...channels.dryness,'inundated','wetFraction'],
    hydrology:[...channels.hydrology,'lake','inundated','terminal','spill']};
const digest=x=>hash(JSON.stringify(x));
const reasons={
    atmosphere:'Column saturation has no humidityBias or thermal exposure calibration',
    dryness:'Unmet evaporation cannot determine the dry-band bonus or soil water',
    hydrology:'Mass and outlet flux cannot determine water reliability or access',
    rhythm:'Four seasonal samples do not measure cycle predictability',
    storms:'Convective episodes lack storm intensity, winds and observed clustering'
};

function validate(raw,expected){
    assert.equal(hash(raw),expected,'checkpoint mismatch');
    const p=JSON.parse(raw),id=p.identity,n=p.z.length;
    assert.equal(p.version,version);
    assert.deepEqual(p.schema,schema);
    assert.equal(id.version,'worldgen-v1-06a2m-atlas-3');
    assert.equal(id.year,3);
    assert.equal(id.days,90);
    for(const x of [id.steps,p.width])assert(Number.isSafeInteger(x)&&x>0);
    for(const x of [id.seed,...['macroGeographySeed','pressureSeed','rhythmSeed'].map(k=>id.streams[k])])
        assert(Number.isSafeInteger(x)&&x>=0&&x<2**32);
    for(const value of [p.observationHash,p.regional.geometry,id.source,id.terrain,id.mesh,id.flux,id.start,id.end])
        assert.match(value,/^[0-9a-f]{64}$/);
    assert.equal(p.areaBasis,'total_cell');
    assert(Number.isFinite(p.areaM2)&&p.areaM2>0);
    assert(n>0&&n%p.width===0&&p.z.every(Number.isFinite));
    assert.equal(p.plate.length,n);
    assert(p.plate.every(v=>Number.isSafeInteger(v)&&v>=0));
    assert.equal(p.down.length,n);
    assert.equal(p.basin.length,n);
    assert(p.ocean.length===n&&p.ocean.every((v,i)=>typeof v==='boolean'&&(!v||p.z[i]<=0)));
    const islands=p.regional.islands.flat();
    assert(islands.every(i=>Number.isSafeInteger(i)&&p.z[i]>0));
    assert.equal(new Set(islands).size,islands.length);
    assert.equal(p.neighbors.length,n);
    assert.equal(p.regional.subdivision,8);
    assert.equal(p.regional.parents.length,new Set(p.regional.parents).size);
    assert(p.regional.parents.every(i=>Number.isSafeInteger(i)&&i>=0&&i<n));
    for(let i=0;i<n;i++){
        const d=p.down[i],row=p.neighbors[i];
        assert(row.length===4&&row.every(j=>Number.isInteger(j)&&j!==i&&p.neighbors[j]?.includes(i)));
        assert(d===-1||(p.z[i]>0&&row.includes(d)&&p.z[i]>p.z[d]));
    }
    assert.equal(p.seasons.length,4);
    assert.equal(p.temperatureK.length,4);
    for(const [s,{index,data:d}] of p.seasons.entries()){
        assert.equal(s,index);
        assert(p.temperatureK[s].length===n&&p.temperatureK[s].every(t=>Number.isFinite(t)&&t>0));
        assert.deepEqual(Object.keys(d).sort(),Object.keys(schema).sort());
        for(const [key,a] of Object.entries(d)){
            assert(Array.isArray(a)&&a.length===n);
            const max=schema[key][0]==='1'?1:key==='snowDays'?90:Infinity;
            for(const x of a)assert(x===null||(Number.isFinite(x)&&x>=0&&x<=max),key);
        }
        for(let i=0;i<n;i++){
            const ocean=p.z[i]<=0, to=p.down[i], wet=d.wetFraction[i], lake=d.lake[i];
            assert(d.starts[i]===null||(Number.isInteger(d.starts[i])&&d.starts[i]<=id.steps));
            assert(d.activeSeconds[i]===null||d.activeSeconds[i]<=90*86400+1e-8);
            assert([null,0,1].includes(d.inundated[i]));
            assert([null,0,1].includes(wet));
            if(ocean)assert(!lake&&!d.film[i]&&!d.inundated[i]&&wet!==0);
            else assert(!d.open[i]&&!d.spill[i]);
            if(!ocean&&lake!==null&&wet!==null)assert.equal(wet,Number(lake>0));
            if(lake>0)assert(!d.film[i]&&d.inundated[i]!==0);
            if(p.temperatureK[s][i]<273.15)assert(!d.film[i]&&!d.open[i]);
            if(to<0)assert(!d.runoff[i]);
            if(to<0||p.z[to]>0)assert(!d.terminal[i]);
            else if(d.terminal[i]!==null&&d.runoff[i]!==null)assert.equal(d.terminal[i],d.runoff[i]);
        }
    }
    return p;
}

function mean(cells,area,read){
    let n=0,sum=0;
    for(const i of cells){
        const x=read(i);
        if(x!==null){assert(Number.isFinite(x));sum+=x;n++;}
    }
    return {value:n?sum/n:null,validM2:n*area,status:n===0?'missing':n===cells.length?'observed':'partial'};
}

function aggregate(p,cells){
    assert(cells.length===new Set(cells).size&&cells.every(i=>Number.isSafeInteger(i)&&i>=0&&i<p.z.length));
    const seasons=p.seasons.map(({data:d})=>{
        const row=Object.fromEntries(Object.keys(schema).map(k=>[k,mean(cells,p.areaM2,i=>d[k][i])]));
        const paired=i=>d.wetFraction[i]===0&&d.inundated[i]===0&&d.demand[i]!==null&&d.evap[i]!==null;
        const potential=mean(cells,p.areaM2,i=>paired(i)?d.demand[i]:null);
        const actual=mean(cells,p.areaM2,i=>paired(i)?d.evap[i]:null);
        row.unmetFraction=potential.value>0
            ?{...potential,value:1-actual.value/potential.value}
            :{...potential,value:null,status:potential.value===0?'zero demand':'no paired terrestrial support'};
        return row;
    });
    return {schema:version,id:cells[0],count:cells.length,membership:digest(cells),seasons};
}

function physical(row,channel){
    const periods=row.seasons.map(s=>Object.fromEntries(reads[channel].map(k=>[k,s[k]])));
    const evidence={periods,score:null,reason:reasons[channel]};
    if(channel==='dryness')evidence.unmetFraction=row.seasons.map(s=>s.unmetFraction);
    if(channel==='rhythm'){
        const values=periods.map(s=>s.snow);
        evidence.seasonalSnowRange=values.every(x=>x.status==='observed')?
            Math.max(...values.map(x=>x.value))-Math.min(...values.map(x=>x.value)):null;
    }
    if(channel==='hydrology')evidence.terminalTransferKg=row.terminalTransferKg;
    if(channel==='storms') evidence.occupancy=row.seasons.map(s=>
        s.activeSeconds.status==='observed'?s.activeSeconds.value/(90*86400):null);
    if(channel==='rhythm'){
        const totals=row.seasons.map(s=>s.rain.status==='observed'&&s.snowfall.status==='observed'
            ?s.rain.value+s.snowfall.value:null);
        const sum=totals.reduce((a,x)=>a+x,0);
        evidence.seasonalConcentration=totals.every(Number.isFinite)&&sum>0?
            totals.reduce((a,v)=>a+Math.abs(v/sum-.25),0)/1.5:null;
    }
    return evidence;
}

// Include both the water domain (cascade recipients) and bed catchments
// (direct outlet donors). Pool extent is an observation, never a new sea ID.
function branches(p,terminal,byOutlet){
    const donors=new Map(),cover=footprints(p);
    for(const [i,t] of terminal.entries())if(t>=0){
        assert(byOutlet.has(t));
        if(!donors.has(t))donors.set(t,[]);
        donors.get(t).push(i);
    }
    return Array.from(byOutlet,([id,b])=>{
        const cells=donors.get(id);
        assert.equal(cells.length,b.contributingCells);
        const row=aggregate(p,cells);
        const receiver=b.receivingCellIndex;
        const terminalTransferKg=p.seasons.map(({data})=>
            receiver<0||data.terminal[id]===null?null:data.terminal[id]*p.areaM2);
        return {...row,...cover.link(cells),supportCells:cells,id,receiver,terminalTransferKg,riverBasinId:b.catchmentId,catchmentScale:null,basinContinuity:null};
    });
}

function regional(p){
    const {parents,geometry,subdivision}=p.regional, n=subdivision**2;
    const support=aggregate(p,parents);
    // Each parent is fully partitioned. A uniform value is represented by
    // (parent, multiplicity) instead of materialising 64 identical records.
    const areas=parents.length*p.areaM2;
    const totals=support.seasons.map((row,s)=>{
        const mass={};
        for(const key of ['rain','snowfall','snow','melt','film','lake','open']){
            const m=row[key];
            if(m.status!=='observed'){mass[key]=null;continue;}
            const sum=parents.reduce((a,i)=>a+(p.seasons[s].data[key][i]*(p.areaM2/n))*n,0);
            assert(Math.abs(sum-m.value*areas)<=1e-10*Math.max(1,sum));
            mass[key]=sum;
        }
        return mass;
    });
    const fine=new Set(parents);
    const islands=p.regional.islands.map(cells=>{
        const local=aggregate(p,cells);
        const covered=cells.filter(i=>fine.has(i)).length;
        return {id:local.id,count:local.count,membership:local.membership,
            fineM2:covered*p.areaM2,coarseM2:(cells.length-covered)*p.areaM2,
            seasons:local.seasons.map(({rain,film,lake,snow,wetFraction})=>({rain,film,lake,snow,wetFraction}))};
    });
    return {geometry,islands:describe(islands),parents:support.membership,fineCells:parents.length*n,cellAreaM2:p.areaM2/n,
        coverageM2:areas,totalsKg:totals,uniformSubcells:true,localDelivery:null};
}

module.exports={contract,validate,digest,aggregate,physical,reads,branches,regional};

// Both the partial record contracts and the strict engine see the same rows.
// Do not insert defaults, a success report or empty replacement collections.
function strict(m,e,candidate,streams){
    const inspect=(rows,check,field)=>{
        const rejected=rows.map(check).filter(r=>!r.isValid);
        assert.equal(rejected.length,rows.length);
        if(rejected.length)assert(rejected.every(r=>r.errors.some(s=>s.includes(field))));
        return {invalid:rejected.length,first:rejected[0]?.errors};
    };
    const bands=inspect(candidate.climateBands,m.validateClimateBandRecord,'humidityBias');
    const basins=inspect(candidate.riverBasins,m.validateRiverBasinRecord,'catchmentScale');
    const macro=m.validateMacroGeographyPackage(candidate,{requireSemanticCompleteness:true});
    const intake=e.validatePhase2MacroGeographyPackageIntake(candidate);
    assert(!macro.isValid&&!intake.isValid);
    const engine=e.createPhase2Engine();
    assert.throws(()=>engine.run({macroGeographyPackage:candidate,pressureSeed:streams.pressureSeed,
        rhythmSeed:streams.rhythmSeed}),/Invalid MacroGeographyPackage intake:/);
    return {bands,basins,macroErrors:macro.errors,engine:engine.version,
        intakeErrors:intake.issues.map(r=>[r.code,r.path]),status:'blocked_at_intake',
        strictSynthesis:false,exported:false,importAttempted:false};
}

function describe(rows){
    const largest=rows.reduce((a,b)=>a&&a.count>=b.count?a:b,null);
    return {records:rows.length,cells:rows.reduce((a,b)=>a+b.count,0),digest:digest(rows),largest};
}

function processFields(p){
    const {m,e,lab,visits}=require('./observations.owners.cjs')(p);
    const {streams}=p.identity;
    const worldBounds={width:p.width,height:p.z.length/p.width};
    const climate={schema:version,z:p.z};
    const surface={values:p.z,...worldBounds};
    const cover=footprints(p);
    const classAt=Array(p.z.length);
    const climateBands=lab.classify(climate).map(({kind,cells})=>{
        const row=aggregate(p,cells);
        for(const c of cells)classAt[c]='thermal_'+row.id;
        const source={support:'land_centers'};
        if(kind.startsWith('water')){
            const {cellRuns,wet}=m.measureMarineClimate({seaRegionId:'wet_'+row.id},
                {cellIndices:cells},surface,climate);
            assert.equal(wet.length,cells.length);
            assert(cells.every(i=>p.ocean[i]===p.ocean[row.id]));
            Object.assign(source,{support:p.ocean[row.id]?'ocean':'inland_permanent',runs:digest(cellRuns),count:wet.length});
        }
        return {...row,...cover.link(cells),kind,source,climateBandId:'thermal_'+row.id,
            temperatureBias:null,humidityBias:null,seasonalityBias:null};
    });
    const drainage=m.routeSurfaceDrainage({signed:p.z,width:p.width,receiverAt:i=>p.ocean[i]?'ocean':'inland_water'});
    assert.deepEqual(drainage.downstreamCellIndices,p.down);
    for(const [i,t] of drainage.terminalLandCellIndices.entries()){
        const end=t<0||p.down[t]<0?t:p.down[t];
        assert.equal(end,p.basin[i],'drainage and hydrology disagree');
    }
    const riverBasins=m.measureLocalWater({signed:p.z,width:p.width,drainage:{...drainage,schema:version}});
    const projection=m.buildRegionalIslandEnvironment(undefined,surface,climate,worldBounds);
    for(const r of riverBasins){
        const overlap=new Map();
        for(const cell of r.supportCells){
            const key=classAt[cell];
            assert(key);
            overlap.set(key,(overlap.get(key)||0)+1);
        }
        r.climateBandIds=[...overlap.keys()].sort((a,b)=>overlap.get(b)-overlap.get(a)||(a<b?-1:1));
        r.primaryClimateBandId=r.climateBandIds[0];
        delete r.supportCells;
    }
    connect(p,climateBands,riverBasins,cover);
    const fields={climateBands,riverBasins,reliefRegions:cover.reliefRegions,seaRegions:cover.seaRegions};
    const candidate={...fields,macroSeed:streams.macroGeographySeed,worldBounds,version:p.identity.version};
    const gate=strict(m,e,candidate,streams);
    // Diagnostic path only. Index the two observed collections with the
    // canonical ID definitions, never assert that this is a full input bundle.
    const input={schema:version,inputBundle:{recordCollections:{physical:fields}}};
    const binding={};
    for(const [type,rows] of Object.entries(fields)){
        const issues=[];
        const index=lab.bind(input.inputBundle,type,issues);
        assert.deepEqual(issues,[]);
        assert.equal(index.indexedCount,rows.length);
        for(const ref of index.recordRefs)assert.equal(ref.recordId,rows[ref.sourceIndex][ref.idField]);
        binding[type]={count:index.indexedCount,refs:digest(index.recordRefs)};
    }
    const pressure={deterministicSeed:streams.pressureSeed};
    const rhythm={deterministicSeed:streams.rhythmSeed};
    const load=e.createClimateBurdenInterpreter(pressure).run(input);
    const hydro=e.createHydrologyStressGenerator(pressure).run(input);
    const cycles=e.createSeasonalityInterpreter(rhythm).run(input);
    const storms=e.createStormCadenceInterpreter(rhythm).run(input);
    const groups={land:[],water:[],basins:[]};
    for(const [k,{id,kind,source,count,membership}] of climateBands.entries()){
        const domain=kind.startsWith('water')?'water':'land';
        const row={id,kind,source,count,membership,...load[k],rhythm:cycles[k],storms:storms[k]};
        // Permanent water receives the cascade, not the overland drainage.
        if(domain==='water')row.cascade=climateBands[k].seasons.map(s=>s.spill);
        groups[domain].push(row);
    }
    for(const [k,{id,receiver,count,membership}] of riverBasins.entries())
        groups.basins.push({id,receiver,count,membership,hydrology:hydro[k]});
    const {land,water,basins}=Object.fromEntries(Object.entries(groups).map(([k,rows])=>[k,describe(rows)]));
    assert.equal(land.cells,drainage.summary.landCellCount);
    assert.equal(basins.cells,land.cells);
    assert.equal(land.cells+water.cells,p.z.length);
    assert.equal(visits.inferHydrologySignals,basins.records);
    const bed=p.z.flatMap((z,i)=>z>0?[i]:[]);
    const hydrology=p.seasons.map(({data:d},s)=>{
        const exits=groups.basins.filter(r=>r.receiver>=0).map(r=>r.hydrology.terminalTransferKg[s]);
        const receiving=groups.water.map(r=>r.cascade[s]);
        const directKg=exits.every(Number.isFinite)?exits.reduce((a,b)=>a+b,0):null;
        const spillKg=receiving.every(v=>v.status==='observed')?
            receiving.reduce((a,v)=>a+v.value*v.validM2,0):null;
        return {directKg,spillKg,returnedKg:directKg===null||spillKg===null?null:directKg+spillKg,
            endLake:mean(bed,p.areaM2,i=>d.lake[i]),endFilm:mean(bed,p.areaM2,i=>d.film[i]),
            endWet:mean(bed,p.areaM2,i=>d.wetFraction[i]),anyLake:mean(bed,p.areaM2,i=>d.inundated[i])};
    });
    const references={relief:digest(cover.reliefRegions),sea:digest(cover.seaRegions),
        bands:digest(climateBands.map(b=>[b.reliefRegionIds,b.seaRegionIds])),
        basins:digest(riverBasins.map(b=>[b.reliefRegionIds,b.terminalSeaRegionIds,b.climateBandIds])),
        submerged:cover.reliefRegions.filter(r=>r.reliefType==='submerged').length,
        connectedOutlets:riverBasins.filter(b=>b.terminalSeaRegionIds.length).length};
    return {references,visits,binding,strict:gate,regional:projection,hydrology,land,water,basins};
}
module.exports.processFields=processFields;

if(require.main===module){
    const raw=fs.readFileSync(0);
    const p=validate(raw,process.argv[2]);
    assert.equal(p.z.length,32768);
    const result=processFields(p);
    assert(Object.values(result.visits).every(n=>n>0));
    const checkpoint={version,sha256:hash(raw),identity:p.identity,areaM2:p.areaM2,observationHash:p.observationHash};
    console.log(JSON.stringify({checkpoint,...result},null,1));
}
