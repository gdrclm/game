'use strict';
// A single measured source is read by every domain call, including validator replay.
// Bind the observation to the checked spherical projection before compiling the registry.
const assert=require('node:assert/strict');
const C=require('./carriers.cjs');
const S=require('./recovery_source.cjs');
const tree=require('./profile_copy.cjs');
const all=Object.freeze({hydrology:true,rain:true,refuge:true});
function changed(text,find,replace){
    assert.equal(text.split(find).length,2,'changed private owner '+find.slice(0,55));
    return text.replace(find,replace);
}

function patch(bound,projection,options=all){
    const {x,g}=bound;
    const {table,reference,hydrology,proof}=structuredClone(projection);
    const {pressureSeed,rhythmSeed}=x.c.v.w.streams;
    assert.equal(proof.geometry,C.hash(g));
    assert.equal(proof.exposure,C.hash(table));
    assert.equal(proof.streams,C.hash(x.c.v.w.streams));
    assert.equal(reference,C.p.measureReplenishmentReference(table));
    assert.equal(proof.reference,reference);
    const expected=x.p.createPhase2InputBundle({macroGeographyPackage:g});
    const signature=C.hash(expected);
    const used={water:0,hydrology:0};
    const coverage=options.refuge?{...expected.rootSupport.environmentalCoverage,
        reliefRefuges:{method:'sphere_incoming_face_final_relief',regions:table}}:expected.rootSupport.environmentalCoverage;
    function check(input){
        const {inputBundle,phase2InputBundle}=input;
        assert.equal(C.hash(inputBundle),signature,'different physical input');
        if(phase2InputBundle&&inputBundle!==phase2InputBundle)assert.equal(C.hash(phase2InputBundle),signature);
    }
    const api=Object.freeze({
        get(input,seed){
            check(input);
            assert.equal(seed,rhythmSeed);
            used.water++;
            return {coverage,...(options.rain&&{reliefWater:table,replenishmentReference:reference})};
        },
        hydrology(input,seed){
            check(input);
            assert.equal(seed,pressureSeed);
            used.hydrology++;
            return hydrology;
        },
        describe:S.describe
    });
    function apply(file,source){
        if(file==='phase2/rhythm/index.js'){
            const block=['coverage: phase2.getEnvironmentalCoverage(input),',
                'reliefWater: phase2.getReliefWaterAccess(input),',
                'replenishmentReference: (input.phase2InputBundle || input.inputBundle)?.rootSupport?.replenishmentReference,'
            ].join('\n                    ');
            const text=changed(source,block,'...measuredSupply.get(input, deterministicSeed),');
            return changed(text,'phase2.describeReliefRecoveryWater(context.reliefWater?.[reliefRegionId])',
                'measuredSupply.describe(context.reliefWater?.[reliefRegionId])');
        }
        if(file==='phase2/pressure/index.js'&&options.hydrology){
            const pos=source.indexOf('return createHydrologyStressGeneratorOutputSkeleton({');
            const left=source.indexOf('domain: {',pos);
            const right=source.indexOf('metadata: {',left);
            assert(pos>0&&left>pos&&right>left);
            assert.equal(source.slice(left,right).split('buildHydrologyPressureField(').length,5);
            return source.slice(0,left)+'domain: measuredSupply.hydrology(input, generatorSeed),\n                    '+source.slice(right);
        }
        return source;
    }
    return {name:'measuredSupply',api,apply,used,signature};
}
function install(bound,projection,options=all,more=[]){
    const owner=patch(bound,projection,options);
    const x=tree.system(bound.x,[owner,...more]);
    return {...bound,x,owner};
}
module.exports={patch,install,all,changed};
