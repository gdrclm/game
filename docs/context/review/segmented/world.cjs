'use strict';
const fs=require('node:fs');
const {gzipSync}=require('node:zlib');
const assert=require('node:assert/strict');
const {hash,publish,count}=require('../local-material/material.cjs');
const {m,hook}=require('./source.cjs');
const {integrate,install,originals,foundation,version,stats,signed}=require('./integrate.cjs');
const {balance}=require('./balance.cjs');
const folder=process.argv[2],i=Number(process.argv[3]);
const state=integrate(folder,i);
if(process.argv[4]==='grid')process.exit(0);
const {p,abrasion,post,surface}=state;
const {solution,regional,cols}=balance(folder,state);
const {seed}=p.root;
const values=signed(solution);
const pub=publish(m,p.cells,values,p.root);
console.log('balanced',stats(solution),pub.counts);
install(p,solution,'final');
let output,context,regionalRead=false;
m.buildRegionalArchipelagoSurface=({seafloor})=>{
    const {originX,originY,width,height,subdivision}=surface.grid;
    for(let j=0;j<surface.signed.length;j++){
        const u=j%width,v=Math.floor(j/width);
        if(u&&v&&u!==width-1&&v!==height-1)continue;
        const index=originX+Math.round(u/subdivision)+256*(originY+Math.round(v/subdivision));
        const form=seafloor.valueEncoding[seafloor.values[index]];
        surface.coastalBoundary[j]=Number(form!=='land'&&form!=='inland_water');
    }
    regionalRead=true;
    return surface;
};
m.buildRegionalArchipelago=input=>{
    context=input;
    assert.equal(hash(input.marineCarving.outputs.fields.finalRelativeElevationField.values),hash(values));
    return originals.buildRegionalArchipelago(input);
};
m.generateMacroGeographyEndToEnd=input=>{
    output=originals.generateMacroGeographyEndToEnd(input);
    return output;
};
const result=foundation.assessWorldSeed(seed,{generationVersion:version,admissionVersion:'geography-admission-v1'});
const a=result.attempt;
console.log(a.status,a.phase,a.message,a.decision?.code,a.phase1Reasons,regionalRead);
if(!output||!regionalRead||!['accepted','geographic','retryable_gameplay'].includes(a.status)){
    console.log(JSON.stringify(a.decision)?.slice(0,500));
    if(output)console.log(m.validateMacroGeographyPackage(output.macroGeographyPackage).errors?.slice(0,5));
    throw Error(a.message||'Unresolved attempt');
}
const g=output.macroGeographyPackage,r=g.regionalArchipelago,ad=a.admission;
assert.equal(hash(pub.bodies),hash(ad.continents));
assert.equal(hash(Buffer.from(surface.signed.buffer)),regional.signed);
assert.equal(hash(p.cells),p.material);
assert.equal(hash(p.d),JSON.parse(fs.readFileSync(folder+'/i/checks.json'))[i].delivery);
assert(!m.validateContinentalCrust(g).length);
assert(m.validateContinentalCrust({...g,continentalCrust:{...g.continentalCrust,registry:'bad'}}).length);
const strict=hook.strict;
assert.equal(Boolean(strict),a.strictExport);
let imported=null;
if(strict){
    const copy=JSON.parse(JSON.stringify(strict));
    assert.equal(copy.generationVersion,version);
    assert.equal(hash(copy),hash(strict));
    const {macroGeographyPackage,macroGeographyHandoffPackage}=copy.phase1;
    m.assertMacroGeographyPackage(macroGeographyPackage,{requireSemanticCompleteness:true});
    m.assertFoundationRecordReferences(macroGeographyPackage);
    const {pressureSeed,rhythmSeed}=copy.phase0.outputs.phase0Bundle.worldSubSeedMap;
    const run=hook.systems.worldgenPhase2.createPhase2Engine().run({
        macroGeographyPackage,macroGeographyHandoffPackage,pressureSeed,rhythmSeed});
    const {exportResult,validationReport}=run.output;
    assert.equal(validationReport.finalStatus,'pass');
    assert(exportResult.exported);
    assert.equal(hash(exportResult.bundle),hash(copy.phase2));
    imported={phase0:hash(copy.phase0.outputs.phase0Bundle),phase1:hash(copy.phase1),phase2:hash(copy.phase2),
        pressure:hash(copy.phase2.pressureFieldPackage),rhythm:hash(copy.phase2.environmentalRhythmPackage),
        report:hash(validationReport),status:validationReport.finalStatus};
    assert.notEqual(imported.pressure,imported.rhythm);
}
const {d}=p;
const sources=new Set([...d.arcs.map(t=>'volc_'+t.arcGuideId),...d.prepared.map(t=>'volc_'+t.hotspotSeedId)]);
assert(g.volcanicZones.every(zone=>sources.has(zone.volcanicZoneId)));
assert(r.processAttempts.length===1&&!r.processAttempts[0].unresolvedMacroIslandIds.length);
assert.equal(hash(pub.bodies),hash(g.continentalCrust.bodies));
assert.equal(hash(g.continentalCrust.reliefResponse.final),hash(stats(solution)));
assert.deepEqual(r.grid,regional.grid);
const ledger={version,root:p.root,macroSeed:p.macroSeed,inventory:p.inventory,material:p.material,
    faceEncoding:'[A cell, B cell, projected length, crystalline B-A]',...d,chain:p.base.chain};
const prefix=folder+'/i/'+seed;
const write=(name,data)=>fs.writeFileSync(prefix+name,JSON.stringify(data)+'\n');
fs.writeFileSync(prefix+'.json.gz',gzipSync(JSON.stringify(ledger),{level:9}));
const bodies=r.islandRecords.map(island=>{
    let q=0,margin=0,n=0;
    for(const [a,b] of island.landRuns)for(let j=a;j<a+b;j++){
        const t=5*(count+j);
        assert(surface.signed[j]>0&&cols[t]>0);
        n++;q+=cols[t+3];margin+=cols[t+4];
    }
    return [island.islandId,n,island.physicalOrigin.mechanism,q/n,margin/n];
});
const report={version,seed,ledger:hash(ledger),faces:d.faces,segments:d.parts.length,arcs:d.arcs.length,
    neutral:d.neutral,exactChanges:d.exactChanges,basins:d.selected.map(b=>b.sourceBoundaryId),
    winner:d.winner?.id,scores:d.ledger.map(v=>[v.id,v.ocean,v.material.margin,v.score,Boolean(v.ref)]),
    pre:p.base.stats,abrasion:abrasion.filter(v=>v).length,post:stats(post),regional,final:stats(solution),
    publication:pub,admission:ad,status:a.status,phase:a.phase,decision:a.decision,
    strict:a.strictExport,imported,geography:hash(g),routes:g.macroRoutes.length,
    mountains:g.mountainSystems.length,rivers:g.riverBasins.length,riverDigest:hash(g.riverBasins),volcanic:g.volcanicZones.length,
    waterLinks:r.waterNetwork.links.length,origins:r.summary.originCounts,process:r.processAttempts,
    failures:a.phase1Reasons,checks:a.checks};
write('-result.json',report);
write('-islands.json',bodies);
write('-maps.json',{B:p.B,q:p.q,free:p.base.solution.output.map(c=>c.free),pre:p.base.signed,
    abrasion,post:signed(post),final:values,rise:p.base.rise,open:Array.from(m.indexRegionalOpenWater(surface)),
    mountains:context.marineCarving.outputs.fields.macroLandformField.values,projection:r.grid});
fs.writeFileSync(prefix+'.f32',Buffer.from(surface.signed.buffer));
console.log('done',a.strictExport,ad.reasons.map(x=>x.code),ad.connected,report.process);
