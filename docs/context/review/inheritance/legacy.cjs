'use strict';
// Run also against d44d1c0. Older APIs ignore the explicit historical option.
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const {worldgenFoundation:f}=require(process.cwd()+'/js/worldgen/foundation/node.cjs').loadWorldGen();
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const rows=[];
for(const seed of [981738812,406479959,1168653571,2616030423,874484998]){
    const {admission,...world}=f.runWorldGenFoundation(seed,{generationVersion:f.generationVersions.independent,includeAdmission:true,admissionVersion:'geography-admission-v1'});
    const g=world.phase1.macroGeographyPackage;
    rows.push({seed,strict:hash(world),original:hash(admission),records:g.regionalArchipelago.islandRecords.length,
        connected:admission.connected,reasons:admission.reasons.map(x=>x.code)});
    console.log(rows.at(-1));
}
fs.writeFileSync(process.argv[2]+'/j/historical.json',JSON.stringify(rows,null,1)+'\n');
