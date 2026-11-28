'use strict';

const assert = require('node:assert/strict');
const { compileFunction } = require('node:vm');
const { createHash } = require('node:crypto');
const { mkdirSync, readFileSync, writeFileSync } = require('node:fs');
const { loadWorldGen } = require('../js/worldgen/foundation/node.cjs');
const { join } = require('node:path');
const args = process.argv.slice(2);
const mapsIndex = args.indexOf('--maps');
const maps = mapsIndex >= 0 ? args.splice(mapsIndex, 2)[1] : undefined;
assert(args.length && args.every(value => /^\d+$/.test(value) && Number(value) <= 0xffffffff), 'Expected uint32 seeds');
if (mapsIndex >= 0) {
    assert(maps, 'Supply a directory after --maps');
    mkdirSync(maps, { recursive: true });
}
const systems = loadWorldGen();
const { worldgenMacro: macro, worldgenFoundation } = systems;
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');
const compile = (file, change) => {
    const source = readFileSync('js/worldgen/macro/' + file, 'utf8');
    const modified = change(source);
    assert.notEqual(modified, source);
    compileFunction(modified, ['window'])({ Game: { systems } });
};
const canonicalRelief = macro.generateReliefElevation;
compile('relief-elevation-generator.js', text => {
    const find = 'const resolvedSourceInputs = {\n            ...sourceInputs,\n            baseContinentalMassField\n        };';
    const from = text.indexOf('    function generateMacroElevationField(');
    const at = text.indexOf(find,from);
    assert(at >= from);
    text = text.slice(0,at) + text.slice(at).replace(find,
        find.replace('            baseContinentalMassField','            crustSupport: sourceInput.continentalCrust && macro.sampleContinentalCrust(sourceInput.continentalCrust),\n            baseContinentalMassField'));
    return text.replace('(1 - baseMass) * componentWeights.oceanicMassSuppression',
        '(1 - (sourceInputs.crustSupport?.[y * width + x] ?? baseMass)) * componentWeights.oceanicMassSuppression');
});
const materialRelief = macro.generateReliefElevation;
macro.generateReliefElevation = canonicalRelief;

const canonicalClimate = macro.generateClimateEnvelope;
compile('climate-envelope-generator.js', text => {
    const source = 'const adjustedLatitude = clampUnitInterval(normalizedLatitude + equatorOffset, normalizedLatitude);';
    const count = text.split(source).length - 1;
    assert.equal(count,1);
    return text.replace(source,
        'const adjustedLatitude = clampUnitInterval(normalizedLatitude + equatorOffset + (input.trialThermalLatitudeOffset || 0), normalizedLatitude);');
});
const latitudeClimate = macro.generateClimateEnvelope;
macro.generateClimateEnvelope = canonicalClimate;

const originalBuild = macro.buildMacroGeographyPackage;
const originalGenerate = macro.generateMacroGeographyEndToEnd;
let capture;
macro.buildMacroGeographyPackage = input => {
    const result = originalBuild(input);
    capture = { input, result };
    return result;
};
const read = (input, geography) => {
    const surface = input.marineCarving.outputs.fields.finalRelativeElevationField;
    const { width, height } = surface;
    return { width, height, bed: surface.values, substrate: [...macro.sampleContinentalCrust(geography.continentalCrust)],
        tectonicFields: hash(input.tectonicSkeleton.outputs.fields), land: geography.continentalCrust.bodies,
        area: surface.values.filter(value => value > 0).length, archipelago: geography.archipelagoRegions.length,
        mountains: geography.mountainSystems.length, coast: hash(surface), contact: geography.plateContactProvenance.model,
        islandSummary: geography.regionalArchipelago?.summary,
        islandFragments: geography.regionalArchipelago?.islandRecords.filter(row =>
            ['fault_fragment', 'erosional_fragment'].includes(row.physicalOrigin.mechanism))
            .map(({ islandId, areaCells, physicalOrigin }) => ({ islandId, areaCells, mechanism: physicalOrigin.mechanism })) };
};
function run(seed) {
    capture = null;
    let outcome = 'export';
    let failure;
    try {
        worldgenFoundation.runWorldGenFoundation(seed);
    } catch (error) {
        if (!capture) throw error;
        outcome = error.message;
        failure = { phase: error.phase, validation: Object.values(error.evidence?.phase2Report || {})
            .flatMap(section => section?.checks || []).filter(check => check.status !== 'pass')
            .map(({checkId, status, details}) => ({checkId, status, details: details.slice(0,5)})) };
    }
    return { ...capture, outcome, ...(failure && { failure }) };
}
const islandArea = region => region.islandRecords.reduce((sum,row) => sum + row.areaCells,0);
const collectBodyCells = rows => new Set(rows.flatMap(row => row.landRuns.flatMap(([start,length]) =>
    Array.from({length},(_,i) => start + i))));
function regional(baseline) {
    const { input } = baseline;
    const original = input.regionalArchipelago;
    const a = original.regionalGeography;
    const inheritedBed = hash(original.surface.inherited);
    const fields = input.climateEnvelope.outputs.fields;
    const shape = data => {
        assert.equal(hash(data.surface.inherited), inheritedBed);
        const region = data.regionalGeography;
        const before = collectBodyCells(a.islandRecords), after = collectBodyCells(region.islandRecords);
        const cut = region.continuityEvidence;
        return { bodies: region.islandRecords.length, areaCells: islandArea(region),
            areaLostCells: [...before].filter(cell => !after.has(cell)).length,
            areaGainedCells: [...after].filter(cell => !before.has(cell)).length,
            coastlineLength: region.islandRecords.reduce((n,row)=>n+row.shoreLengthMacroCellUnits,0),
            support: region.summary.areaSensitivity, grid: region.grid, continuity: cut,
            originCounts: region.summary.originCounts,
            bedHash: hash(data.surface.signed), tectonicInputs: hash(input.tectonicSkeleton.outputs.fields),
            elevation: [...data.surface.signed],
            footprints: region.islandRecords.map(({islandId, landRuns})=>({islandId,landRuns})) };
    };
    const changedWeather = latitudeClimate({ ...input, trialThermalLatitudeOffset: 0.18 });
    const weather = changedWeather.outputs.fields;
    const textures = { ...input.climateEnvelope,
        outputs: { ...input.climateEnvelope.outputs,fields:{ ...fields,stormCorridorField:weather.stormCorridorField } } };
    const field = input.tectonicSkeleton.outputs.fields.fractureMaskField;
    const noFault = { ...input.tectonicSkeleton,
        outputs:{...input.tectonicSkeleton.outputs,fields:{...input.tectonicSkeleton.outputs.fields,
            fractureMaskField:{...field,values:field.values.map(()=>0)}}} };
    const marine = input.marineCarving;
    const uplift = marine.outputs.fields.offshoreHotspotUpliftField;
    const withoutVents = { ...marine, outputs: { ...marine.outputs, fields: { ...marine.outputs.fields,
        offshoreHotspotUpliftField: { ...uplift,values: uplift.values.map(()=>0) } } } };
    const trials = {
        baseline:shape(original),
        latitudeStormOnly:shape(macro.buildRegionalArchipelago({ ...input,climateEnvelope:textures })),
        faultOnly:shape(macro.buildRegionalArchipelago({ ...input,tectonicSkeleton:noFault })),
        volcanicFeedOnly:shape(macro.buildRegionalArchipelago({ ...input,marineCarving:withoutVents }))
    };
    const meanAbs = (a,b) => a.reduce((s,v,i)=>s+Math.abs(v-b[i]),0)/a.length;
    const oldStorm = fields.stormCorridorField;
    const oldLatitude = fields.latitudeBandBaselineField;
    assert(oldLatitude.values.some((value,i)=>value !== weather.latitudeBandBaselineField.values[i]));
    const shoreline = levelsAtFixedBed(baseline);
    return { ...trials, shoreline,
        climateSource: { thermalLatitudeOffset: 0.18,
            fixedWind: hash(fields.prevailingWindField) === hash(weather.prevailingWindField),
            thermalLatitudeMeanAbsChange:meanAbs(oldLatitude.values,weather.latitudeBandBaselineField.values),
            stormFieldMeanAbsChange:meanAbs(oldStorm.values,weather.stormCorridorField.values),
            regionalInheritedBed: inheritedBed } };
}
function levelsAtFixedBed(baseline) {
    const { input } = baseline;
    const field = input.marineCarving.outputs.fields.finalRelativeElevationField;
    // Withdraw a model water-level increment while keeping the measured bed.
    // These are topological tests, not epochs or alternative exported maps.
    return [0,-0.01,0.01].map(level => {
        const mask = field.values.map(v => Number(v > level));
        const rows = macro.collectLandWaterComponents(mask,field.width,field.height,1);
        return { level, land:mask.reduce((sum,v)=>sum+v,0),
            large:rows.map(r=>r.cellCount).filter(count=>count>=819).sort((a,b)=>b-a),
            enclosed:rows.filter(r=>!r.touchesBorder && r.cellCount>=7).length };
    });
}
for (const seed of args.map(Number)) {
    macro.generateReliefElevation = canonicalRelief;
    macro.generateMacroGeographyEndToEnd = originalGenerate;
    const before = run(seed);
    const evidence = { seed, before:{ ...read(before.input,before.result),outcome:before.outcome, failure:before.failure } };
    if ([0,42,137,2026,16908799,1122193213,2546155002,3418526133,3479992453,4144686569].includes(seed)) {
        const fixedTectonics = before.input.tectonicSkeleton;
        macro.generateMacroGeographyEndToEnd = input => originalGenerate({ ...input,tectonicSkeleton:fixedTectonics });
        macro.generateReliefElevation = materialRelief;
        const after = run(seed);
        evidence.substrateTrial = {...read(after.input,after.result),outcome:after.outcome, failure:after.failure };
        assert.equal(evidence.before.tectonicFields,evidence.substrateTrial.tectonicFields);
        assert.equal(hash(evidence.before.substrate),hash(evidence.substrateTrial.substrate));
    }
    if ([137,2026,2546155002].includes(seed)) evidence.regional = regional(before);
    if (maps) writeFileSync(join(maps, 'trial-' + seed + '.json'), JSON.stringify(evidence));
    console.log(JSON.stringify(evidence, (key, value) =>
        ['bed', 'elevation', 'substrate', 'footprints'].includes(key) ? undefined : value));
}
