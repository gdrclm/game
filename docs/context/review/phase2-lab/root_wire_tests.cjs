'use strict';
// Substitution attacks on the independently reconstructed physical layers.
const fs=require('node:fs');
const {join,resolve,dirname}=require('node:path');
const assert=require('node:assert/strict');
const W=require('./root_wire.cjs');
const C=require('./carriers.cjs');
function tests(origin,second){
    assert.notEqual(fs.realpathSync(origin),fs.realpathSync(second));
    const a=resolve(origin,W.name);
    const ref=C.read(join(second,'world.json'));
    const {seed}=ref;
    const rejected=[];
    function fail(k,out,v,r,regexp){
        assert.throws(()=>W.open(out,a,seed,v,r),regexp);
        rejected.push(k);
    }
    fail('wrong version',origin,'worldgen-v1-c3',ref,/unsupported lab/);
    fail('no external receipt',origin,W.version,undefined,/missing independent/);
    fail('wrong root',origin,W.version,{...ref,seed:seed^1},/missing independent/);
    fail('wrong replay',origin,W.version,{...ref,sha256:ref.physical},/inexact world/);
    const work=fs.mkdtempSync(join(require('node:os').tmpdir(),'test-world-'));
    const file=seed+'-ground.json';
    try{
        for(const k of W.names(seed)){
            if(k===file)continue;
            const target=join(work,k);
            fs.mkdirSync(dirname(target),{recursive:true});
            fs.symlinkSync(resolve(origin,k),target);
        }
        fail('missing ground',work,W.version,ref,/ENOENT/);
        const raw=fs.readFileSync(join(origin,file));
        const other=Buffer.from(raw);
        other[0]^=1;
        fs.writeFileSync(join(work,file),other,{flag:'wx'});
        fail('one byte in ground',work,W.version,ref,/stale physical sources/);
        fs.writeFileSync(join(work,file),raw);
        assert.deepEqual(W.manifest(work,seed),W.manifest(second,seed));
    }finally{
        fs.rmSync(work,{force:true,recursive:true});
    }
    return {seed,physical:ref.physical,rejected,restored:true};
}
if(require.main===module)console.log(JSON.stringify(tests(...process.argv.slice(2)),null,1));
module.exports={tests};
