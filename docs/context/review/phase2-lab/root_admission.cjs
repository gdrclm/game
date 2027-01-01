'use strict';
// Post-formation geography-admission-v2 in a world without a rectangular clipping boundary.
// A physical island can border several seas. Evaluate the actual footprint of each group separately.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const R=require('./root_bound.cjs');
const {join}=require('node:path');
const implementation='lab-sphere-geography-1';

function survey(bound,frame){
    const {x,g,header}=bound;
    const {c}=x;
    const api=x.systems.worldgenAdmission;
    assert.equal(api.version,'geography-admission-v2');
    assert.equal(frame.seed,header.seed);
    assert.equal(frame.macroSeed,g.macroSeed);
    assert.equal(frame.stone,c.u.stone);
    assert.equal(frame.kinship,c.v.w.certificate.kinship);
    const kin=C.read(join(c.v.prepared.directory,'..','..',frame.seed+'-kinship.json'));
    assert.equal(kin.seed,header.seed);
    assert.equal(kin.z,frame.height);
    assert.deepEqual(frame.continents,kin.continents.map(({supported,...r})=>r));
    assert.deepEqual(frame.mountains,kin.mountains.map(r=>r.id));
    assert.deepEqual(frame.detached,kin.islands.map(v=>v.anchor));
    assert.equal(frame.coast,c.u.bank);
    assert.equal(frame.clock,c.u.clock);
    const n=c.mesh.body.length;
    assert.equal(frame.minimumLandCells,x.m.getContinentMinimumSize(n));
    const sizes=new Map();
    for(const k of c.mesh.body)if(k>=0)sizes.set(k,(sizes.get(k)||0)+1);
    const main=C.index(g.continents,'continentId');
    const mountains=C.index(g.mountainSystems,'mountainSystemId');
    const got=new Map();
    for(const land of frame.continents){
        const {anchorCell:a,landCells:area,largestContinentalPatchCells:patch,continentalCells:solid}=land;
        assert(main.has('body_'+a)&&!got.has(a));
        assert.equal(sizes.get(a),area);
        assert(area>=frame.minimumLandCells&&Number.isInteger(solid)&&solid>=patch&&solid<=area);
        assert(Number.isInteger(patch)&&patch>=0);
        got.set(a,area);
    }
    assert.equal(got.size,main.size);
    assert.equal(frame.supportedBodyCount,frame.continents.filter(r=>2*r.largestContinentalPatchCells>=r.landCells).length);
    assert.deepEqual(new Set(frame.mountains),new Set(mountains.keys()));
    assert.equal(frame.mountains.length,mountains.size);
    const water=new Map();
    const bodies=new Map(frame.bodies.map(v=>[v.anchor,v]));
    assert.equal(bodies.size,frame.bodies.length);
    assert.deepEqual(frame.detached,[...bodies.keys()]);
    const banks=new Map();
    for(const q of c.coast.coastContacts){
        if(!q.islandId)continue;
        const id=q.islandId+'/'+q.seaRegionId;
        if(!banks.has(id))banks.set(id,[]);
        banks.get(id).push(q);
    }
    let emerged=0,islandArea=0,totalDetached=0;
    for(const a of bodies.values()){
        assert(!got.has(a.anchor)&&sizes.has(a.anchor)&&sizes.get(a.anchor)<frame.minimumLandCells);
        assert.equal(a.areaCells,64*sizes.get(a.anchor));
        assert(Number.isSafeInteger(a.witness)&&a.witness>=0&&a.witness%64===0);
        assert.equal(c.mesh.body[Math.floor(a.witness/64)],a.anchor);
        assert.equal(a.islandId,'island_'+a.anchor);
        assert(a.square===true&&a.interior===true);
        totalDetached+=a.areaCells/64;
        if(a.contacts.length){emerged++;islandArea+=a.areaCells/64;}
        for(const v of a.contacts){
            const key=a.islandId+'/sea_'+v.sea;
            const group=banks.get(key);
            assert(group?.length&&banks.delete(key));
            assert.equal(group.reduce((sum,t)=>sum+t.rows.length,0),v.edges);
            const best=group.map(q=>q.leastSlope).sort((a,b)=>a.value-b.value||a.index-b.index)[0];
            assert.equal(best.index,v.index);
            assert.deepEqual(best.tokens,[v.landCell,v.waterCell]);
            assert.equal(c.mesh.body[Math.floor(v.landCell/64)],a.anchor);
            assert.equal(c.mesh.sea[Math.floor(v.waterCell/64)],v.sea);
            if(!water.has(v.sea))water.set(v.sea,new Set());
            water.get(v.sea).add(a.anchor);
        }
    }
    assert.equal(banks.size,0);
    assert.equal(sizes.size,got.size+bodies.size);
    const dryArea=[...sizes.values()].reduce((s,k)=>s+k,0);
    assert.deepEqual(frame.extent,{envelopeArea:n,clipped:0,detached:bodies.size,emergent:emerged,
        dryArea,openWaterArea:n-dryArea,detachedArea:totalDetached,marineIslandArea:islandArea});
    const arch=C.index(g.archipelagoRegions,'archipelagoId');
    const groups=C.index(c.coast.groups,'id');
    const passages=C.index(g.chokepoints,'chokepointId');
    assert.deepEqual(new Set(arch.keys()),new Set(groups.keys()));
    assert.deepEqual(new Set(c.p.records.recordLinks.map(q=>q.chokepointId)),new Set(passages.keys()));
    assert.equal(passages.size,c.p.passages.length);
    const base={macroSeed:g.macroSeed,minimumLandCells:frame.minimumLandCells,continents:frame.continents,
        mountains:frame.mountains,passages:[...passages.keys()]};
    const sections=[];
    const fields=t=>{
        const set=new Set(t.members);
        assert(set.size>=2&&set.size===t.members.length);
        const row=arch.get(t.id);
        assert(row.seaRegionIds.includes('sea_'+t.sea));
        const addressed=t.members.map(k=>{
            assert(water.get(t.sea)?.has(k));
            const {islandId,areaCells,square,interior,contacts}=bodies.get(k);
            const {landCell,waterCell}=contacts.find(a=>a.sea===t.sea);
            return {islandId,areaCells,square,interior,eligibleShape:square&&interior&&areaCells>=16,
                landfall:{islandId,landCell,waterCell}};
        });
        const ids=v=>addressed.filter(a=>a.eligibleShape===v).map(a=>a.islandId);
        return {physicalParents:addressed.map(a=>a.islandId),archipelagos:[t.id],
            islands:{bodies:addressed,extent:frame.extent,seas:[{waterCell:addressed[0].landfall.waterCell,
                eligibleIds:ids(true),transitIds:ids(false)}]}};
    };
    for(const a of groups.values())sections.push(api.evaluate({...base,...fields(a)}));
    if(!groups.size)sections.push(api.evaluate({...base,physicalParents:[],archipelagos:[],islands:{bodies:[],seas:[]}}));
    for(const a of sections){
        assert(api.consistent(a));
        assert.deepEqual(a.reasons,sections[0].reasons);
        assert(!Object.hasOwn(a,'minimumIslands'));
    }
    const distinct=new Set([...groups.values()].flatMap(v=>v.members));
    const coverage={detached:bodies.size,withCoast:emerged,memberBodies:distinct.size,
        groupCount:groups.size,groupEntries:[...groups.values()].reduce((s,t)=>s+t.members.length,0),
        multipleSeas:frame.bodies.filter(b=>b.contacts.length>1).length,
        bySea:[...water].map(([id,ids])=>({sea:id,islands:[...ids]}))};
    const a=sections[0];
    return {seed:frame.seed,version:a.version,implementation,eligible:a.eligible,reasons:a.reasons,
        source:C.hash(frame),network:header.packet,coverage,sections};
}
function load(out){
    const {bound}=R.boundFrom(out);
    return survey(bound,C.read(join(out,'geography.json')));
}
if(require.main===module)console.log(JSON.stringify(load(process.argv[2])));
function classify(bound,result,data,admission){
    assert.equal(bound.header.packet,admission.network);
    if(data.exported){
        assert.equal(data.status,'pass');
        return {phase:'phase2',strictExport:true,eligible:admission.eligible,status:admission.eligible?'accepted':'geographic'};
    }
    const {x,g}=bound;
    // The foundation registration closes over its Phase 2 instance. Rebind the identical policy to this
    // session's actual pressure, timing and geospatial readers, not the historical singleton.
    const {compileFunction}=require('node:vm');
    const filename=join(__dirname,'../../../../js/worldgen/foundation/retry.js');
    const policy=require('node:fs').readFileSync(filename,'utf8');
    const systems={...x.systems,worldgenPhase2:x.p};
    compileFunction(policy,['window'],{filename})({Game:{systems}});
    const a=systems.worldgenRetry;
    assert.equal(a.version,'measured-suitability-v1');
    const {pressureSeed,rhythmSeed}=x.c.v.w.streams;
    const input={macroGeographyPackage:g,pressureSeed,rhythmSeed};
    const evidence=a.classifyPhase2(input,{output:result.output,stageResults:result.header.stageResults});
    const trial={status:evidence.status,strictExport:false,decision:evidence,checks:data.problems,
        retryPolicy:a.version,phase:'phase2'};
    const measured=admission.sections.every(section=>a.canRetry({...trial,admission:section}));
    if(evidence.verified!==measured)throw new Error('inconsistent Phase 2 rejection');
    return {...trial,eligible:false,geographicEligibility:admission.eligible,verified:measured,
        source:C.hash(policy)};
}
module.exports={survey,load,implementation,classify};
