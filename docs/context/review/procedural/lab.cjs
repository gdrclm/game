'use strict';
// Bind the K experiment in this process only. Fail if an upstream adapter changes.
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const assert = require('node:assert/strict');
const file = require.resolve('../provinces/lab.cjs');
const job = new Module(file,module);
job.filename = file;
job.paths = Module._nodeModulePaths(path.dirname(file));
let code = fs.readFileSync(file,'utf8');
function bind(old, value) {
    assert.equal(code.split(old).length,2,old);
    code = code.replace(old,()=>value);
}
bind("['pairs','null','J'].includes(kind)", "['slip','base'].includes(kind)&&stream==='causal'");
bind('worldgen-v1-06a2k-', 'worldgen-v1-06a2l-');
bind("if(kind!=='J'){", "if(kind==='slip'){");
bind("+'-J/'", "+'-base/'");
bind("['stock','kinematics','q']", "['stock','kinematics']");
bind("path.join(__dirname,'fine.py')",JSON.stringify(path.join(__dirname,'fine.py')));
bind("require.resolve('./observe.cjs')",JSON.stringify(require.resolve('./observe.cjs')));
bind("const state=integrate(folder,i);require", "require("+"'../procedural/axis.cjs'"+")(hook,i);const state=integrate(folder,i);require");
job._compile(code,file);
