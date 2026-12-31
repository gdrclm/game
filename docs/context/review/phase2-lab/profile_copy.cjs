'use strict';
// A separate headless registry for plain-data packages. Replace a narrow,
// checked pair of equivalent copy bodies, never a validator or a freeze.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const C=require('./carriers.cjs');
const files=require('../atlas4/modules.json').filter(k=>k.startsWith('phase2/'));
const root=join(__dirname,'../../../../js/worldgen');
const match=/    function cloneValue\(value\) \{[\s\S]*?\n    \}/;
const original=fs.readFileSync(join(root,'phase2/contracts/index.js'),'utf8').match(match)[0];
const other=original.replace('map(cloneValue)','map((entry) => cloneValue(entry))');
// Data trees only. Keep the treatment of sparse arrays, repeated children,
// nulls, numeric property order, negative zero and own "__proto__" values.
function cloneValue(value) {
    if(!value||typeof value!=='object')return value;
    if(Array.isArray(value)){
        const out=new Array(value.length);
        for(let i=0;i<value.length;i++)if(i in value)out[i]=cloneValue(value[i]);
        return out;
    }
    const out={};
    for(const k of Object.keys(value)){
        if(k==='__proto__')Object.defineProperty(out,k,
            {value:cloneValue(value[k]),writable:true,configurable:true,enumerable:true});
        else out[k]=cloneValue(value[k]);
    }
    return out;
}
const modules=files.map(file=>{
    const filename=join(root,file),source=fs.readFileSync(filename,'utf8');
    const text=source.match(match)?.[0];
    if(!text)return {filename,file,source,body:source};
    assert(text===original||text===other,'unverified copy '+file);
    assert.equal(source.split(text).length,2);
    return {filename,file,source,body:source.replace(text,cloneValue.toString())};
});
assert.equal(modules.filter(q=>q.body!==q.source).length,12);
function system(x,overlays=[]){
    assert.notEqual(x.m,C.m);
    const systems={...x.systems,worldgenPhase2:{},worldgenMacro:x.m,worldgen:{}};
    const extra=Object.fromEntries(overlays.map(item=>[item.name,item.api]));
    assert.equal(Object.keys(extra).length,overlays.length,'overlapping private injections');
    for(const row of modules){
        let text=row.body;
        for(const patch of overlays)text=patch.apply(row.file,text);
        compileFunction(text,['window',...Object.keys(extra)],{filename:row.filename+'#tree'})({Game:{systems}},...Object.values(extra));
    }
    assert.deepEqual(Object.keys(systems.worldgenPhase2).sort(),Object.keys(x.p).sort());
    return {...x,systems,p:systems.worldgenPhase2};
}
function checks(){
    const a=Object.fromEntries([['__proto__',{x:3}],['constructor','absent'],['zero',-0],['empty',null]]);
    const target=[undefined,,a,[1,'a',false,NaN],{another:a}];
    const results=[];
    for(const part of [original,other]){
        const ref=compileFunction(part+';return cloneValue;',[])();
        const value=cloneValue(Object.freeze(target));
        assert.deepEqual(value,ref(target));
        assert.notEqual(value[2],a);
        assert.notEqual(value[2],value[4].another);
        assert.equal(Object.getPrototypeOf(value[2]),Object.prototype);
        assert(Object.is(value[2].zero,-0));
        results.push(C.hash(part));
    }
    return {original:results,replacement:C.hash(cloneValue.toString()),
        sources:C.hash(modules.map(q=>q.source)),count:modules.filter(q=>q.body!==q.source).length};
}
module.exports={system,checks,files};
