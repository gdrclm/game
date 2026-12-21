'use strict';
// Standalone laboratory entry point. No HTML parsing, game instance or DOM.
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {compileFunction}=require('node:vm');
const {createHash}=require('node:crypto');
const assert=require('node:assert/strict');
const base=join(__dirname,'../../../../js/worldgen');
const manifest=require('./modules.json');
const hash=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex');
const version='worldgen-v1-06a2m-atlas-4';
function load() {
    // Private compatibility namespace for the existing pure registration scripts.
    const scope={Game:{systems:{}}};
    for(const file of manifest) {
        assert.match(file,/^(phase0|macro|phase2|foundation)\/[a-z0-9/-]+\.js$/);
        const filename=join(base,file);
        compileFunction(readFileSync(filename,'utf8'),['window'],{filename})(scope);
    }
    return scope.Game.systems;
}
function input(systems,seed,overrides={}) {
    if(!Number.isInteger(seed)||seed<0||seed>0xffffffff) throw new RangeError('uint32 root');
    const {worldgenPhase0:p,worldgenMacro:m}=systems;
    const b=p.createPhase0World(seed,overrides,p.causalStreams.version);
    const streams=b.worldSubSeedMap;
    assert.equal(b.streamVersion,'phase0-streams-v1');
    assert.equal(b.worldSeedProfile.worldSeed,seed);
    assert.equal(Object.keys(streams).length,14);
    assert.equal(new Set(Object.values(streams)).size,14);
    const macroSeed=streams.macroGeographySeed;
    const args={macroSeed,worldBounds:{width:256,height:128}};
    const plateSeedDistribution=m.generatePlateSeedDistribution(args);
    const motion=m.generatePlateMotionVectors({...args,plateSeedDistribution})
        .plateMotionVectors.map(({plateClass,...data})=>data);
    const W=m.referenceBasinWaterInventory(macroSeed,require('../earth/ledger.json').H);
    const wind=m.generatePrevailingWindField(args);
    assert.deepEqual(wind.sourceFieldIds,[]);
    const {xValues,yValues,magnitudeValues}=wind;
    return {version,seed,macroSeed,streams,axes:b.worldSeedProfile,profileHash:hash(b),streamHash:hash(streams),
        motion,W,wind:{xValues,yValues,magnitudeValues},windNamespace:wind.seedNamespace,windSeed:wind.seed};
}
if(require.main===module) {
    const s=process.argv[2];
    assert.match(s,/^(0|[1-9][0-9]*)$/);
    process.stdout.write(JSON.stringify(input(load(),Number(s))));
}
module.exports={load,input,hash,version};
