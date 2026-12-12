'use strict';
// Diagnostic inputs are read after assembly. No shape statistic enters generation.
const assert = require('node:assert/strict');
const { deflateSync } = require('node:zlib');
const { createHash } = require('node:crypto');
const hash = data => createHash('sha256').update(JSON.stringify(data)).digest('hex');

function intervene(macro, mode) {
    if (!mode) return;
    assert(['span','finiteAxis'].includes(mode));
    const owner = macro.finiteContact;
    macro.finiteContact = {
        ...owner,
        // Move only the carrier. Restore the C3 nearest-point response.
        ...mode === 'span' && { finiteContactWeight(a,b,x,y,radius,power) {
            const dx=b.x-a.x, dy=b.y-a.y;
            const t=Math.max(0,Math.min(1,((x-a.x)*dx+(y-a.y)*dy)/(dx*dx+dy*dy)));
            return Math.max(0,1-Math.hypot(x-a.x-t*dx,y-a.y-t*dy)/radius)**power;
        } },
        // Change only the kernel. Keep the centreline, motion and potentials.
        ...mode === 'finiteAxis' && { projectContact(row) {
            return row.plateIds.map(id => row.seedPoints[id]);
        } }
    };
}

function observe(input, macro, maps) {
    const { fields, intermediateOutputs: k } = input.tectonicSkeleton.outputs;
    const r = input.reliefElevation.outputs.fields;
    const sea = r.seaLevelAppliedElevationField;
    const { inheritedBlend, responded, deformed } = sea.crustReliefTrace;
    const signed = input.marineCarving.outputs.fields.finalRelativeElevationField.values;
    const { plateSeeds } = k.plateSeedDistribution;
    const boundaries = k.plateBoundaryClassification.boundaryClassifications;
    const sources = boundaries.map(({loadSpan,...row})=>row);
    const lines = fields.ridgeDirectionField.ridgeLines;
    const normalErrors = lines.map(l => {
        const dx = l.endPoint.x-l.startPoint.x, dy = l.endPoint.y-l.startPoint.y;
        const {x,y} = l.orientationVector;
        return Math.abs(dx*y-dy*x)/(Math.hypot(x,y)*Math.hypot(dx,dy));
    });
    const data = {
        initial:r.macroElevationField.initialSubmarineElevationValues,
        uplift:fields.upliftField.values, subsidence:fields.subsidenceField.values,
        fracture:fields.fractureMaskField.values, pressure:fields.platePressureField.values,
        mass:r.baseContinentalMassField.values, composite:r.macroElevationField.values,
        deformed, inheritedBlend, responded, volcanic:sea.hotspotUpliftValues,
        preMarine:sea.relativeElevationValues, signed
    };
    const sourceHashes = { contacts:hash(sources), motion:hash(k.plateMotionVectors),
        plates:hash(plateSeeds), material:hash(input.continentalCrust.sources),
        climate:hash(input.climateEnvelope.outputs.fields) };
    for (const [name,values] of Object.entries(data)) {
        assert(values?.length===signed.length && values.every(Number.isFinite), name);
        sourceHashes[name]=hash(values);
    }
    const pack = values => deflateSync(Buffer.from(values.map(z=>Number(z>0)))).toString('base64');
    return {
        record:{sourceHashes, axes:normalErrors, pairs:boundaries.length, mask:pack(signed), before:pack(data.preMarine),
            materialMax:Math.max(...responded.map((z,i)=>Math.abs(z-inheritedBlend[i]))),
            abrasionCells:signed.filter((z,i)=>z!==sea.relativeElevationValues[i]).length},
        ...(maps && { fields:{...data, plateSeeds, motion:k.plateMotionVectors.plateMotionVectors,
            crust:Array.from(macro.sampleContinentalCrust(input.continentalCrust)),
            boundaries, lines, radius:fields.upliftField.influenceModel.influenceRadius} })
    };
}
module.exports={intervene,observe};
