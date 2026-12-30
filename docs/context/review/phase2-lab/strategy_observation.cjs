'use strict';
// Reconstruct simultaneous inland connections from the signed clocks. The Python
// source uses connected_components. This audit visits each distinct dry snapshot.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const E=require('./axis_endpoints.cjs');
const {live}=require('./isolation_access.cjs');
const {sum,close}=require('./site_binding.cjs');
const {unit}=require('./route_metric.cjs');
const book=require('./evidence/strategy-land.json');

function links(c,all,tag){
    const labels=[...new Set(all.map(k=>c.cells.codes[k]))];
    const n=c.cells.ticks;
    const snapshots=new Map();
    const on=(v,t)=>!!(v[t>>>3]&(1<<(t%8)));
    for(let t=0;t<n;t++){
        const key=labels.map(i=>+on(c.map[i],t)).join('');
        if(!snapshots.has(key))snapshots.set(key,{t,weight:0});
        snapshots.get(key).weight++;
    }
    const pairs=new Map();
    for(const {t,weight} of snapshots.values()){
        const open=new Set(all.filter(k=>on(live(c,k),t)));
        const current=new Set();
        for(const k of all){
            if(!open.delete(k))continue;
            const pending=[k],ids=new Set();
            for(let j=0;j<pending.length;j++){
                const v=pending[j];
                if(tag.has(v))ids.add(tag.get(v));
                for(const b of E.faces(v))if(open.delete(b))pending.push(b);
            }
            for(const a of ids)for(const b of ids)if(a<b)current.add(a*32768+b);
        }
        for(const code of current)pairs.set(code,weight+(pairs.get(code)||0));
    }
    const joint=[...pairs.keys()].sort((a,b)=>a-b).map(k=>[k>>>15,k%32768,pairs.get(k)]);
    return {joint,states:snapshots.size};
}

function verify(x,s,ref){
    const {c,waterSites:{p,g}}=x;
    assert.equal(s.version,'lab-inland-observation-1');
    assert.equal(s.basis,c.item.sha);
    assert.equal(s.steps,c.cells.ticks);
    for(const [k,v] of Object.entries(ref))if(!['stats','sha'].includes(k)){
        assert.deepEqual(s[k],v,k);
        if(!['basis','main','version'].includes(k))assert.equal(v,c.u[k],k);
    }
    const main=new Set(s.main);
    assert.deepEqual(new Set(s.main.map(j=>'body_'+j)),new Set(x.g.continents.map(row=>row.continentId)));
    const full=p.cells.filter(k=>main.has(c.mesh.body[k]));
    const all=[...g.sectors,...g.enclosed].filter(l=>main.has(c.mesh.body[l[0]])).sort((a,b)=>a[0]-b[0]);
    const tag=new Map();
    const sector=new Map();
    for(const cells of all){
        sector.set(cells[0],cells);
        for(const k of cells)tag.set(k,cells[0]);
    }
    const f=s.fields;
    const dry=full.filter(k=>tag.has(k));
    assert.deepEqual(f.allCells,full);
    assert.deepEqual(f.cells,dry);
    const flood=full.filter(k=>!tag.has(k));
    assert.deepEqual(f.flooded,flood);
    assert.deepEqual(s.sectors.map(a=>a.access),all.map(a=>a[0]));
    assert.equal(f.scores.length,dry.length);
    assert.equal(f.coast.length,dry.length);
    assert.equal(f.barrier.length,dry.length);
    const slopes=new Map();
    for(const [i,k] of dry.entries()){
        const near=E.faces(k);
        const body=c.mesh.body[k];
        assert.equal(f.coast[i],+near.some(h=>c.mesh.body[h]===-1));
        assert.equal(f.barrier[i],+near.some(h=>c.mesh.body[h]===body&&!tag.has(h)));
        assert(unit(f.scores[i])&&f.scores[i]>0);
        slopes.set(k,f.scores[i]);
    }
    const {joint,states}=links(c,full,tag);
    assert.deepEqual(joint,s.joint);
    assert.equal(states,ref.stats.states);
    const banks=new Map(c.u.cores.map(a=>[a.access,a]));
    const byId=new Map();
    let additional=0;
    for(const a of s.sectors){
        const id=a.access;
        assert.equal(c.mesh.body[id],a.body);
        const bank=banks.get(id);
        assert.equal(a.bank,!!bank);
        assert.deepEqual(a.cells,sector.get(id));
        if(!bank)assert.equal(a.coast,0);
        const related=joint.flatMap(([l,r])=>id===l?[r]:id===r?[l]:[]);
        assert.deepEqual(a.adjacent,related.sort((a,b)=>a-b));
        if(bank){
            for(const k of ['body','outside','coast','passability','stress','barriers'])assert.equal(a[k],bank[k]);
            assert(bank.adjacent.every(k=>related.includes(k)));
            additional+=related.length-bank.adjacent.length;
        }
        close(a.passability,sum(a.cells.map(k=>slopes.get(k)))/a.cells.length);
        close(a.stress,sum(a.cells.map(k=>c.data.stress[k]))/a.cells.length);
        byId.set(id,E.boundary(a,c.mesh.body));
    }
    const inland=s.sectors.filter(a=>!a.bank);
    assert.deepEqual(ref.stats,{total:full.length,dry:dry.length,flooded:flood.length,regions:s.sectors.length,
        measured:joint.length,states,additionalDirected:additional,interior:inland.length,
        inlandCells:sum(inland.map(a=>a.cells.length))});
    return {s,ref,slopes,byId};
}
function load(x){
    const ref=book.worlds.find(t=>t.i===x.c.u.i);
    const raw=x.c.v.w.blob('mainland');
    assert.equal(C.rawHash(raw),ref.sha);
    return verify(x,JSON.parse(raw),ref);
}
module.exports={load,verify,links};
