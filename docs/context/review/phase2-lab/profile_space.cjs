'use strict';
// A field may be transmitted by a measured footprint or a verified transport dependency.
// Navigation refs in the canonical binding layer remain intact, including Tier 3.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const M=require('./route_metric.cjs');
const {sum}=require('./site_binding.cjs');
const {verify}=require('./route_output.cjs');
const idKeys={reliefRegions:'reliefRegionId',climateBands:'climateBandId',riverBasins:'riverBasinId',
    mountainSystems:'mountainSystemId',volcanicZones:'volcanicZoneId',seaRegions:'seaRegionId',
    macroRoutes:'routeId',chokepoints:'chokepointId',isolatedZones:'zoneId',archipelagoRegions:'archipelagoId'};
const index=(rows,k)=>rows.length?C.index(rows,k):new Map();
const sorted=items=>[...new Set(items)].sort();
const version='lab-measured-profile-scope-1';

function footprints(x,ref){
    const c=x.c,w=c.v.w;
    const raw=w.blob('footprints');
    assert.equal(C.rawHash(raw),ref.sha);
    const data=JSON.parse(raw);
    for(const k of ['i','seed','origin','coordinates','stone'])assert.equal(data[k],c.u[k],k);
    assert.equal(data.kinship,w.certificate.kinship);
    for(const k of Object.keys(data))if(k!=='groups')assert.equal(data[k],ref[k]);
    for(const t of ['mountainSystems','volcanicZones']){
        assert.deepEqual(sorted(Object.keys(data.groups[t])),sorted(x.g[t].map(v=>v[idKeys[t]])));
        const used=new Set();
        for(const row of x.g[t]){
            const a=data.groups[t][row[idKeys[t]]];
            assert(a.length);
            for(const j of a){
                assert(Number.isSafeInteger(j)&&j>=0&&j<M.N&&!used.has(j));
                used.add(j);
            }
            assert.deepEqual(sorted(a.map(j=>'relief_'+c.mesh.rock[j])),sorted(row.reliefRegionIds));
        }
        assert.equal(used.size,ref.count[t].cells);
    }
    return data.groups;
}

function trajectory(c,g){
    assert.equal(c.axes.routes.length,g.macroRoutes.length);
    const routes=index(g.macroRoutes,'routeId');
    return new Map(c.axes.routes.map((row,j)=>{
        const id=row.id;
        const trace=verify(c,j);
        const {m,mass}=trace;
        const rec=routes.get(id);
        const weights=new Map();
        for(const [k,cell] of m.entries()){
            assert(M.positive(mass[k]));
            weights.set(cell,(weights.get(cell)||0)+mass[k]);
        }
        const entries=[...weights];
        const land=entries.filter(([a])=>c.mesh.body[a]>=0);
        const sea=entries.filter(([a])=>c.mesh.body[a]<0);
        assert.equal(land.length+sea.length,weights.size);
        assert(land.length&&sea.length);
        M.close(sum(entries.map(t=>t[1])),row.km);
        M.close(sum(sea.map(t=>t[1])),row.wetKm);
        assert.deepEqual(sorted(land.map(([a])=>'drain_'+c.mesh.drainage[a])),sorted(rec.riverBasinIds));
        return [id,{row,trace,rec,weights,sea,land}];
    }));
}

function space(bound,ref){
    const {x,g,input}=bound,{c}=x;
    const support=footprints(x,ref);
    const catalog=Object.fromEntries(Object.entries(idKeys).map(([t,k])=>[t,index(g[t],k)]));
    const {mesh}=c;
    const routes=trajectory(c,g);
    const cuts=index(input.evidence,'choke');
    const areas=index(x.isolation.mapping,'id');
    const groups=index(x.archipelago.evidence,'id');
    const rows={};
    const cells={};
    const bodies=new Map();
    const local=Array.from({length:M.N},()=>[]);
    for(const [t,map] of Object.entries(catalog)){
        cells[t]=new Map();
        rows[t]=new Map();
        for(const id of map.keys())cells[t].set(id,[]);
    }
    function list(t,id){
        assert(catalog[t].has(id),'unresolved carrier '+t+' '+id);
        return cells[t].get(id);
    }
    for(let k=0;k<M.N;k++){
        list('climateBands','band_'+mesh.climate[k]).push(k);
        list('reliefRegions','relief_'+mesh.rock[k]).push(k);
        if(mesh.body[k]>=0){
            list('riverBasins','drain_'+mesh.drainage[k]).push(k);
            if(!bodies.has(mesh.body[k]))bodies.set(mesh.body[k],[]);
            bodies.get(mesh.body[k]).push(k);
        }else list('seaRegions','sea_'+mesh.sea[k]).push(k);
    }
    for(const [t,table] of Object.entries(support)){
        for(const [id,ids] of Object.entries(table))list(t,id).push(...ids);
    }
    for(const [id,area] of areas){
        const {ks,cells:members}=area;
        const ids=ks.map(k=>x.isolation.rows[k].sourceRegionalSegmentId);
        assert.deepEqual(sorted(ids),sorted(catalog.isolatedZones.get(id).regionalSegmentIds));
        const sites=ks.flatMap(k=>c.u.cores[k].cells);
        assert.deepEqual(sites.sort((a,b)=>a-b),members.slice().sort((a,b)=>a-b));
        list('isolatedZones',id).push(...members);
        for(const k of members){
            assert(mesh.body[k]>=0&&local[k].length===0);
            local[k].push(id);
        }
    }
    for(const [id,z] of groups){
        const members=z.physical.islandIds.flatMap(k=>bodies.get(Number(k.slice('island_'.length))));
        assert.equal(members.length,z.physical.cells);
        list('archipelagoRegions',id).push(...members);
    }
    for(const [id,row] of cuts){
        const ids=list('chokepoints',id);
        for(const k of row.address){
            assert(mesh.sea[k]>=0&&'sea_'+mesh.sea[k]===row.sea);
            ids.push(k);
        }
        for(const rid of row.ids){
            const r=routes.get(rid);
            assert(r&&r.row.window.steps&&ids.some(k=>r.weights.has(k)));
        }
        assert(row.zero.every(r=>!row.ids.includes(r)));
    }
    for(const [id,r] of routes)list('macroRoutes',id).push(...r.weights.keys());
    // Each line contributes its actual covered length. Do not copy every route
    // in the same sea, or every basin with a common downstream reference.
    const roads=Array.from({length:M.N},()=>[]);
    for(const [rid,r] of routes)for(const [k,w]of r.weights)roads[k].push([rid,w]);
    const sections=Array.from({length:M.N},()=>[]);
    for(const [id,q]of cuts)for(const k of q.address)sections[k].push(id);
    const proof=[];
    for(const [type,records] of Object.entries(cells)){
        for(const [id,sites] of records){
            assert(sites.length&&new Set(sites).size===sites.length,type+' '+id);
            const refs=new Map();
            function add(t,key,w,land,unit){
                if(t===type&&key!==id)throw new Error('sibling influence');
                assert(catalog[t].has(key)&&M.positive(w)&&land>=0&&land<=w);
                const code=t+':'+key;
                if(!refs.has(code))refs.set(code,{t,id:key,weight:0,land:0,unit});
                const a=refs.get(code);
                assert.equal(unit,a.unit,'mixed measures');
                a.weight+=w;
                a.land+=land;
            }
            const line=type==='macroRoutes',cut=type==='chokepoints',group=type==='archipelagoRegions';
            const unit=line?'km':'cells';
            for(const k of sites){
                assert(Number.isSafeInteger(k)&&k>=0&&k<M.N);
                const w=line?routes.get(id).weights.get(k):1;
                const dry=mesh.body[k]>=0?w:0;
                add('climateBands','band_'+mesh.climate[k],w,dry,unit);
                add('reliefRegions','relief_'+mesh.rock[k],w,dry,unit);
                if(dry){
                    add('riverBasins','drain_'+mesh.drainage[k],w,w,unit);
                    for(const zone of local[k])add('isolatedZones',zone,w,w,unit);
                }
                if(!line&&!cut&&!group)for(const [rid,distance] of roads[k])add('macroRoutes',rid,distance,0,'km');
                if(!line&&!group&&!cut)for(const cid of sections[k])add('chokepoints',cid,1,0,'cells');
            }
            if(line){
                add(type,id,1,0,'own');
                for(const [cid,q] of cuts)if(q.ids.includes(id))add('chokepoints',cid,1,0,'dependency');
            }
            if(cut){
                add(type,id,1,0,'own');
                for(const rid of cuts.get(id).ids)add('macroRoutes',rid,1,0,'dependency');
            }
            if(group){
                const a=groups.get(id);
                const linked=new Set(a.direct.map(v=>v.routeId));
                for(const s of a.sections){
                    const cut=cuts.get(s.chokeId);
                    assert(cut&&s.affected.every(r=>cut.ids.includes(r)));
                    if(!s.affected.length)continue;
                    add('chokepoints',s.chokeId,1,0,'dependency');
                    for(const rid of s.affected)linked.add(rid);
                }
                for(const rid of linked)add('macroRoutes',rid,1,0,'dependency');
            }
            const all=[...refs.values()].sort((a,b)=>a.t.localeCompare(b.t)||a.id.localeCompare(b.id));
            rows[type].set(id,all);
            proof.push([type,id,C.hash(sites),C.hash(all)]);
        }
    }
    return {catalog,rows,routes,cuts,cells,local,receipt:{version,packet:C.hash(g),seed:c.u.seed,i:c.u.i,
        physical:ref.sha,masks:C.hash(mesh),total:proof.length,derivation:C.hash(proof)}};
}
function load(bound){
    const ref=require('./evidence/profile-footprints.json').find(v=>v.i===bound.header.i);
    return space(bound,ref);
}
module.exports={load,space,trajectory,footprints,idKeys,version};
