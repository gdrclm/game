'use strict';
// Direct owner probes, deliberately separate from experimental score inference.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../../../../js/worldgen');
const window={Game:{systems:require(root+'/foundation/node.cjs').loadWorldGen()}};
function expose(rel,signal){
    const file=root+'/'+rel+'.js';
    const src=fs.readFileSync(file,'utf8');
    assert(src.endsWith('})();\n')||src.endsWith('})();'));
    const code=src.replace(/\}\)\(\);\s*$/,'window.probe='+signal+';})();');
    vm.compileFunction(code,['window'],{filename:file})(window);
    return window.probe;
}
const cost=expose('macro/connectivity-graph-builder','computeHybridEdgeRouteCost');
function paired(mode,km){
    const marine=mode==='navigable_sea_lane';
    const edge={edgeType:mode,fromNodeId:'a',toNodeId:'b',landGraphEdge:!marine,seaGraphEdge:marine,
        distanceRatio:km/(124.76350576307894*Math.hypot(256,128)),coarseConnectivityStrength:.5};
    const run=inputs=>cost(edge,new Map([['a',inputs],['b',inputs]])).coarseRouteCost;
    const base=run({}),storm=run({stormExposure:1}),heat=run({climateStress:1});
    assert.equal(base,run({}));
    assert(storm>base&&heat>base);
    return {base,storm,heat};
}
const land=paired('interregional_link',1000);
const sea=paired('navigable_sea_lane',1000);
assert(sea.storm-sea.base>land.storm-land.base);
assert(sea.heat-sea.base<land.heat-land.base);
console.log(JSON.stringify({fixture:'contract endpoints only, pressure extremes',land,sea},null,1));
