(() => {
    const systems = window.Game.systems;
    const { worldgenPhase0: phase0, worldgenMacro: phase1, worldgenPhase2: phase2 } = systems;
    const generationVersions = Object.freeze({
        legacy: 'worldgen-v1-legacy',
        independent: 'worldgen-v1-c3',
        causal: 'worldgen-v1-causal-streams',
        mainlandExperiment: 'worldgen-v1-06a-finite-contact',
        transmissionExperiment: 'worldgen-v1-06a2-ridge-load'
    });
    const retry = systems.worldgenRetry;
    const defaultGenerationVersion = generationVersions.independent;

    function streamIdentity(generationVersion) {
        return generationVersion === generationVersions.causal
            ? { streamVersion: phase0.causalStreams.version } : {};
    }

    class FoundationGenerationError extends Error {
        constructor(phase, message, { cause, evidence, generationVersion, kind } = {}) {
            super(`[worldgen/foundation] ${phase}: ${message}`, { cause });
            this.name = 'FoundationGenerationError';
            this.phase = phase;
            this.kind = kind;
            this.evidence = evidence;
            this.generationVersion = generationVersion;
            Object.assign(this, streamIdentity(generationVersion));
        }
    }

    function runWorldGenFoundation(input, {
        generationVersion = defaultGenerationVersion,
        includeDebugArtifacts = false,
        includeCausalDiagnostics = false,
        admissionVersion = systems.worldgenAdmission.version,
        includeAdmission = false
    } = {}) {
        systems.worldgenAdmission.assertVersion(admissionVersion);
        if (!Object.values(generationVersions).includes(generationVersion)) {
            throw new RangeError('Unsupported WorldGen foundation generation version.');
        }
        let currentPhase = 'phase0';
        let evidence;
        let kind = 'execution';
        try {
            const { streamVersion } = streamIdentity(generationVersion);
            const frozen = phase0.createPhase0OrchestrationAdapter(streamVersion).run(input);
            const { phase0Bundle, phase1SafeSummaryBundle } = frozen.outputs;
            if (frozen.streamVersion !== streamVersion || phase1SafeSummaryBundle.streamVersion !== streamVersion
                || phase0Bundle.streamVersion !== streamVersion) throw new Error('Inconsistent freeze A stream version.');
            const { macroGeographySeed, pressureSeed, rhythmSeed } = phase0Bundle.worldSubSeedMap;
            if (phase0Bundle.validationReport.isValid !== true) throw new Error('Invalid Phase 0 export.');

            currentPhase = 'phase1';
            const macroSeedProfile = phase1.intakeMasterConstraints(phase1SafeSummaryBundle);
            const transmit = generationVersion === generationVersions.transmissionExperiment;
            const finite = transmit || generationVersion === generationVersions.mainlandExperiment;
            const geography = phase1.generateMacroGeographyEndToEnd({
                macroSeed: macroGeographySeed,
                macroSeedProfile,
                phase1Constraints: phase1.normalizePhase1SeedConstraints(macroSeedProfile),
                ...(finite && { finiteContact: true }),
                ...(transmit && { transmitRidgeLoad: true }),
                ...(generationVersion !== generationVersions.legacy && {
                    useObservedPlateContacts: true, independentSeaLevel: true
                }),
                ...(includeAdmission && { measureAdmission: input => systems.worldgenAdmission.measureAdmission(input, admissionVersion),
                    measureRejection: retry.measureRejection }),
                includeDebugArtifacts,
                attachDebugToPackage: false,
                includeCausalDiagnostics
            });
            const { macroGeographyPackage, macroGeographyHandoffPackage, geographyAdmission,
                causalDiagnostics, endToEndDebugExport } = geography;
            evidence = Object.freeze({
                phase1Report: macroGeographyPackage.validationReport,
                geographyAdmission,
                ...(includeAdmission && { admission: geography.admission }),
                ...(includeDebugArtifacts && { physicalWorldDebugBundle: endToEndDebugExport }),
                ...(includeCausalDiagnostics && { maritime: causalDiagnostics })
            });
            kind = 'integrity';
            const comparison = macroGeographyPackage.plateContactProvenance?.comparison;
            if (comparison?.deformation !== (finite ? phase1.finiteContact.model : undefined)
                || comparison?.ridgeLoad !== (transmit ? phase1.ridgeLoadModel : undefined)) {
                throw new Error('Surface deformation model does not match the requested generator.');
            }
            if (includeAdmission && (geography.admission?.version !== admissionVersion
                || !systems.worldgenAdmission.consistent(geography.admission))) throw new Error('Missing admission measurement.');
            function classifyPhase1Failure() {
                const decision = retry.classifyPhase1(geography, macroGeographySeed, hasRegionalSources);
                evidence = Object.freeze({ ...evidence, decision });
                kind = decision.status;
            }
            try {
                phase1.assertMacroGeographyPackage(macroGeographyPackage, { requireSemanticCompleteness: true });
            } catch (error) {
                if (includeAdmission && error.code === 'MACRO_GEOGRAPHY_PACKAGE_INVALID'
                    && error.validationResult?.isValid === false
                    && JSON.stringify(error.validationResult) === JSON.stringify(
                        phase1.validateMacroGeographyPackage(macroGeographyPackage, { requireSemanticCompleteness: true }))) {
                    classifyPhase1Failure();
                }
                throw error;
            }
            if (!geographyAdmission?.measuredMaritimeChokepointIds?.length) {
                if (includeAdmission) classifyPhase1Failure();
                throw new Error('No measured maritime chokepoint supported by an existing water lane.');
            }
            if (![1, 2].includes(macroGeographyPackage.marineGeometryVersion) || !Array.isArray(macroGeographyPackage.marineRouteSurvey?.weatherByRoute)) {
                throw new Error('New Phase 1 export lacks verified marine route geometry.');
            }
            if (!macroGeographyPackage.plateContactProvenance) throw new Error('New Phase 1 export lacks plate contact provenance.');
            if (!macroGeographyPackage.continentalCrust) throw new Error('New Phase 1 export lacks spatial crust evidence.');
            if (!macroGeographyPackage.continentalCrust.reliefResponse) throw new Error('New Phase 1 export lacks a material-resolved bed.');
            if (macroGeographyPackage.macroSeed !== macroGeographySeed
                || macroGeographyPackage.validationReport.isValid !== true
                || macroGeographyHandoffPackage.validationSummary.isUsableDownstream !== true) {
                if (includeAdmission) classifyPhase1Failure();
                throw new Error('Invalid Phase 1 handoff.');
            }
            phase1.assertFoundationRecordReferences(macroGeographyPackage);
            const regional = macroGeographyPackage.regionalArchipelago;
            if (!hasRegionalSources(regional)) {
                throw new Error('New Phase 1 export lacks canonical regional physical sources or carrier capacity.');
            }

            currentPhase = 'phase2';
            kind = 'execution';
            const phase2Input = {
                macroGeographyPackage,
                macroGeographyHandoffPackage,
                pressureSeed,
                rhythmSeed
            };
            const result = phase2.createPhase2Engine().run(phase2Input);
            if (!result.output.exportResult.exported || result.output.validationReport.finalStatus !== 'pass') {
                // Failed candidates are diagnostic evidence only; never a downstream export.
                const output = result.output;
                evidence = Object.freeze({
                    ...evidence,
                    phase2Report: output.validationReport,
                    stageResults: result.stageResults,
                    ...(includeDebugArtifacts ? {
                        rejectedPhase2Candidate: Object.freeze({
                            diagnosticOnly: true,
                            exported: false,
                            sourcePhase0: phase0Bundle,
                            sourcePhase1: Object.freeze({ macroGeographyPackage, macroGeographyHandoffPackage }),
                            phase2InputBundle: output.phase2InputBundle,
                            recordBinding: output.phase2RecordBindingLayer,
                            pressureFieldPackage: output.pressureFieldPackage,
                            environmentalRhythmPackage: output.environmentalRhythmPackage,
                            pressureSummaryOutput: output.pressureSummaryOutput,
                            rhythmSummaryOutput: output.rhythmSummaryOutput,
                            rebalanceAttempts: Object.freeze((output.rebalancePlan?.triggerResponses || []).map(response => Object.freeze({
                                triggerId: response.triggerId,
                                rerunLog: response.rerunLog,
                                rebalanceMetadata: response.rebalanceMetadata,
                                revalidatedReport: response.revalidatedReport
                            })))
                        })
                    } : {})
                });
                kind = 'integrity';
                if (includeAdmission) {
                    const decision = retry.classifyPhase2(phase2Input, result);
                    evidence = Object.freeze({ ...evidence, decision });
                    kind = decision.status;
                }
                throw new Error('Phase 2 export blocked by validation.');
            }

            return Object.freeze({
                generationVersion,
                ...(includeAdmission && { admission: geography.admission }),
                phase0: frozen,
                phase1: Object.freeze({ macroGeographyPackage, macroGeographyHandoffPackage }),
                phase2: result.output.exportResult.bundle,
                ...(includeDebugArtifacts || includeCausalDiagnostics ? {
                    diagnostics: Object.freeze({
                        ...evidence,
                        stageResults: result.stageResults,
                        recordBinding: result.output.phase2RecordBindingLayer
                    })
                } : {})
            });
        } catch (error) {
            throw new FoundationGenerationError(currentPhase, error?.message ?? String(error), { cause: error, evidence, generationVersion,
                kind: error?.code === 'ADMISSION_SOURCE_INVALID' ? 'integrity' : error instanceof Error ? kind : 'unknown' });
        }
    }

    // Import only the canonical JSON wire format of a strict run (no debug
    // artifacts). Replay also detects splices between independently valid phases.
    // The caller pins the expected version. Never try another version on failure.
    function importWorldGenFoundation(json, { generationVersion = defaultGenerationVersion,
        admissionVersion = systems.worldgenAdmission.version } = {}) {
        const saved = JSON.parse(json);
        const { streamVersion } = streamIdentity(generationVersion);
        const frozen = saved?.phase0;
        const bundle = frozen?.outputs?.phase0Bundle;
        if (!Object.values(generationVersions).includes(generationVersion)
            || saved?.generationVersion !== generationVersion || !bundle
            || frozen.streamVersion !== streamVersion || frozen.outputs.phase1SafeSummaryBundle?.streamVersion !== streamVersion
            || !phase0.validatePhase0Export(bundle, streamVersion).isValid) {
            throw new RangeError('Invalid foundation export or incompatible generation version.');
        }
        const includeAdmission = Object.hasOwn(saved, 'admission');
        if (includeAdmission && saved.admission?.version !== admissionVersion) throw new RangeError('Admission version mismatch.');
        const replay = runWorldGenFoundation(bundle.worldSeedProfile.worldSeed,
            { generationVersion, includeAdmission, admissionVersion });
        if (JSON.stringify(saved) !== JSON.stringify(replay)) throw new Error('Foundation export differs from strict replay.');
        return replay;
    }

    function hasRegionalSources(regional) {
        return regional?.waterContinuityModel === 'stitched_cardinal_water_v2' && regional.elevationRaster
            && Array.isArray(regional.sourcePeaks) && regional.sourcePeaks.length && Array.isArray(regional.sourceVents)
            && regional.islandEnvironment && regional.summary?.areaSensitivity?.length
            && regional.summary.areaSensitivity.every(row => Number.isSafeInteger(row.largestConnectedEligibleCount));
    }

    function assessWorldSeed(seed, { generationVersion = defaultGenerationVersion,
        admissionVersion = systems.worldgenAdmission.version } = {}) {
        systems.worldgenAdmission.assertVersion(admissionVersion);
        if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff
            || !Object.values(generationVersions).includes(generationVersion)) throw new RangeError('Invalid seed or generation version.');
        try {
            const world = runWorldGenFoundation(seed, { generationVersion, admissionVersion, includeAdmission: true });
            const { admission } = world;
            const status = admission.eligible ? 'accepted' : 'geographic';
            return { attempt: Object.freeze({ seed, generationVersion, ...streamIdentity(generationVersion), retryPolicy: retry.version, status, strictExport: true, admission }),
                world: admission.eligible ? world : null };
        } catch (error) {
            const { admission, phase1Report, phase2Report, decision } = error.evidence || {};
            const checks = Object.values(phase2Report || {}).flatMap(section => section?.checks || [])
                .filter(row => row.status !== 'pass').map(({ checkId, details }) => ({ checkId, details }));
            const attempt = systems.worldgenSelection.freeze({ seed, generationVersion, ...streamIdentity(generationVersion), retryPolicy: retry.version, strictExport: false,
                status: error instanceof FoundationGenerationError ? error.kind : 'unknown',
                phase: error.phase, message: error.message, admission, checks, decision,
                phase1Reasons: phase1Report?.failReasons, scores: phase1Report?.scores });
            return { attempt, world: null };
        }
    }

    const selectWorld = systems.worldgenSelection.createSelector(assessWorldSeed, generationVersions);
    systems.worldgenFoundation = Object.freeze({ runWorldGenFoundation, importWorldGenFoundation, assessWorldSeed, selectWorld,
        generationVersions, defaultGenerationVersion, retryPolicy: retry.version });
})();
