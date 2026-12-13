'use strict';
const fs=require('node:fs');
const assert=require('node:assert/strict');
const {worldgenMacro:m}=require(process.cwd()+'/js/worldgen/foundation/node.cjs').loadWorldGen();
for(const {seed} of require('../local-material/registry.json')){
    const root=process.argv[2]+'/jr/j/'+seed;
    const c=JSON.parse(fs.readFileSync(root+'-capture.json'));
    assert.deepEqual(m.validateStitchedMarineGeometry(c.g),[]);
    const {ridgeLines,loadValues}=c.tectonic.ridgeDirectionField;
    const w=Array(loadValues.length).fill(-1),v=Array(w.length).fill(0);
    for(const [j,l] of ridgeLines.entries()){
        for(let i=0;i<w.length;i++){
            const f=m.finiteContact.finiteContactWeight(l.startPoint,l.endPoint,i%256,i>>8,l.influenceRadius,2);
            const t=f*l.ridgeStrength;
            if(t>v[i]){v[i]=t;w[i]=j;}
        }
    }
    const error=Math.max(...v.map((x,i)=>Math.abs(x-loadValues[i])));
    console.log(seed,error);
    assert(error<1.1e-6);
    fs.writeFileSync(root+'-ridge.json',JSON.stringify({error,w}));
}
