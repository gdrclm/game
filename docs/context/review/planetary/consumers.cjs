'use strict';
// Experimental owner adapters run in one isolated process per input.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {series,channels,hash}=require('../vertical-exchange/interface.cjs');
const version='06a2m.physical-climate.atlas-1';
const digest=x=>hash(JSON.stringify(x));
const N=32768;

function validate(bytes,expected){
    assert.equal(hash(bytes),expected,'checkpoint mismatch');
    const p=JSON.parse(bytes);
    assert.equal(p.version,version);
    assert.deepEqual(p.schema,series);
    assert.equal(p.areaBasis,'total_cell');
    assert(Number.isFinite(p.areaM2)&&p.areaM2>0);
    const id=p.identity;
    assert.equal(id.version,'worldgen-v1-06a2m-atlas-1');
    assert(Number.isInteger(id.steps)&&id.steps>0);
    assert.equal(id.year,3);
    assert.equal(id.days,90);
    for(const k of ['source','terrain','mesh','flux','start','end'])assert.match(id[k],/^[a-f0-9]{64}$/);
    const n=p.z.length;
    assert.equal(p.down.length,n);
    assert.equal(p.neighbors.length,n);
    assert(p.z.every(Number.isFinite));
    for(let i=0;i<n;i++){
        const d=p.down[i],row=p.neighbors[i];
        assert(row.length===4&&row.every(j=>j!==i&&p.neighbors[j]?.includes(i)));
        assert(d===-1||(p.z[i]>0&&row.includes(d)&&p.z[i]>p.z[d]));
    }
    assert.equal(p.temperatureK.length,4);
    assert.equal(p.seasons.length,4);
    for(const [k,s] of p.seasons.entries()){
        assert.equal(s.index,k);
        assert.equal(p.temperatureK[k].length,n);
        assert(p.temperatureK[k].every(t=>Number.isFinite(t)&&t>0));
        assert.deepEqual(Object.keys(s.data).sort(),Object.keys(series).sort());
        for(const [key,a] of Object.entries(s.data)){
            assert(Array.isArray(a)&&a.length===n);
            const max=series[key][0]==='1'?1:key==='snowDays'?90:Infinity;
            for(const x of a)assert(x===null||(Number.isFinite(x)&&x>=0&&x<=max),key);
        }
        assert.deepEqual(s.data.wetFraction,p.seasons[0].data.wetFraction);
    }
    return p;
}

function mean(cells,area,read){
    let n=0,sum=0;
    for(const i of cells){
        const x=read(i);
        if(x!==null){ assert(Number.isFinite(x)); sum+=x;n++; }
    }
    return {value:n?sum/n:null,validM2:n*area,status:n===0?'missing':n===cells.length?'observed':'partial'};
}

function aggregate(p,cells){
    assert.equal(cells.length,new Set(cells).size);
    const seasons=p.seasons.map(({data:d})=>{
        const row=Object.fromEntries(Object.keys(series).map(k=>[k,mean(cells,p.areaM2,i=>d[k][i])]));
        // Per-cell potential and actual evaporation include the water fraction.
        // On mixed cells the terrestrial share cannot be identified.
        const usable=i=>d.wetFraction[i]===0&&d.demand[i]!==null&&d.evap[i]!==null;
        const potential=mean(cells,p.areaM2,i=>usable(i)?d.demand[i]:null);
        const actual=mean(cells,p.areaM2,i=>usable(i)?d.evap[i]:null);
        row.unmetFraction=potential.value>0
            ?{...potential,value:1-actual.value/potential.value}
            :{value:null,validM2:potential.validM2,status:potential.value===0?'zero demand':'no paired terrestrial support'};
        return row;
    });
    return {id:cells[0],count:cells.length,membership:digest(cells),seasons};
}

function physical(row,channel){
    const periods=row.seasons.map(s=>Object.fromEntries(channels[channel].map(k=>[k,s[k]])));
    const evidence={periods,score:null,reason:'uncalibrated gameplay transfer'};
    if(channel==='dryness')evidence.unmetFraction=row.seasons.map(s=>s.unmetFraction);
    if(channel==='storms')evidence.reason='event cadence unmeasured';
    if(channel==='rhythm'){
        const values=periods.map(s=>s.snow);
        evidence.seasonalSnowRange=values.every(x=>x.status==='observed')?
            Math.max(...values.map(x=>x.value))-Math.min(...values.map(x=>x.value)):null;
    }
    if(channel==='hydrology')evidence.terminalTransferKg=row.terminalTransferKg;
    return evidence;
}

// Keep the original basin accumulation and outlet enumeration. Replace only
// the private planar receiver lookup by the receiver used in the water solver.
// The typed Phase 2 route bypasses legacy contrast curves for these records.
function owners(p){
    const original=vm.compileFunction,entry={},visits={};
    const bindings={
        'phase2/pressure/index.js':[
            ['inferClimateSignals','climateBand',r=>({atmosphere:physical(r,'atmosphere'),dryness:physical(r,'dryness')})],
            ['inferHydrologySignals','riverBasin',r=>physical(r,'hydrology')]],
        'phase2/rhythm/index.js':[
            ['inferSeasonalitySignals','climateBand',r=>physical(r,'rhythm')],
            ['inferStormCadenceSignals','climateBand',r=>physical(r,'storms')]]
    };
    vm.compileFunction=(src,args,opt)=>{
        const file=opt.filename.replace(/^js\/worldgen\//,'');
        const env={};
        const replace=(anchor,value)=>{
            assert.equal(src.split(anchor).length,2,anchor);
            src=src.replace(anchor,()=>value);
        };
        if(file==='macro/final-drainage.js'){
            replace('downstream[cell] = chooseDownstream(bed, width, cell);','downstream[cell] = lab.down[cell];');
            env.down=p.down;
        }else if(file==='macro/marine-climate-source.js'){
            const test='FIELDS.some(id => climate?.[id]?.values?.length !== surface.values.length)';
            replace(test,'(climate.schema===lab.version ? climate.z.length!==surface.values.length : '+test+')');
            const anchor='const mean = id => {';
            replace(anchor,'if (climate.schema===lab.version) return {cellRuns,wet};\n        '+anchor);
            env.version=version;
        }else if(file==='macro/local-water.js'){
            const anchor='const tributaries = new Uint8Array(size);';
            replace(anchor,'if (drainage.schema===lab.version) return lab.local(terminal,branches);\n        '+anchor);
            env.version=version;
            env.local=(terminal,branches)=>{
                const donors=new Map();
                for(const [i,t] of terminal.entries())if(t>=0){
                    assert(branches.has(t));
                    if(!donors.has(t))donors.set(t,[]);
                    donors.get(t).push(i);
                }
                const local=[];
                for(const [id,b] of branches){
                    const cells=donors.get(id);
                    assert.equal(cells.length,b.contributingCells);
                    const row=aggregate(p,cells);
                    row.schema=version;
                    row.terminalTransferKg=p.seasons.map(({data})=>{
                        if(b.receivingCellIndex<0||data.runoff[id]===null)return null;
                        return data.runoff[id]*p.areaM2;
                    });
                    local.push({id,receiver:b.receivingCellIndex,row});
                }
                return local;
            };
        }else if(bindings[file]){
            for(const [name,arg,fn] of bindings[file]){
                const anchor=src.split('\n').find(l=>l.includes('function '+name+'('));
                assert(anchor?.endsWith('{'));
                replace(anchor,anchor+'\n        if ('+arg+'.schema===lab.version) return lab.'+name+'('+arg+');');
                visits[name]=0;
                env[name]=r=>{visits[name]++;return fn(r);};
            }
            env.version=version;
            env.expose=objects=>Object.assign(entry,objects);
            const names=bindings[file].map(([name])=>name).join(',');
            const end=src.lastIndexOf('})();');
            assert(end>0);
            src=src.slice(0,end)+'lab.expose({'+names+'});\n'+src.slice(end);
        }else return original(src,args,opt);
        const call=original(src,[...args,'lab'],opt);
        return (...values)=>call(...values,env);
    };
    try{
        const {worldgenMacro:m}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
        const drainage=m.routeSurfaceDrainage({signed:p.z,width:256,receiverAt:()=> 'water'});
        assert.deepEqual(drainage.downstreamCellIndices,p.down);
        const local=m.measureLocalWater({signed:p.z,width:256,drainage:{...drainage,schema:version}});
        const waterSource=cells=>{
            const {cellRuns,wet}=m.measureMarineClimate({seaRegionId:'wet_'+cells[0]},
                {cellIndices:cells},{values:p.z,width:256},{schema:version,z:p.z});
            assert.equal(wet.length,cells.length);
            return {support:'wet_centers',runs:digest(cellRuns),count:wet.length};
        };
        return {entry,visits,drainage,local,waterSource};
    }finally{vm.compileFunction=original;}
}

// Classify by measured phase windows. Wet centers have their own support,
// including cold water. Do not copy nearest land, interpolate a game score,
// or infer events from a period total.
function zones(p){
    const code=p.z.map((z,i)=>(z>0?'land':'water')+p.temperatureK.map(t=>t[i]>=273.15?1:0).join(''));
    const seen=new Set(),zones=[];
    for(const [id,kind] of code.entries()){
        if(seen.has(id))continue;
        const cells=[id];
        seen.add(id);
        for(const i of cells)for(const j of p.neighbors[i])if(!seen.has(j)&&code[j]===kind){
            cells.push(j);seen.add(j);
        }
        zones.push({kind,cells});
    }
    assert.equal(seen.size,p.z.length);
    return zones;
}

function processFields(p){
    const {entry,visits,drainage:d,local,waterSource}=owners(p);
    const groups={land:[],water:[],basins:[]};
    for(const {kind,cells} of zones(p)){
        const key=kind.startsWith('water')?'water':'land';
        const source=key==='water'?waterSource(cells):{support:'land_centers'};
        const r={...aggregate(p,cells),schema:version};
        const pressure=entry.inferClimateSignals(r);
        groups[key].push({id:r.id,count:r.count,membership:r.membership,kind,source,...pressure,
            rhythm:entry.inferSeasonalitySignals(r),storms:entry.inferStormCadenceSignals(r)});
    }
    for(const {id,receiver,row} of local){
        groups.basins.push({id,count:row.count,membership:row.membership,receiver,
            hydrology:entry.inferHydrologySignals(row)});
    }
    assert.equal(groups.land.reduce((s,r)=>s+r.count,0),d.summary.landCellCount);
    assert.equal(groups.basins.reduce((s,r)=>s+r.count,0),d.summary.landCellCount);
    const land=p.z.flatMap((z,i)=>z>0?[i]:[]);
    const hydrology=p.seasons.map(({data},s)=>{
        const a=mean(land,p.areaM2,i=>data.film[i]);
        const out=groups.basins.filter(r=>r.receiver>=0).map(r=>r.hydrology.terminalTransferKg[s]);
        return {endFilm:a,returnedKg:out.length&&out.every(Number.isFinite)?out.reduce((s,x)=>s+x,0):null};
    });
    const describe=rows=>{
        const largest=rows.reduce((a,b)=>a&&a.count>=b.count?a:b,null);
        return {records:rows.length,cells:rows.reduce((a,b)=>a+b.count,0),digest:digest(rows),largest};
    };
    return {visits,hydrology,regional:p.regional,...Object.fromEntries(Object.entries(groups).map(([k,r])=>[k,describe(r)]))};
}

if(require.main===module){
    const raw=fs.readFileSync(0);
    const p=validate(raw,process.argv[2]);
    assert.equal(p.z.length,N);
    const out=processFields(p);
    assert(Object.values(out.visits).every(n=>n>0));
    console.log(JSON.stringify({checkpoint:{version,sha256:hash(raw),identity:p.identity,areaM2:p.areaM2},...out},null,1));
}
module.exports={version,validate,physical,aggregate,zones,processFields,digest};
