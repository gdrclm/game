'use strict';
// Recover the full wire checkpoint, not a reconstruction from summary fields.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {worldgenFoundation:f} = require('../../../../js/worldgen/foundation/node.cjs').loadWorldGen();
const prior = require('../streams-adoption/selection.json').full;
const control = new AbortController();
f.selectWorld(42,{generationVersion:f.generationVersions.causal,signal:control.signal,
    onAttempt(_,cursor) { if(cursor===5) control.abort(); }
}).then(result=>{
    const json = JSON.stringify(result);
    assert.equal(createHash('sha256').update(json).digest('hex'),prior.hash);
    process.stdout.write(json);
}).catch(error=>{console.error(error);process.exitCode=1;});
