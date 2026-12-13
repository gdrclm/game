'use strict';
const fs=require('node:fs');
const {prepare,roots}=require('./physics.cjs');
const {hash}=require('../local-material/material.cjs');
const folder=process.argv[2];
const controls=roots.map(({seed},i)=>{
    console.log('checks',seed);
    const {d,checks,base,material}=prepare(folder,i);
    return {seed,material,delivery:hash(d),checks,base:base.stats};
});
fs.writeFileSync(folder+'/i/checks.json',JSON.stringify(controls,null,1)+'\n');
