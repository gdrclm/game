'use strict';
// Load with -r before air-balance/partial.cjs, in a fresh lab process.
// Bind measurements at the real coverage, pressure and rhythm call sites.
// Preserve the historical return values and capture observations separately.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const {hash,validate,aggregate,inputs}=require('./interface.cjs');
const i=Number(process.argv[5]),root=path.resolve(process.argv[3],'..');
const pair=require('../procedural/results.json').pairs[i];
const w=pair.integrated,seed=w.seed;
const base=require('../air-balance/evidence/wall/'+seed+'.json');
const prefix=path.join(root,'published',String(seed));
const pin=JSON.parse(fs.readFileSync(prefix+'-pin.json'));
assert.deepEqual(pin,require('./evidence/pins.json')[seed]);
const physical=validate(fs.readFileSync(prefix+'.json'),pin);
const id=physical.identity;
assert.equal(id.seed,seed);
assert.equal(id.terrain,w.final.signed);
assert.equal(id.flux,base.meta.fluxHash);
assert.equal(id.source,base.info.source);
assert.equal(id.boundary,'wall');
assert.equal(id.tau,1000);
assert.equal(id.dx,base.info.dx);
assert.deepEqual([id.width,id.height],[256,128]);
assert.equal(id.streams,hash(JSON.stringify(w.streams)));
const collections={},calls={},visits={},records={};
let builds=0;
function coverage(climate,basins){
    builds++;
    for(const [name,index] of Object.entries({climate,basins})){
        const members=new Map();
        for(const [pos,key] of index.byCell.entries())if(key){
            if(!members.has(key))members.set(key,[]);
            members.get(key).push(pos);
        }
        const entries={};
        for(const [key,row] of index.byId){
            const cells=members.get(key)||[];
            assert.equal(row.landCellCount,cells.length);
            entries[key]={membership:hash(JSON.stringify(cells)),observation:aggregate(physical,cells)};
        }
        collections[name]=entries;
    }
}
function attach(key,rec){
    const basin=key==='hydrology';
    const name=rec[basin?'riverBasinId':'climateBandId'];
    const r=collections[basin?'basins':'climate']?.[name];
    assert(r,'no measured support for '+key+' '+name);
    const channels=key==='atmosphere'?['atmosphere','dryness']:[key];
    for(const channel of channels){
        visits[channel]=(visits[channel]||0)+1;
        const row={membership:r.membership,cells:r.observation.cells,...inputs(r.observation,channel)};
        (calls[channel]??={})[name]=row;
        (records[channel]??={})[name]=hash(JSON.stringify(rec));
    }
}
const compile=vm.compileFunction;
vm.compileFunction=(src,args,opt)=>{
    const filename=opt?.filename||'';
    const hooks=filename.endsWith('/environmental-coverage.js')?[
        ['countIntersections(size, relief, climate,','airObservation(climate,basins);',false]]:
        filename.endsWith('/phase2/pressure/index.js')?[
            ['function inferClimateSignals(climateBand = {}) {',"airObservation('atmosphere',climateBand);",true],
            ['function inferHydrologySignals(riverBasin = {}, mountainIndex = {}, seaRegionIndex = {}) {',
                "airObservation('hydrology',riverBasin);",true]]:
        filename.endsWith('/phase2/rhythm/index.js')?[
            ['function inferSeasonalitySignals(climateBand = {}) {',"airObservation('rhythm',climateBand);",true],
            ['function inferStormCadenceSignals(climateBand = {}, seaRegionIndex = {}) {',
                "airObservation('storms',climateBand);",true]]:[];
    if(!hooks.length)return compile(src,args,opt);
    for(const [anchor,code,after] of hooks){
        assert.equal(src.split(anchor).length,2,anchor);
        src=src.replace(anchor,after?anchor+code:code+anchor);
    }
    const fn=compile(src,[...args,'airObservation'],opt);
    return (...args)=>fn(...args,filename.endsWith('/environmental-coverage.js')?coverage:attach);
};
process.on('exit',code=>{
    if(code)return;
    const dest=path.join(root,'traced/causal-slip/i',String(seed));
    const read=k=>JSON.parse(fs.readFileSync(dest+'-'+k+'.json'));
    const prior=require('../air-balance/evidence/integration.json')[i].intervention;
    assert.equal(read('evidence').replayHash,prior.evidence.replayHash);
    assert.deepEqual(read('result').imported,prior.imported);
    const summary={checkpoint:pin,builds,visits,archive:prior.imported,channels:{}};
    const geography=JSON.parse(fs.readFileSync(path.join(root,'traced/causal-slip/j',seed+'-capture.json'))).g;
    for(const channel of ['atmosphere','dryness','hydrology','rhythm','storms']){
        const rows=calls[channel],basin=channel==='hydrology';
        const list=geography[basin?'riverBasins':'climateBands'];
        const field=basin?'riverBasinId':'climateBandId';
        assert.equal(Object.keys(rows).length,list.length);
        for(const r of list){
            const row=rows[r[field]];
            assert(row);
            assert.equal(row.cells,geography.environmentalCoverage[basin?'riverBasins':'climateBands'][r[field]].landCellCount);
        }
        summary.channels[channel]={count:list.length,unmeasured:Object.values(rows).filter(r=>!r.cells).length,
            records:hash(JSON.stringify(records[channel])),digest:hash(JSON.stringify(rows)),example:rows[list[0][field]]};
    }
    fs.writeFileSync(prefix+'-handoff.json',JSON.stringify(summary,null,1)+'\n');
});
