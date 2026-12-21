'use strict';
// A separate copy of the exact owning closure for observations. Do not edit
// thresholds, published code, or a running game's registry to call private methods.
const { readFileSync }=require('node:fs');
const { compileFunction }=require('node:vm');
const { resolve }=require('node:path');
const assert=require('node:assert/strict');
const {load}=require('./core.cjs');
const files=new Set(require('./modules.json'));
function session() {
    const systems=load();
    function owner(file,names) {
        assert(files.has(file));
        assert.match(names,/^[A-Za-z0-9_,]+$/);
        const filename=resolve(__dirname,'../../../../js/worldgen',file);
        const text=readFileSync(filename,'utf8');
        const end=/\}\)\(\);\s*$/;
        assert.match(text,end);
        const src=text.replace(end,'window.inspection={'+names+'};})();');
        const scope={Game:{systems}};
        compileFunction(src,['window'],{filename})(scope);
        return scope.inspection;
    }
    return {systems,owner};
}
module.exports={session};
