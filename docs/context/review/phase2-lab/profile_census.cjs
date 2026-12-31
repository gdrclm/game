'use strict';
// A field-level intervention isolates the summary join. It has no authority
// to modify an environmental field, the world or its validation report.
const assert=require('node:assert/strict');
const W=require('./profile_walk.cjs');
const C=require('./carriers.cjs');
const V=require('./profile_runs.cjs');
const {join}=require('node:path');
const fs=require('node:fs');
const types=['Pressure','Rhythm'];
const key=q=>q.domainId+':'+q.fieldId;
const bump=v=>v<.5?1:0;
const signals=(name,y)=>y[name==='Pressure'?'pressureSignals':'rhythmSignals'];
const domains=(name,y)=>W.api['build'+name+'RecordScoreIndex'](y.domains);
function witness(graph,index,binding,name,coverage){
    const type='climateBands';
    const rows=graph.byType.get(type);
    const fieldId=name==='Pressure'?'coldPressure':'seasonalityStrength';
    function intervention(primary,source){
        const id=source.id;
        const old=index[type][id];
        const e=old.find(q=>q.fieldId===fieldId);
        assert(e);
        const t={...index,[type]:{...index[type],[id]:old.map(q=>q===e?{...q,value:bump(q.value)}:q)}};
        function get(idx){
            const r=W.api['buildRecord'+name+'Entries'](type,primary.id,idx,binding);
            return r.find(q=>q.fieldId===fieldId).value;
        }
        const baseline=get(index),conditional=get(t);
        const before=W.aggregate(graph,index)(type,primary.id).find(q=>q.fieldId===fieldId).value;
        const after=W.aggregate(graph,t)(type,primary.id).find(q=>q.fieldId===fieldId).value;
        assert.equal(before,baseline);
        assert.equal(after,conditional);
        return {source:id,input:e.value,substitute:bump(e.value),baseline,conditional};
    }
    for(const v of rows.values()){
        if(!coverage.climateBands[v.id].landCellCount)continue;
        const links=graph.references(type,v.id)[type];
        const other=([...rows.values()]).find(z=>Object.hasOwn(links,z.id)&&!coverage.climateBands[z.id].landCellCount);
        if(!other)continue;
        const none=([...rows.values()]).find(z=>!Object.hasOwn(links,z.id));
        assert(!v.adjacent.includes(other.index));
        const first=intervention(v,v),second=intervention(v,other),control=none?intervention(v,none):null;
        assert(first.baseline!==first.conditional&&second.baseline!==second.conditional);
        if(none)assert.equal(control.baseline,control.conditional);
        return {type,target:v.id,fieldId,groupSize:Object.keys(links).length,first,second,control};
    }
    return null;
}
function census(graph,binding,name,y,coverage){
    const index=domains(name,y);
    const get=W.aggregate(graph,index);
    const groups={};
    const field=new Map();
    for(const row of y.regionalProfiles){
        const {recordType:t,recordId:id}=row;
        const v=graph.visit(t,id);
        const direct=index[t]?.[id]||[];
        const residual=get(t,id);
        const all=graph.order.reduce((n,j)=>n+graph.group[j].length,0);
        const size=graph.group[v.j].length;
        const seen=new Map(residual.map(q=>[key(q),q.value]));
        const emitted=signals(name,row);
        const z=groups[t]??={records:0,expanded:0,otherSame:0,maximum:0,ownFields:0,changed:0,visible:0,
            visibleChanged:0,empty:0,replacedRecords:0,peak:0,extent:0,signatures:new Set()};
        z.records++;
        z.signatures.add(JSON.stringify([emitted,row.synthesizedSnapshot,row.recoverySnapshot]));
        z.empty+=+(Object.keys(emitted).length===0);
        if(size>1)z.otherSame++;
        if(all>1+v.adjacent.length)z.expanded++;
        z.maximum=Math.max(z.maximum,all);
        z.extent=Math.max(z.extent,size);
        let hit=false;
        for(const q of direct){
            const value=seen.get(key(q));
            assert(Number.isFinite(value));
            const delta=Math.abs(W.api.roundValue(q.value)-value);
            const visible=Object.hasOwn(emitted,q.fieldId);
            if(visible)assert.equal(value,emitted[q.fieldId]);
            z.ownFields++;z.changed+=+(delta>0);z.visible+=+visible;z.visibleChanged+=+(visible&&delta>0);
            z.peak=Math.max(z.peak,delta);
            if(delta>0)hit=true;
            const prev=field.get(key(q));
            if(!prev||delta>prev.delta)field.set(key(q),{id,t,original:q.value,reported:value,visible,delta});
        }
        z.replacedRecords+=+hit;
    }
    for(const v of Object.values(groups))v.signatures=v.signatures.size;
    return {groups,field:Object.fromEntries(field),witness:witness(graph,index,binding,name,coverage)};
}
function main(out,i){
    const receipt=JSON.parse(fs.readFileSync(join(out,'profile-indexed-'+i+'.json')));
    const read=k=>V.read(out,receipt,k);
    const b=read('phase2RecordBindingLayer'),g=W.graph(b);
    const {rootSupport:{environmentalCoverage}}=read('phase2InputBundle');
    const data={i,seed:receipt.seed,packet:receipt.packet,binding:receipt.hashes.phase2RecordBindingLayer,
        vertices:g.vertices.length,edges:g.edges};
    for(const name of types){
        const y=read(name==='Pressure'?'pressureFieldPackage':'environmentalRhythmPackage');
        data[name]=census(g,b,name,y,environmentalCoverage);
    }
    return data;
}
if(require.main===module){
    const [out,...args]=process.argv.slice(2);
    console.log(JSON.stringify((args.length?args.map(Number):[5,6,10,11]).map(k=>main(out,k)),null,1));
}
module.exports={census,domains,witness,main};
