'use strict';
// Append a read-only observer after the complete I runner and its assertions.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const file=require.resolve('../segmented/world.cjs');
const Module=require('node:module');
const mod=new Module(file,module);
mod.filename=file;
mod.paths=Module._nodeModulePaths(path.dirname(file));
mod._compile(fs.readFileSync(file,'utf8')+`
const capture={
    g,ad,regionalGrid:surface.grid,open:Array.from(surface.coastalBoundary),
    fields:context.marineCarving.outputs.fields,
    finalDrainage:context.finalDrainage,
    rivers:context.riverSystem.outputs.fields,
    plates:context.tectonicSkeleton.outputs.intermediateOutputs.plateSeedDistribution.plateSeeds,
    tectonic:context.tectonicSkeleton.outputs.fields,
    physical:context.physicalCoastalTopology,
    graph:context.connectivityGraph.outputs.intermediateOutputs.coastalAccessTopology,
    inherited:Array.from(surface.inherited),beforeWave:Array.from(surface.beforeWave),
    mechanisms:Array.from(surface.mechanisms),vent:Array.from(surface.ventByCell),
    links:context.chokepoints.outputs.intermediateOutputs.chokepointRecords.recordLinks
};
fs.writeFileSync(folder+'/j/'+seed+'-capture.json',JSON.stringify(capture));
`,file);
const seed=require('../local-material/registry.json')[Number(process.argv[3])].seed;
if(process.argv[4]!=='variant')for(const suffix of ['-result.json','-islands.json','.json.gz']){
    assert(fs.readFileSync(path.join(process.argv[2],'i',seed+suffix))
        .equals(fs.readFileSync(path.join(path.dirname(file),seed+suffix))),seed+suffix);
}
console.log(process.argv[4]==='variant'?'J completed':'I matched',seed);
