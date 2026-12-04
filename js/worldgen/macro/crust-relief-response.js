(() => {
    const macro = window.Game.systems.worldgenMacro;
    const MODEL = 'material_dependent_bed_relaxation_v1';
    const STENCIL_WIDTHS = [3, 2, 1];
    const KERNEL_WEIGHT = 81;
    // Use the outer axial tap of the existing 5×5 pass to bound the
    // material-sensitive correction to the retained raw surface.
    const OUTER_AXIAL_SHARE = 3 / KERNEL_WEIGHT;

    function applyCrustReliefResponse(inheritedBlend, deformed, crust, retainedRawShare) {
        const { width, height } = crust;
        const size = width * height;
        if (inheritedBlend.length !== size || deformed.length !== size) throw new Error('Crust response grid mismatch.');
        const affinity = macro.sampleContinentalCrust(crust);
        const result = inheritedBlend.slice();
        for (let y = 0; y < height; y += 1) {
            for (let x = 0; x < width; x += 1) {
                const a = y * width + x;
                // Visit each unoriented pair once. The other column receives
                // the opposite displacement, and the map edge has no flux.
                for (let dy = 0; dy <= 2; dy += 1) {
                    for (let dx = dy ? -2 : 1; dx <= 2; dx += 1) {
                        if (x + dx < 0 || x + dx >= width || y + dy >= height) continue;
                        const b = (y + dy) * width + x + dx;
                        const weight = STENCIL_WIDTHS[Math.abs(dx)] * STENCIL_WIDTHS[dy] / KERNEL_WEIGHT;
                        const contrast = (1 - affinity[a] - affinity[b]) / 2;
                        const delta = OUTER_AXIAL_SHARE * retainedRawShare * weight * contrast * (deformed[b] - deformed[a]);
                        result[a] += delta;
                        result[b] -= delta;
                    }
                }
            }
        }
        if (result.some(value => !Number.isFinite(value) || value < 0 || value > 1)) {
            throw new Error('Material relaxation left the normalized bed domain.');
        }
        return result;
    }

    function fingerprint(samples) {
        const bytes = new DataView(new ArrayBuffer(Float64Array.BYTES_PER_ELEMENT));
        let digest = 2166136261;
        for (const value of samples) {
            bytes.setFloat64(0, value, true);
            for (let i = 0; i < bytes.byteLength; i += 1) digest = Math.imul(digest ^ bytes.getUint8(i), 16777619) >>> 0;
        }
        return digest;
    }

    function describeCrustReliefResponse(crust, relief, preMarine, macroSeed) {
        const composite = relief?.macroElevationField;
        const seaLevel = relief?.seaLevelAppliedElevationField;
        const initial = composite?.initialSubmarineElevationValues;
        const trace = seaLevel?.crustReliefTrace;
        if (!crust || !trace) return undefined;
        const { inheritedBlend, deformed, responded } = trace;
        const retainedRawShare = seaLevel.seaLevelModel.componentWeights.rawBlend;
        const expectedSeed = macro.deriveMacroSubSeed(macroSeed, 'macro.reliefElevation.macroElevationComposite');
        if (!Array.isArray(initial) || initial.length !== crust.width * crust.height || composite.seed !== expectedSeed
            || initial.some((value, index) => value !== macro.sampleInitialSubmarineBed(expectedSeed,
                index % crust.width, Math.floor(index / crust.width), crust))) {
            throw new Error('Invalid initial submarine bed source.');
        }
        const rebuilt = applyCrustReliefResponse(inheritedBlend, deformed, crust, retainedRawShare);
        if (responded.length !== rebuilt.length || rebuilt.some((value, i) => value !== responded[i])) {
            throw new Error('The pre-water bed does not match the authoritative material response.');
        }
        if (preMarine?.values?.length !== rebuilt.length || rebuilt.some((value, i) => {
            const signed = seaLevel.relativeElevationValues[i];
            const volcanicRise = seaLevel.hotspotUpliftValues?.[i] ?? 0;
            // The exported datum, signed height, and volcanic rise are each
            // rounded to the existing one-millionth elevation resolution.
            return signed !== preMarine.values[i]
                || Math.abs(value + volcanicRise - seaLevel.seaLevelModel.seaLevelThreshold - signed) > 1.51e-6;
        })) throw new Error('The marine surface does not inherit the material-resolved bed.');
        let maxDisplacement = 0;
        for (const [cell, value] of responded.entries()) {
            maxDisplacement = Math.max(maxDisplacement, Math.abs(value - inheritedBlend[cell]));
        }
        return {
            version: 1, model: MODEL, inheritedBedSeed: composite.seed,
            initialBedFingerprint: fingerprint(initial), deformedBedFingerprint: fingerprint(deformed),
            preWaterBedFingerprint: fingerprint(responded), maxDisplacement
        };
    }

    function validateCrustReliefResponse(response, macroSeed) {
        const uint32 = value => Number.isInteger(value) && value >= 0 && value <= 0xffffffff;
        return response?.version === 1 && response.model === MODEL
            && response.inheritedBedSeed === macro.deriveMacroSubSeed(macroSeed, 'macro.reliefElevation.macroElevationComposite')
            && ['initialBedFingerprint', 'deformedBedFingerprint', 'preWaterBedFingerprint'].every(key => uint32(response[key]))
            && Number.isFinite(response.maxDisplacement) && response.maxDisplacement >= 0
            && response.maxDisplacement <= OUTER_AXIAL_SHARE / 2;
    }

    Object.assign(macro, { applyCrustReliefResponse, describeCrustReliefResponse, validateCrustReliefResponse });
})();
