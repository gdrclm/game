'use strict';
// Load the repository's script list into a fresh Game namespace. Only this
// instance receives the lab types. The strict gates and registry are unmodified.
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict');
const {contract:{version},physical,regional,branches}=require('./observations.cjs');

const interpreters={
    pressure:[
        ['createClimateBurdenInterpreter','resolveClimateBands','climateBands','inferClimateSignals','climateBand',
            r=>({atmosphere:physical(r,'atmosphere'),dryness:physical(r,'dryness')})],
        ['createHydrologyStressGenerator','resolveRiverBasins','riverBasins','inferHydrologySignals','riverBasin',
            r=>physical(r,'hydrology')]],
    rhythm:[
        ['createSeasonalityInterpreter','resolveSeasonalityClimateBands','climateBands','inferSeasonalitySignals','climateBand',
            r=>physical(r,'rhythm')],
        ['createStormCadenceInterpreter','resolveStormClimateBands','climateBands','inferStormCadenceSignals','climateBand',
            r=>physical(r,'storms')]]
};

function owners(p){
    const visits={};
    const lab={version,down:p.down,local:(terminal,byOutlet)=>branches(p,terminal,byOutlet),
        project:()=>regional(p)};
    // Use the existing component traversal with physical classes and actual
    // faces. No wetness defaults, inherited bands, or legacy score averages.
    const kinds=p.z.map((z,i)=>(z>0?'land':'water')+p.temperatureK.map(t=>t[i]>=273.15?1:0).join(''));
    lab.indices=kinds;
    lab.neighbors=p.neighbors;

    function compileFunction(src,args,opt){
        const file=opt.filename.replace(/^js\/worldgen\//,'');
        function replace(anchor,value){
            assert.equal(src.split(anchor).length,2,file+' '+anchor);
            src=src.replace(anchor,()=>value);
        }
        function after(anchor,code){replace(anchor,anchor+'\n'+code);}
        function before(anchor,code){replace(anchor,code+'\n'+anchor);}
        function expose(code){
            const end=src.lastIndexOf('})();');
            assert(end>0);
            src=src.slice(0,end)+code+'\n'+src.slice(end);
        }
        if(file==='macro/climate-envelope-generator.js'){
            const start=src.indexOf('const visited = new Uint8Array(size);',src.indexOf('function materializeClimateZoneClassification('));
            const end=src.indexOf('const reliefRegionOverlap =',start);
            assert(start>0&&end>start);
            let traversal=src.slice(start,end);
            // Omit arithmetic on five unavailable game indices and the links
            // to legacy relief and sea IDs. Preserve the native flood fill.
            traversal=traversal.replace(/temperatureTotal \+= temperatureBiasByCell[^]*?const neighbors =/, 'const neighbors =')
                .replace(/const seaRegionId = seaRegionIdByCell.get\(neighborIndex\);[^]*?\n                    }/,'');
            assert(!traversal.includes('ByCell'));
            const code='if(input.schema===lab.version){\n'+
                'const classificationIndices=lab.indices,size=classificationIndices.length;\n'+
                'const getNeighborCellIndices=i=>lab.neighbors[i];\n'+traversal+
                'zoneComponents.push({kind:classificationIndex,cells:cellIndices}); } return zoneComponents; }';
            after('function materializeClimateZoneClassification(input = {}, baseFields = {}) {',code);
            expose('lab.classify=materializeClimateZoneClassification;');
        }else if(file==='macro/final-drainage.js'){
            replace('downstream[cell] = chooseDownstream(bed, width, cell);','downstream[cell] = lab.down[cell];');
        }else if(file==='macro/local-water.js'){
            before('const tributaries = new Uint8Array(size);',
                'if(drainage.schema===lab.version) return lab.local(terminal,branches);');
        }else if(file==='macro/marine-climate-source.js'){
            const test='FIELDS.some(id => climate?.[id]?.values?.length !== surface.values.length)';
            replace(test,'(climate.schema===lab.version ? climate.z.length!==surface.values.length : '+test+')');
            before('const mean = id => {','if(climate.schema===lab.version) return {cellRuns,wet};');
        }else if(file==='macro/regional-island-environment.js'){
            after('function buildRegionalIslandEnvironment(islands, surface, climateOutput, bounds, network) {',
                'if(climateOutput.schema===lab.version) return lab.project();');
        }else if(file==='phase2/binding/index.js'){
            expose('lab.bind=(bundle,type,issues)=>createRecordIndexEntry(bundle,getBindingDefinition(type),issues);');
        }else if(['phase2/pressure/index.js','phase2/rhythm/index.js'].includes(file)){
            for(const [factory,resolve,list,signal,record,fn] of interpreters[file.split('/')[1]]){
                const start=src.indexOf('function '+factory+'(');
                const anchor='const '+list+' = '+resolve+'(input);';
                const i=src.indexOf(anchor,start);
                assert(start>0&&i>start&&i<src.indexOf('\n    }',start));
                replace(src.slice(start,i+anchor.length),src.slice(start,i+anchor.length)+
                    '\nif(input.schema===lab.version)return '+list+'.map(r=>'+signal+'(r));');
                const declaration=src.split('\n').find(line=>line.includes('function '+signal+'('));
                assert(declaration?.endsWith('{'));
                after(declaration,'if('+record+'.schema===lab.version)return lab.'+signal+'('+record+');');
                visits[signal]=0;
                lab[signal]=r=>{visits[signal]++;return fn(r);};
            }
        }else return vm.compileFunction(src,args,opt);
        const run=vm.compileFunction(src,[...args,'lab'],opt);
        return (...values)=>run(...values,lab);
    }
    const loader=require.resolve('../../../../js/worldgen/foundation/node.cjs');
    const local={};
    vm.compileFunction(fs.readFileSync(loader,'utf8'),['require','module','__dirname'],{filename:loader})(
        name=>name==='node:vm'?{compileFunction}:require(name),local,path.dirname(loader));
    const {worldgenMacro:m,worldgenPhase2:e}=local.exports.loadWorldGen();
    return {m,e,lab,visits};
}
module.exports=owners;
