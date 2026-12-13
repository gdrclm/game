'use strict';
// Single-use experimental adapter. Never imported by the application.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {m,hook}=require('./source.cjs');
const {prepare,attach,args,diff}=require('./physics.cjs');
const {hash,sizes,count}=require('../local-material/material.cjs');
const {worldgenFoundation:foundation,worldgenPhase0:phase0}=hook.systems;
assert.equal(hook.systems.worldgenMacro,m);
const version=foundation.generationVersions.segmented;
const originals={...m};
const stop=Symbol();
const signed=s=>s.output.map(c=>c.surface-s.level);
const stats=s=>({level:s.level,load:s.residual,water:s.mean-s.inventory,signed:hash(signed(s)),
    wet:s.output.filter(c=>c.depth>0).length});
function install(p,solution,mode){
    const {macroSeed,B,d,active,root,q,base,inventory}=p;
    const values=signed(solution);
    const mask=values.map(x=>Number(x>0));
    const crust={version:2,model:'certified-core-area-lab-v1',...sizes,registry:root.registry,seed:root.seed,
        sources:[{registry:root.registry,source:root.source,pieces:root.pieces}],fraction:hash(q)};
    const proof={model:version,macroSeed,B:hash(B),active:hash(active),sources:hash(d),initial:base.stats,final:stats(solution)};
    const spatial=surface=>{
        assert.equal(hash(surface.values),hash(values));
        const landRuns=[];
        mask.forEach((v,i)=>{
            if(!v)return;
            const prev=landRuns.at(-1);
            if(i%256&&prev&&prev[0]+prev[1]===i)prev[1]++;
            else landRuns.push([i,1]);
        });
        return {...crust,landRuns,bodies:m.measureContinentalBodies(mask,q,256,128)};
    };
    attach(B,d,false,(I,X,share)=>assert.equal(hash({I,X,share}),hash(active)));
    hook.mask=mode==='abrade'?null:f=>{
        for(let i=0;i<count;i++)f.values[i]=mask[i];
    };
    m.buildContinentalCrust=()=>crust;
    m.sampleContinentalCrust=c=>{assert.equal(c.registry,root.registry);return q;};
    m.publishContinentalCrust=(c,s)=>{
        assert.equal(c.registry,root.registry);
        return spatial(s);
    };
    m.describeCrustReliefResponse=(c,fields,pre,seed)=>{
        assert.equal(seed,macroSeed);
        assert.equal(hash(pre.values),hash(values));
        const sea=fields.seaLevelAppliedElevationField;
        assert.equal(hash(fields.macroElevationField.initialSubmarineElevationValues),hash(B));
        assert.equal(hash(sea.relativeElevationValues),hash(values));
        assert.equal(hash(sea.crustReliefTrace.inheritedBlend),hash(active.I));
        assert.equal(hash(sea.crustReliefTrace.deformed),hash(active.X));
        assert.equal(hash(sea.crustReliefTrace.responded),hash(diff(solution.output.map(x=>x.surface),base.rise)));
        assert.equal(c.registry,root.registry);
        return proof;
    };
    m.validateContinentalCrust=g=>{
        const expected={...spatial({values}),reliefResponse:proof};
        return hash(g.continentalCrust)===hash(expected)&&g.macroSeed===macroSeed&&g.plates.length===d.ledger.length&&
            g.plates.every(plate=>plate.plateClass==='kinematic'&&d.ledger.some(t=>t.id===plate.plateId))
            ?[]:['Segmented contact source mismatch'];
    };
    m.applyCrustReliefResponse=()=>solution.output.map((c,i)=>c.surface-base.rise[i]);
    m.buildIndependentShoreline=(bed,bounds,hot,stock,components)=>{
        assert.deepEqual(stock,inventory);
        assert.equal(hash(hot),hash(d.prepared));
        const chain=structuredClone(base.chain);
        if(chain){
            const peaks=new Set(chain.peaks.map(p=>p.cellIndex));
            chain.distinctEmergenceCount=components(mask,256,128,1).filter(body=>body.cellCount>=7&&
                body.cells.some(i=>peaks.has(i))&&body.cells.every(i=>bed[i]<=solution.level)).length;
        }
        return {cutoff:solution.level,land:mask,percentile:mask.filter(v=>!v).length/count,attempts:[],
            offshore:{elevation:solution.output.map(c=>c.surface),hotspotChain:chain},
            waterDatum:{...inventory,cutoff:solution.level,model:version,solution:stats(solution)}};
    };
}
function pass(p,solution,mode){
    install(p,solution,mode);
    let out;
    const frozen=phase0.createPhase0OrchestrationAdapter().run(p.root.seed);
    const macroSeedProfile=m.intakeMasterConstraints(frozen.outputs.phase1SafeSummaryBundle);
    assert.equal(frozen.outputs.phase0Bundle.worldSubSeedMap.macroGeographySeed,p.macroSeed);
    m.generateRiverSystem=input=>{
        if(mode==='abrade'){
            const fields=input.marineCarving.outputs.fields;
            assert.equal(hash(fields.preMarineRelativeElevationField.values),hash(signed(solution)));
            out=diff(fields.finalRelativeElevationField.values,fields.preMarineRelativeElevationField.values);
            throw stop;
        }
        return originals.generateRiverSystem(input);
    };
    m.buildRegionalArchipelago=input=>{
        assert.equal(hash(input.marineCarving.outputs.fields.finalRelativeElevationField.values),hash(signed(solution)));
        out=null;
        m.buildRegionalArchipelagoSurface=s=>{out=originals.buildRegionalArchipelagoSurface(s);throw stop;};
        originals.buildRegionalArchipelago(input);
        throw stop;
    };
    try{
        m.generateMacroGeographyEndToEnd({...args,macroSeed:p.macroSeed,macroSeedProfile,
            phase1Constraints:m.normalizePhase1SeedConstraints(macroSeedProfile),includeDebugArtifacts:false});
    }catch(e){if(e!==stop)throw e;}
    finally{Object.assign(m,originals);}
    assert.notEqual(out,undefined);
    return out;
}
function integrate(folder,index){
    const p=prepare(folder,index,false);
    const {seed}=p.root;
    const checks=JSON.parse(fs.readFileSync(folder+'/i/checks.json'))[index];
    assert.equal(hash(p.d),checks.delivery);
    assert.deepEqual(p.base.stats,checks.base);
    const abrasion=pass(p,p.base.solution,'abrade');
    const eroded=p.base.support.map((x,i)=>x+abrasion[i]);
    const post=p.water(eroded);
    const surface=pass(p,post,'refine');
    console.log(seed,'coast',abrasion.filter(v=>v).length,'regional',surface?.grid);
    if(surface)fs.writeFileSync(folder+'/i/'+seed+'-grid.json',JSON.stringify(surface.grid));
    return {p,abrasion,post,surface};
}
module.exports={integrate,install,originals,foundation,version,stats,signed};
