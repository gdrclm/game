'use strict';
const assert = require('node:assert/strict');
const { historical, experiment, hash, get, cases } = require('./derivation.cjs');

// Observe the actual C3 invocation, including the fields before package assembly.
// Restore every hook, even on a rejected world. Do not retain or export a lab world.
function measure(sys, id, edit, replay) {
    const m = sys.worldgenMacro, f = sys.worldgenFoundation;
    const args = cases[id];
    const frozen = get(sys, ...args);
    const { phase0Bundle: b, phase1SafeSummaryBundle: s } = frozen.outputs;
    const handoff = structuredClone(s.phase1Input);
    if (edit) edit(handoff);
    const macroSeedProfile = m.intakeMasterConstraints(handoff);
    const macroSeed = macroSeedProfile.macroSeed;
    const phase1Constraints = m.normalizePhase1SeedConstraints(macroSeedProfile);
    const generationVersion = f.generationVersions.independent;
    assert.equal(generationVersion, 'worldgen-v1-c3');
    const row = { macroSeed, phase0: hash(b), input: hash(handoff), constraints: hash(phase1Constraints) };
    const roots = {};
    function observe(name, capture) {
        roots[name] = m[name];
        m[name] = (...a) => {
            const result = roots[name](...a);
            capture(result, ...a);
            return result;
        };
    }
    observe('referenceBasinWaterInventory', (w, k) => {
        assert.equal(k, macroSeed);
        assert.equal(w.referenceDepth, .2);
        row.water = w;
    });
    observe('buildMacroGeographyPackage', (_, context) => {
        const q = context.tectonicSkeleton.outputs;
        const plates = q.intermediateOutputs.plateSeedDistribution.plateSeeds;
        row.centres = plates.map(p => [p.seedPoint.x, p.seedPoint.y]);
        row.plates = hash(plates);
        row.fracture = hash(q.fields.fractureMaskField.values);
        row.signed = hash(context.marineCarving.outputs.fields.finalRelativeElevationField.values);
    });
    observe('generateMacroGeographyEndToEnd', output => {
        const g = output.macroGeographyPackage;
        assert.equal(g.macroSeed, macroSeed);
        row.regional = g.regionalArchipelago ? hash(g.regionalArchipelago.elevationRaster) : null;
        row.package = hash(g);
        row.handoff = hash(output.macroGeographyHandoffPackage);
        row.report = { valid: g.validationReport.isValid, reasons: g.validationReport.failReasons };
    });
    try {
        if (!replay) {
            m.generateMacroGeographyEndToEnd({ macroSeed, macroSeedProfile, phase1Constraints,
                useObservedPlateContacts: true, independentSeaLevel: true,
                includeDebugArtifacts: false, attachDebugToPackage: false });
        } else {
            assert.equal(args.length, 1);
            assert(!edit);
            try {
                const { admission, ...world } = f.runWorldGenFoundation(args[0],
                    { generationVersion, includeAdmission: true, admissionVersion: 'geography-admission-v1' });
                assert.deepEqual(world.phase0, frozen);
                assert.equal(world.generationVersion, generationVersion);
                assert.equal(hash(world.phase1.macroGeographyPackage), row.package);
                row.strict = { exported: true, world: hash(world), phase2: hash(world.phase2),
                    historicalAdmission: hash(admission) };
            } catch (e) {
                if (e.name !== 'FoundationGenerationError' || !['geographic','retryable_gameplay'].includes(e.kind)) throw e;
                row.strict = { exported: false, phase: e.phase, kind: e.kind, message: e.message, decision: e.evidence.decision };
            }
        }
    } finally {
        Object.assign(m, roots);
    }
    for (const k of ['water','centres','plates','fracture','signed','package','handoff','report']) assert(row[k], k);
    assert.equal(row.centres.length, 8);
    assert.deepEqual(frozen, get(sys, ...args));
    return row;
}
module.exports = { measure };
