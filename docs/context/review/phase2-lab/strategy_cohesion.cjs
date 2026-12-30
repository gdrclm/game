'use strict';
// Continental support is measured on the entire body. Seasonal connection is
// independent of port selection. Only exposed cells receive segment values.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const E=require('./axis_endpoints.cjs');
const B=require('./strategy_observation.cjs');
const {sum}=require('./site_binding.cjs');
const M=require('./route_metric.cjs');
const hyd=C.owner('macro/continental-cohesion-analyzer.js',
    'buildSegmentCorePotentialSummary,buildSegmentFracturedPeripherySummary,buildCorePotentialContinentSummary,'+
    'buildFracturedPeripheryContinentSummary,buildContinentalCohesionComposite,classifyPassability,buildNamespace,deriveSubSeed');
const version='lab-inland-cohesion-1';
const quant=x=>Math.round(x*10000)/10000;
const mean=a=>sum(a)/a.length;
const weighted=(rows,k)=>sum(rows.map(r=>r[k]*r.cellCount))/sum(rows.map(r=>r.cellCount));

function evaluate(x,ob,mode='observed'){
    assert(['observed','flat','exteriorError'].includes(mode));
    const {s,slopes,byId}=ob,{c,g}=x;
    const {work,mesh}=E.substrate(c);
    const {worldBounds}=g;
    const n=mesh.body.length;
    const make=fieldId=>({field:{fieldId,worldBounds,values:Array(n).fill(null)},
        analysis:{outputId:fieldId+'Analysis',continentSummaries:[]}});
    const pass=make('facetProjection'),sectors=make('exposedSegment'),core=make('corePotential'),frac=make('fracturedPeriphery');
    const mask=pass.field.analyzedMaskValues=Array(n).fill(0);
    const barrier=sectors.field.barrierMaskValues=Array(n).fill(0);
    const prior=new Map(c.price.cores.map(u=>[u.access,u]));
    for(const k of s.fields.flooded)barrier[k]=1;
    const segmentPotentials=core.analysis.segmentPotentials=[];
    const segmentPeripheries=frac.analysis.segmentPeripheries=[];
    const continentBodies=[],diagnosis=[],segments=[];
    const sorted=s.sectors.slice().sort((a,b)=>a.access-b.access);
    const byAccess=new Map(sorted.map((v,j)=>[v.access,j]));
    for(const k of s.main.slice().sort((a,b)=>a-b)){
        const id='body_'+k;
        const cells=s.fields.allCells.filter(v=>mesh.body[v]===k);
        const t=c.u.bodies[k],ctx=work.get(k);
        const parts=sorted.filter(v=>v.body===k);
        assert.equal(cells.length,t.area);
        assert.equal(parts.length,t.sectors);
        ctx.continentStressSummary.summaryId='stress_'+id;
        ctx.continentClimateSummary.summaryId='climate_'+id;
        const body={continentId:id,continentBodyId:id,cellCount:cells.length,cellIndices:cells,coastalCellRatio:t.coast};
        continentBodies.push(body);
        const dry=parts.flatMap(v=>v.cells);
        const slope=j=>mode==='flat'?1:slopes.get(j);
        const travel=mean(dry.map(slope));
        pass.analysis.continentSummaries.push({continentId:id,meanInteriorPassability:travel,
            passabilityClass:hyd.classifyPassability(travel),...ctx.continentPassabilitySummary});
        sectors.analysis.continentSummaries.push({continentId:id,regionalSegmentCount:parts.length,segmentedCellCount:dry.length});
        const list=parts.map(a=>{
            const face=byId.get(a.access);
            const shell=mode==='exteriorError'?a.outside:face.exterior;
            const seg=E.segmentFor(mode==='flat'?{...a,passability:1}:a,byAccess.get(a.access),t,shell);
            for(const h of a.cells)assert(ctx.hydrologyLookups.watershedByCell.has(h));
            const score=hyd.buildSegmentCorePotentialSummary(seg,ctx);
            assert(M.unit(score.corePotentialScore));
            assert.equal(score.exteriorEdgeDensity,quant(Math.min(1,shell/(a.cells.length*2))));
            if(!face.coast&&mode!=='exteriorError')assert.equal(score.coastalAccessSupport,0);
            for(const h of a.cells){
                assert(!barrier[h]&&!mask[h]&&M.unit(slope(h)));
                mask[h]=1;
                pass.field.values[h]=slope(h);
                sectors.field.values[h]=seg.segmentIndex+1;
                core.field.values[h]=score.corePotentialScore;
            }
            return {a,seg,score,face};
        });
        const potentials=list.map(r=>r.score);
        const lead=Math.max(...potentials.map(z=>z.corePotentialScore));
        ctx.leadingCorePotentialScore=lead;
        const top=hyd.buildCorePotentialContinentSummary(id,potentials,body,ctx.continentClimateSummary,ctx.continentStressSummary);
        assert(top.climateSummaryAvailable&&top.climateStressSummaryAvailable);
        assert.equal(top.leadingCorePotentialScore,lead);
        const fractures=list.map(({a,seg,score,face})=>{
            const f=hyd.buildSegmentFracturedPeripherySummary(seg,{...ctx,corePotential:score});
            assert(M.unit(f.fracturedPeripheryScore));
            for(const h of a.cells)frac.field.values[h]=f.fracturedPeripheryScore;
            if(a.bank&&mode==='observed'){
                const v=prior.get(a.access);
                assert.equal(v.core,Math.round(score.corePotentialScore*1000)/1000);
                assert.equal(v.fracture,Math.round(f.fracturedPeripheryScore*1000)/1000);
            }
            segments.push({body:k,access:a.access,segment:seg.regionalSegmentId,cells:a.cells.length,bank:a.bank,
                edges:face.exterior,barrier:face.barrier,coast:score.coastalAccessSupport,grade:seg.meanInteriorPassability,
                core:score.corePotentialScore,fracture:f.fracturedPeripheryScore});
            return f;
        });
        const broken=hyd.buildFracturedPeripheryContinentSummary(id,fractures,body,top);
        segmentPotentials.push(...potentials);
        segmentPeripheries.push(...fractures);
        core.analysis.continentSummaries.push(top);
        frac.analysis.continentSummaries.push(broken);
        const area=weighted(potentials,'corePotentialScore'),outer=weighted(fractures,'fracturedPeripheryScore');
        assert.equal(quant(mean(potentials.map(v=>v.corePotentialScore))),top.meanCorePotential);
        assert.equal(quant(mean(fractures.map(v=>v.fracturedPeripheryScore))),broken.meanFracturedPeriphery);
        diagnosis.push({body:k,total:cells.length,dry:dry.length,small:parts.filter(a=>a.cells.length===1).length,
            sectors:parts.length,interior:parts.filter(a=>!a.bank).length,travel,core:top.meanCorePotential,
            coreByArea:area,periphery:broken.meanFracturedPeriphery,peripheryByArea:outer});
    }
    const ns=hyd.buildNamespace('continentalCohesionField');
    const input={intermediateOutputs:{continentBodies:{continentBodies}}};
    const out=hyd.buildContinentalCohesionComposite(input,{worldBounds},pass,sectors,core,frac,
        ns,hyd.deriveSubSeed(g.macroSeed,ns));
    const {field,summaries}=out;
    assert.equal(summaries.summary.analyzedCellCount,s.fields.cells.length);
    assert.deepEqual(field.analyzedMaskValues,mask);
    assert.equal(field.size,n);
    for(const k of s.fields.cells){
        assert(sectors.field.values[k]>0&&mask[k]&&!barrier[k]);
        const actual=pass.field.values[k]*.42+core.field.values[k]*.31+(1-frac.field.values[k])*.19+.08;
        assert.equal(field.values[k],quant(actual));
    }
    for(const row of summaries.continentSummaries){
        const body=continentBodies.find(t=>t.continentId===row.continentId);
        const d=diagnosis.find(q=>'body_'+q.body===row.continentId);
        assert.equal(row.sourceCellCount,d.total);
        assert.equal(row.regionalSegmentCount,d.sectors);
        assert.equal(row.analyzedCellCount,d.dry);
        assert.equal(row.meanCorePotential,d.core);
        assert.equal(row.meanFracturedPeriphery,d.periphery);
        assert.equal(row.meanInteriorPassability,quant(d.travel));
        const active=body.cellIndices.filter(j=>mask[j]).map(j=>field.values[j]);
        assert.equal(row.meanContinentalCohesion,quant(mean(active)));
        d.cohesion=row.meanContinentalCohesion;
    }
    const inputs={continentalCohesionSummaries:summaries,corePotentialAnalysis:core.analysis,
        fracturedPeripheryAnalysis:frac.analysis};
    return {version,mode,inputs,field,diagnosis,segments};
}
function load(x){
    return evaluate(x,B.load(x));
}
module.exports={load,evaluate,version};
