'use strict';
// A correctly signed sample cannot be replaced with a self-consistent invented raster.
const {load}=require('./core.cjs');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {validateRegionalIslandSurface:validate}=load().worldgenMacro;
const {rows,manifest}=JSON.parse(readFileSync(0,'utf8'));
const record=new Set();
let negative=0, area=0, faces=0;
for(const {row,grid,cells,slots,values,sources} of rows) {
    const land=new Set(cells);
    assert(row.islandId.startsWith(manifest+'/')&&!record.has(row.islandId));
    record.add(row.islandId);
    assert(land.size>0&&land.size===row.areaCells&&land.size===64*row.areaMacroCellUnits);
    assert(slots.length===values.length&&slots.length===sources.length);
    assert(new Set(slots).size===slots.length&&new Set(sources).size===slots.length);
    const signed=new Float64Array(grid.width*grid.height).fill(Number.NaN);
    for(let i=0;i<slots.length;i++){
        const key=slots[i];
        assert(key>=0&&key<signed.length&&Number.isFinite(values[i])&&sources[i]>=0);
        assert.equal(land.has(key),values[i]>0);
        signed[key]=values[i];
    }
    for(const k of cells){
        for(const v of [k,k-1,k+1,k-grid.width,k+grid.width])assert(Number.isFinite(signed[v]));
    }
    const test=()=>validate(row,land,grid,signed);
    assert.deepEqual(test(),[]);
    area+=cells.length;
    faces+=row.shoreEdges.length;
    assert(validate({...row,shoreEdges:row.shoreEdges.slice(1)},land,grid,signed).length);
    assert(validate({...row,meanSlopePerMacroCell:1+row.meanSlopePerMacroCell},land,grid,signed).length);
    assert(validate(row,new Set(cells.slice(1)),grid,signed).length);
    const i=row.shoreEdges[0][1], original=signed[i];
    signed[i]=Math.abs(original)+Number.EPSILON;
    assert(test().length);
    signed[i]=original;
    assert.deepEqual(test(),[]);
    negative+=4;
}
process.stdout.write(JSON.stringify({checked:record.size,area,faces,negative}));
