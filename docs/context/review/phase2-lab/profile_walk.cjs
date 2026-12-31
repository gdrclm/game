'use strict';
// Integer adjacency for repeated binding walks. Keep the recursive owner's
// first-visit order, then its first-type and insertion order of record ids.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const names='getContextEntry,collectRefsFromRefMap,collectRefsFromMixedBuckets,collectPressureSourceRefs,'+
    'buildRecordPressureEntries,buildRecordRhythmEntries,buildRhythmRecordScoreIndex,buildPressureRecordScoreIndex,roundValue';
const api=C.owner('phase2/summaries/index.js',names);
function neighbors(b,t,id){
    const row=api.getContextEntry(b,t,id);
    assert(row,t+' '+id);
    const list=[];
    function append(family,key){
        if(typeof family==='string'&&typeof key==='string'&&family.trim()&&key.trim())list.push([family.trim(),key.trim()]);
    }
    api.collectRefsFromRefMap(row.primaryCarrierLeadRefs,append);
    api.collectRefsFromRefMap(row.primaryCarrierRefs,append);
    api.collectRefsFromRefMap(row.secondaryContextRefs,append);
    api.collectRefsFromMixedBuckets(row.mixedCanonicalRefs,append);
    return list;
}
function graph(b){
    const families=[],byType=new Map(),vertices=[];
    const visit=(type,id)=>{
        const v=byType.get(type)?.get(id);
        assert(v,'unresolved record '+type+' '+id);
        return v;
    };
    for(const entry of [b.primaryCarrierContextTables,b.secondaryContextTables]){
        for(const [type,table] of Object.entries(entry.byRecordType)){
            assert(!byType.has(type));
            const j=families.length,ids=new Map();
            families.push(type);
            byType.set(type,ids);
            for(const id of Object.keys(table.byRecordId)){
                assert(!ids.has(id)&&id&&id.trim()===id);
                // Numeric property keys have a different ECMAScript enumeration order.
                const numeric=String(id>>>0)===id&&(id>>>0)<0xffffffff;
                const v={type,id,index:vertices.length,j,numeric};
                vertices.push(v);
                ids.set(id,v);
            }
        }
    }
    let edges=0;
    for(const v of vertices){
        const links=neighbors(b,v.type,v.id);
        v.adjacent=[...new Set(links.map(([type,id])=>visit(type,id).index))];
        edges+=v.adjacent.length;
    }
    const n=vertices.length,seen=new Uint32Array(n),stack=new Uint32Array(edges+1);
    const order=[],group=families.map(()=>[]),ints=new Uint8Array(families.length);
    let stamp=0;
    function traverse(type,id){
        if(stamp===0xffffffff){seen.fill(0);stamp=0;}
        stamp++;
        for(const j of order){group[j].length=0;ints[j]=0;}
        order.length=0;
        stack[0]=visit(type,id).index;
        let size=1;
        while(size){
            const k=stack[--size];
            if(seen[k]===stamp)continue;
            seen[k]=stamp;
            const v=vertices[k],j=v.j;
            if(!group[j].length)order.push(j);
            group[j].push(k);
            if(v.numeric)ints[j]=1;
            for(let a=v.adjacent.length-1;a>=0;a--){
                const r=v.adjacent[a];
                if(seen[r]!==stamp)stack[size++]=r;
            }
        }
        // Only reached for a genuine array-index property name.
        for(const j of order)if(ints[j])group[j].sort((a,b)=>{
            const r=vertices[a],s=vertices[b];
            return r.numeric?(s.numeric?Number(r.id)-Number(s.id):-1):Number(s.numeric);
        });
    }
    function references(type,id){
        traverse(type,id);
        return Object.fromEntries(order.map(j=>[families[j],Object.fromEntries(group[j].map(k=>[vertices[k].id,true]))]));
    }
    return {families,byType,vertices,edges,visit,traverse,order,group,references};
}
function aggregate(g,index){
    // No reordering, memoized means, changed weights or double rounding.
    const fields=[],byKey=new Map();
    const scores=g.vertices.map(v=>{
        const values=index[v.type]?.[v.id]||[];
        return values.map(({domainId,fieldId,value})=>{
            assert(Number.isFinite(value));
            const key=domainId+':'+fieldId;
            if(!byKey.has(key)){
                byKey.set(key,fields.length);
                fields.push({domainId,fieldId});
            }
            return {k:byKey.get(key),value};
        });
    });
    const sums=new Float64Array(fields.length),counts=new Uint32Array(fields.length);
    return (type,id)=>{
        g.traverse(type,id);
        const first=[];
        sums.fill(0);
        counts.fill(0);
        for(const j of g.order)for(const v of g.group[j]){
            for(const a of scores[v]){
                if(!counts[a.k]++)first.push(a.k);
                sums[a.k]+=a.value;
            }
        }
        return first.map(k=>({...fields[k],value:api.roundValue(sums[k]/counts[k])}));
    };
}
function accumulator(){
    // The score index is private to one call of one generator. Never reuse
    // computed entries or closures after replacement of the physical input.
    const cache=new WeakMap();
    return (type,id,index,binding)=>{
        if(!cache.has(index))cache.set(index,{binding,read:aggregate(graph(binding),index)});
        const item=cache.get(index);
        assert.equal(binding,item.binding);
        return item.read(type,id);
    };
}
module.exports={api,neighbors,graph,aggregate,accumulator};
