'use strict';
// Independently read the saved attempts. Nothing below runs inside WorldGen.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {gunzipSync}=require('node:zlib');
const {hash,read,integrate,footprint,publish}=require('../local-material/material.cjs');
const {worldgenMacro:m}=require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const folder=process.argv[2];
const load=file=>JSON.parse(fs.readFileSync(folder+'/'+file));
const attempts=load('i/checks.json');
const totals={pairs:0,faces:0,arcs:0,short:0,probes:0,losers:0,neutrals:0,areas:0,interiorSelected:0};
for(const check of attempts){
    const {seed}=check;
    const prefix='i/'+seed;
    const result=load(prefix+'-result.json');
    const d=JSON.parse(gunzipSync(fs.readFileSync(folder+'/'+prefix+'.json.gz')));
    const {final,open}=load(prefix+'-maps.json');
    const raw=fs.readFileSync(folder+'/'+seed+'-registry.json');
    assert.equal(hash(raw),d.root.registry);
    const cells=read(JSON.parse(raw),d.root);
    assert.equal(hash(cells),d.material);
    assert.equal(hash(d),result.ledger);
    assert.equal(hash(final),result.final.signed);
    assert.deepEqual(result.publication,publish(m,cells,final,d.root));
    assert.deepEqual(check.base,result.pre);
    const keys=new Set();
    for(const segment of d.parts){
        const row=d.rows.find(r=>r.boundaryId===segment.parent);
        assert(row);
        const {faces}=segment;
        for(const [a,b,w,delta] of faces){
            const key=[a,b].sort((a,b)=>a-b).join('/');
            assert(!keys.has(key)&&w>0);
            keys.add(key);
            assert(Math.abs(a%256-b%256)+Math.abs((a>>8)-(b>>8))===1);
            if(segment.sign)assert.equal(Math.sign(delta),segment.sign);
        }
        for(const j of [0,1])assert.deepEqual(integrate(cells,faces.map(f=>[f[j],f[2]])),segment.material[j]);
    }
    assert.equal(keys.size,d.faces);
    for(const guide of d.arcs){
        const s=d.parts.find(t=>t.id===guide.segment);
        assert(s.sign&&guide.arcStrength>0&&guide.coverage<=1);
        assert.equal(guide.carrierPlateId,guide.sourcePlateIds[Number(s.sign>0)]);
        assert.equal(m.deriveMacroSubSeed(d.macroSeed,guide.namespace),guide.seed);
        totals.short+=Number(guide.coverage<1);
    }
    for(const t of d.ledger){
        assert.deepEqual(t.area,footprint(t.point,3.584,'source'));
        assert.deepEqual(t.material,integrate(cells,t.area));
        assert.equal(t.score,t.ocean*t.o.hotspotStrength);
        assert(t.c.hotspotStrength<=t.o.hotspotStrength&&t.c.hotspotStrength>=t.d.hotspotStrength);
        if(t.id!==d.winner.id)totals.losers++;
    }
    assert.equal(d.winner.score,Math.max(...d.ledger.filter(t=>t.ref).map(t=>t.score)));
    assert.equal(d.chain.sourcePlateId,d.winner.id);
    assert.equal(d.chain.hotspotSeedId,d.winner.ref);
    const fine=fs.readFileSync(folder+'/'+prefix+'.f32');
    assert.equal(hash(fine),result.regional.signed);
    const {width,height,subdivision,originX,originY}=result.regional.grid;
    assert.equal(open.length,width*height);
    for(let y=0;y<height;y+=subdivision)for(let x=0;x<width;x+=subdivision){
        const k=originX+x/subdivision+256*(originY+y/subdivision);
        assert.equal(fine.readFloatLE((y*width+x)*4),Math.fround(final[k]));
    }
    const bodies=load(prefix+'-islands.json');
    for(const {islandId,areaCells,landfall} of result.admission.bodies){
        assert.equal(bodies.find(row=>row[0]===islandId)[1],areaCells);
        if(landfall)assert(open[landfall.waterCell]&&fine.readFloatLE(4*landfall.landCell)>0);
    }
    if(result.strict)assert.equal(result.imported.status,'pass');
    else assert(result.phase==='phase1'&&result.decision?.status==='geographic'&&result.admission.continents.length<2);
    assert.equal(result.regional.macro+result.regional.fine,32768);
    totals.interiors=(totals.interiors||0)+d.eligible.filter(b=>b.sourceKind!=='divergenceBoundary').length;
    totals.interiorSelected+=d.selected.filter(b=>!b.sourceBoundaryId).length;
    totals.pairs+=d.rows.length;
    totals.faces+=d.faces;
    totals.arcs+=d.arcs.length;
    totals.neutrals+=d.neutral;
    totals.probes+=d.ledger.length;
    totals.areas+=d.parts.length;
}
assert.deepEqual([totals.pairs,totals.faces,totals.probes],[78,4522,48]);
console.log(totals);
