'use strict';

const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const { join } = require('node:path');

const useDefault = process.argv.includes('--default');
const version = useDefault ? [] : ['--generation-version', 'worldgen-v1-c3'];
const audit = spawnSync(process.execPath, [join(__dirname, 'worldgen-v1-foundation-audit.cjs'),
    ...version, '--causal', '359393571', '16908799', '3271942068'], {
    encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit']
});
assert.ifError(audit.error);
const result = JSON.parse(audit.stdout);
assert.equal(audit.status, 1);
assert.equal(result.checks.length, 34);
assert(result.seeds.every(row => row.pass));
const missingNaturalSource = result.checks.filter(row => !row.pass);
assert.deepEqual(missingNaturalSource.map(row => row.name), ['Recovery locality on seed 16908799']);
assert.match(missingNaturalSource[0].error, /Expected a generated local isolation zone on a continent/);
console.log(JSON.stringify(result, null, 2));
