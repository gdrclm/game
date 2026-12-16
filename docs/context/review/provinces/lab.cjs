'use strict';
// One process per version and input. Reuse the private I + J operators.
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module');
const assert=require('node:assert/strict');
const {hash,count,read}=require('../local-material/material.cjs');
const [dir,n,mode]=process.argv.slice(2);
const index=Number(n),keys=require('./keys.json')[index],seed=keys.seed;
const [stream,kind]=path.basename(dir).split('-'),cfg=keys[stream];
assert(cfg&&['pairs','null','J'].includes(kind));
const version='worldgen-v1-06a2k-'+stream+'-'+kind;
const load=s=>JSON.parse(fs.readFileSync(dir+'/'+s));
const write=(s,v)=>fs.writeFileSync(dir+'/'+s,JSON.stringify(v)+'\n');
const root=load(seed+'-root.json');
assert.deepEqual(root,load('../'+stream+seed+'-stocks.json').results[kind].root);
const pin=require('../local-material/registry.json');
assert.equal(pin[index].seed,seed);
pin[index]=root;
function once(src,key,value){
    assert.equal(src.split(key).length,2,key);
    return src.replace(key,()=>value);
}
const ext=Module._extensions['.js'];
Module._extensions['.cjs']=(mod,file)=>{
    if(!file.includes('/review/segmented/'))return ext(mod,file);
    let src=fs.readFileSync(file,'utf8');
    if(file.endsWith('/physics.cjs')){
        src=once(src,'material:before};','material:before,run,field};');
        if(stream==='causal')src=once(src,'assert.equal(k.digest,old[index].kinematics);',
            'assert.equal(k.digest,kinematics(macroSeed,"relabel").digest);');
    }
    if(file.endsWith('/integrate.cjs')){
        src=once(src,'/i/checks.json','/i/'+seed+'-checks.json');
        src=once(src,'phase0.createPhase0OrchestrationAdapter()', 'phase0.createPhase0OrchestrationAdapter('+JSON.stringify(cfg.streams??undefined)+')');
    }
    mod._compile(src,file);
};
if(mode==='pre'){
    const {kinematics,deliver,facesFor,m}=require('../segmented/source.cjs');
    const {prepare,attach,args}=require('../segmented/physics.cjs');
    const intervention=index===0&&kind==='pairs'&&stream==='historical';
    const p=prepare(dir,index,intervention);
    assert.deepEqual(p.inventory,cfg.inventory);
    assert.equal(p.macroSeed,cfg.macroSeed);
    const k=kinematics(p.macroSeed);
    assert.equal(hash(deliver(kinematics(p.macroSeed,'relabel'),p.cells)),hash(p.d));
    const src=load(seed+'-registry.json');
    const labels=new Map(src.owners.map((o,i)=>[o,o.split('/').slice(0,2).join('/')+'/alias'+i]));
    src.owners=src.owners.map(o=>labels.get(o));
    for(const piece of src.pieces){
        piece[0]=labels.get(piece[0])??piece[0];
        if(piece[3]) {
            const cut=piece[3].lastIndexOf('/');
            piece[3]=labels.get(piece[3].slice(0,cut))+piece[3].slice(cut);
        }
    }
    const renamed=read(src,root);
    assert.equal(hash(renamed),p.material);
    assert.equal(hash(deliver(k,renamed)),hash(p.d));
    const {owners}=facesFor(k);
    const {base,water}=p;
    const summarize=v=>{
        const z=v.output.map(r=>r.surface-v.level);
        assert(Math.abs(v.mean-v.inventory)<1e-10&&v.residual<1e-10);
        return {level:v.level,error:v.mean-v.inventory,load:v.residual,signed:hash(z),
            wet:z.filter(t=>t<=0).length,changes:z.filter((t,i)=>(t>0)!==(base.signed[i]>0)).length};
    };
    const bed=water(Array(count).fill(0));
    const higher=water(base.support,2*p.inventory.equivalentDepth);
    assert(higher.level>base.solution.level);
    assert.equal(summarize(water(base.support)).signed,base.stats.signed);
    const row={version,stream,seed,kinematics:k.digest,registry:root.registry,q:hash(p.q),
        columns:hash(p.columns),delivery:hash(p.d),parts:p.d.parts.length,arcs:p.d.arcs.length,
        winner:p.d.winner?.id,stock:p.inventory.equivalentDepth,bed:summarize(bed),pre:base.stats,
        doubleWater:summarize(higher),renamed:true,restored:true};
    if(intervention){
        const rev=kinematics(p.macroSeed,'reverse'),d=deliver(rev,p.cells);
        const reverse=p.run(d,p.field(p.macroSeed,p.B,d,false,undefined,rev.motion));
        row.intervention={...p.checks,reverse:summarize(reverse.solution)};
        const a=p.columns.findIndex((v,i)=>i%256<255 && p.q[i]>.999999 && p.q[i+1]>.999999
            && v.thickness>p.columns[i+1].thickness && v.density!==p.columns[i+1].density);
        assert(a>=0);
        const first=p.columns[a],second=p.columns[a+1];
        const delta=(first.thickness-second.thickness)/2;
        const mass=()=>p.columns.slice(a,a+2).reduce((x,v)=>x+v.thickness*v.density,0);
        const start=mass();
        p.columns[a]={...first,thickness:first.thickness-delta};
        p.columns[a+1]={thickness:second.thickness+delta,
            density:(second.density*second.thickness+first.density*delta)/(second.thickness+delta)};
        const changed=water(base.support);
        assert(Math.abs(mass()-start)<1e-12);
        assert(changed.output[a].surface<base.solution.output[a].surface);
        assert(changed.output[a+1].surface>base.solution.output[a+1].surface);
        row.intervention.exchange={a,delta,start,end:mass(),before:[first,second],after:p.columns.slice(a,a+2),...summarize(changed)};
        p.columns.splice(a,2,first,second);
        assert.equal(summarize(water(base.support)).signed,base.stats.signed);
    }
    if(kind==='J'&&stream==='historical'){
        const expected=require('../inheritance/ledger.json').worlds[seed];
        assert.equal(row.bed.signed,expected.info.stages.inherited.signed);
        assert.deepEqual(base.stats,expected.integrated.pre);
    }
    if(kind!=='J'){
        const control=load('../'+stream+'-J/'+seed+'-pre.json');
        for(const key of ['stock','kinematics','q'])assert.equal(control[key],row[key]);
    }
    write(seed+'-field.json',{pre:base.signed,B:p.B,q:p.q,owners:Array.from(owners),support:base.support,
        rise:base.rise,bed:bed.output.map(c=>c.surface-bed.level)});
    attach(p.B,p.d,false,()=>{});
    const fields=m.generateObservedContactTectonicSkeleton({...args,macroSeed:p.macroSeed}).outputs.fields;
    write(seed+'-fracture.json',fields.fractureMaskField);
    write(seed+'-spans.json',p.d.rows);
    const checks=[];
    checks[index]={delivery:row.delivery,base:base.stats};
    write('i/'+seed+'-checks.json',checks);
    write(seed+'-pre.json',row);
    console.log(version,seed,row.pre.level,row.parts);
} else {
    assert.equal(mode,'full');
    assert.equal(load(seed+'-pre.json').version,version);
    const file=require.resolve('../inheritance/variant.cjs');
    const mod=new Module(file,module);
    mod.filename=file;
    mod.paths=Module._nodeModulePaths(path.dirname(file));
    let src=fs.readFileSync(file,'utf8');
    src=once(src,"'worldgen-v1-06a2j-inherited'",JSON.stringify(version));
    if(stream==='causal')src=once(src,"if(opt.filename.endsWith('/foundation/index.js')){",
        "if(opt.filename.endsWith('/foundation/index.js')){\n"+
        "src=edit(src,'return generationVersion === generationVersions.causal','return generationVersion === generationVersions.causal || generationVersion === generationVersions.segmented');");
    src=once(src,"const input=JSON.parse(fs.readFileSync(prefix+'-capture.json'));",
        "const input={tectonic:{fractureMaskField:require(dir+'/'+seed+'-fracture.json')}};");
    src=once(src,"const ledger=JSON.parse(require('node:zlib').gunzipSync(fs.readFileSync(dir+'/i/'+seed+'.json.gz')));",
        "const ledger={rows:require(dir+'/'+seed+'-spans.json')};");
    src=once(src,"if(name==='prior')assert.equal(res.regional.signed,require('../segmented/'+seed+'-result.json').regional.signed);",
        "assert(Math.abs(v.mean-v.inventory)<1e-10 && v.residual<1e-10);");
    const worldFile=require.resolve('../segmented/world.cjs');
    let world=once(fs.readFileSync(worldFile,'utf8'),"admissionVersion:'geography-admission-v1'",
            "admissionVersion:'geography-admission-v2'");
    world=once(world,'/i/checks.json','/i/'+seed+'-checks.json');
    world=once(world,"const state=integrate(folder,i);",
        "const state=integrate(folder,i);require('node:child_process').execFileSync('python',["+
        JSON.stringify(path.join(__dirname,'fine.py'))+",folder,String(i)],{stdio:'inherit'});");
    const capture=fs.readFileSync(require.resolve('../inheritance/replay.cjs'),'utf8').split('const capture={')[1].split(String.fromCharCode(96)+',file);')[0];
    assert(capture.includes('capture.json'));
    const observe=fs.readFileSync(require.resolve('./observe.cjs'),'utf8');
    src=once(src,"require('./replay.cjs');",
        "const job=new (require('node:module'))("+JSON.stringify(worldFile)+",module);"+
        "job.filename="+JSON.stringify(worldFile)+";job._compile("+JSON.stringify(world+'\nconst capture={'+capture+observe)+",job.filename);");
    mod._compile(src,file);
}
