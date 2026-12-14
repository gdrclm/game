'use strict';
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const assert=require('node:assert/strict');
const {worldgenFoundation:f,worldgenAdmission:a}=require(process.cwd()+'/js/worldgen/foundation/node.cjs').loadWorldGen();
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const folder=process.argv[2];
const summary=v=>({extent:v.extent,records:v.bodies.length,shaped:v.shaped,landed:v.landed,
    ports:v.seas.reduce((n,x)=>n+x.eligibleIds.length+x.transitIds.length,0),connected:v.connected,
    networks:v.seas.length,reasons:v.reasons.map(x=>x.code)});
async function run(){
    const log=[];
    for(const {seed,strict,original} of require('./historical.json')){
        const options={generationVersion:f.generationVersions.independent,includeAdmission:true};
        const {admission:old,...prior}=f.runWorldGenFoundation(seed,{...options,admissionVersion:a.historical});
        assert.equal(hash(old),original);
        assert.equal(hash(prior),strict);
        const {admission,...world}=f.runWorldGenFoundation(seed,options);
        assert.equal(hash(world),strict);
        assert.equal(admission.version,a.version);
        assert(a.consistent(admission));
        assert.deepEqual(admission.bodies,old.bodies);
        assert.deepEqual(admission.seas,old.seas);
        log.push({seed,model:'C3',...summary(admission)});
    }
    const pause=async(seed,admissionVersion)=>{
        const controller=new AbortController();
        const signal=controller.signal;
        const resume=JSON.parse(JSON.stringify(await f.selectWorld(seed,{generationVersion:f.generationVersions.independent,admissionVersion,signal,onAttempt:()=>controller.abort()})));
        assert.equal(resume.status,'cancelled');
        assert.equal(resume.cursor,1);
        assert.deepEqual(JSON.parse(JSON.stringify(await f.selectWorld(seed,{generationVersion:f.generationVersions.independent,admissionVersion,resume,signal}))),resume);
        await assert.rejects(f.selectWorld(seed,{generationVersion:f.generationVersions.independent,admissionVersion:admissionVersion===a.version?a.historical:a.version,resume,signal}),/checkpoint/);
        return resume;
    };
    await pause(981738812,a.historical);
    const chosen=await f.selectWorld(981738812,{generationVersion:f.generationVersions.independent});
    assert.equal(chosen.effectiveSeed,981738812);
    assert.equal(chosen.cursor,1);
    const resume=await pause(406479959,a.version);
    for(const corrupt of [v=>delete v.extent,v=>v.extent.emergent=0,v=>v.extent.marineIslandArea=0,v=>v.connected++,v=>v.bodies.pop(),v=>v.seas.pop(),v=>v.reasons.pop()]){
        const bad=structuredClone(resume);
        corrupt(bad.history[0][0].admission);
        await assert.rejects(f.selectWorld(406479959,{generationVersion:f.generationVersions.independent,resume:bad,signal:AbortSignal.abort()}),/checkpoint/);
    }
    assert.throws(()=>a.measureAdmission({}),/Missing/);
    for(const model of ['I','J'])for(const {seed} of require('../local-material/registry.json')){
        const root=folder+(model==='I'?'':'/jr');
        const c=JSON.parse(fs.readFileSync(root+'/j/'+seed+'-capture.json'));
        const surface={grid:c.regionalGrid,signed:new Float32Array(Uint8Array.from(fs.readFileSync(root+'/i/'+seed+'.f32')).buffer),
            coastalBoundary:Uint8Array.from(c.open)};
        const islands=a.measureIslands(c.g.regionalArchipelago,surface);
        assert.deepEqual(islands.bodies,c.ad.bodies);
        assert.deepEqual(islands.seas,c.ad.seas);
        const next=a.evaluate({...c.ad,islands:{...islands,extent:a.surveyExtent(surface)}});
        assert(a.consistent(next));
        log.push({seed,model,...summary(next)});
    }
    fs.writeFileSync(__dirname+'/policy.json',JSON.stringify(log,null,1)+'\n');
}
run().catch(err=>{console.error(err.stack.slice(0,1200));process.exitCode=1;});
