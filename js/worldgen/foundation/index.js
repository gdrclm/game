(() => {
    const systems = window.Game.systems;
    const { worldgenPhase0: phase0, worldgenMacro: phase1, worldgenPhase2: phase2 } = systems;
    const generationVersions = Object.freeze({
        legacy: 'worldgen-v1-legacy',
        independent: 'worldgen-v1-c3'
    });
    const defaultGenerationVersion = generationVersions.independent;

    class FoundationGenerationError extends Error {
        constructor(phase, message, { cause, evidence, generationVersion, kind } = {}) {
            super(`[worldgen/foundation] ${phase}: ${message}`, { cause });
            this.name = 'FoundationGenerationError';
            this.phase = phase;
            this.kind = kind;
            this.evidence = evidence;
            this.generationVersion = generationVersion;
        }
    }

    function runWorldGenFoundation(input, {
        generationVersion = defaultGenerationVersion,
        includeDebugArtifacts = false,
        includeCausalDiagnostics = false,
        includeAdmission = false
    } = {}) {
        if (!Object.values(generationVersions).includes(generationVersion)) {
            throw new RangeError('Unsupported WorldGen foundation generation version.');
        }
        let currentPhase = 'phase0';
        let evidence;
        let kind = 'execution';
        try {
            const frozen = phase0.createPhase0OrchestrationAdapter().run(input);
            const { phase0Bundle, phase1SafeSummaryBundle } = frozen.outputs;
            const { macroGeographySeed, pressureSeed, rhythmSeed } = phase0Bundle.worldSubSeedMap;
            if (phase0Bundle.validationReport.isValid !== true) throw new Error('Invalid Phase 0 export.');

            currentPhase = 'phase1';
            const macroSeedProfile = phase1.intakeMasterConstraints(phase1SafeSummaryBundle);
            const geography = phase1.generateMacroGeographyEndToEnd({
                macroSeed: macroGeographySeed,
                macroSeedProfile,
                phase1Constraints: phase1.normalizePhase1SeedConstraints(macroSeedProfile),
                ...(generationVersion === generationVersions.independent && {
                    useObservedPlateContacts: true, independentSeaLevel: true
                }),
                ...(includeAdmission && { measureAdmission: systems.worldgenAdmission.measureAdmission }),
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
            if (includeAdmission && !geography.admission) throw new Error('Missing admission measurement.');
            try {
                phase1.assertMacroGeographyPackage(macroGeographyPackage, { requireSemanticCompleteness: true });
            } catch (error) {
                if (includeAdmission && error.code === 'MACRO_GEOGRAPHY_PACKAGE_INVALID') {
                    kind = classifyPhase1(geography, macroGeographySeed);
                }
                throw error;
            }
            if (!geographyAdmission?.measuredMaritimeChokepointIds?.length) {
                if (includeAdmission) kind = classifyPhase1(geography, macroGeographySeed);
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
                if (includeAdmission) kind = classifyPhase1(geography, macroGeographySeed);
                throw new Error('Invalid Phase 1 handoff.');
            }
            phase1.assertFoundationRecordReferences(macroGeographyPackage);
            const regional = macroGeographyPackage.regionalArchipelago;
            if (!hasRegionalSources(regional)) {
                throw new Error('New Phase 1 export lacks canonical regional physical sources or carrier capacity.');
            }

            currentPhase = 'phase2';
            kind = 'execution';
            const result = phase2.createPhase2Engine().run({
                macroGeographyPackage,
                macroGeographyHandoffPackage,
                pressureSeed,
                rhythmSeed
            });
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
                const failures = Object.values(output.validationReport).flatMap(section => section?.checks || [])
                    .filter(row => row.status !== 'pass');
                kind = failures.length && failures.every(row => /^phase2\.(design|gameplay)\./.test(row.checkId))
                    ? 'gameplay' : 'integrity';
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

    // A semantic minimum can fail before the normal reference, provenance
    // and handoff checks. Re-run the structural contract without the minima
    // and whitelist only measured absences, never a prefix of an error string.
    function classifyPhase1(geography, expectedSeed) {
        const { macroGeographyPackage: g, macroGeographyHandoffPackage: handoff, admission } = geography;
        const { isValid, failReasons, scores } = g.validationReport;
        const summary = handoff.validationSummary;
        const regional = g.regionalArchipelago;
        if (!phase1.validateMacroGeographyPackage(g).isValid || g.macroSeed !== expectedSeed
            || !g.plateContactProvenance || !g.continentalCrust?.reliefResponse
            || ![1, 2].includes(g.marineGeometryVersion) || !Array.isArray(g.marineRouteSurvey?.weatherByRoute)
            || (regional && !hasRegionalSources(regional))
            || isValid !== !failReasons.length || isValid !== summary.isUsableDownstream
            || summary.blockedPhases.some(id => !['exportPackage', 'MacroGeographyPackageAssembly'].includes(id))) {
            return 'integrity';
        }
        phase1.assertFoundationRecordReferences(g);
        const missing = phase1.getMacroGeographyPackageContract().semanticConstraints
            .filter(({ key, minLength }) => g[key].length < minLength);
        const absent = {
            continents: admission.continents.length < 2,
            mountainSystems: !admission.mountains.length,
            archipelagoRegions: admission.physicalParents.length < 2 && !regional,
            chokepoints: !admission.passages.length
        };
        if (missing.some(({ key }) => !absent[key] && key !== 'macroRoutes')) return 'integrity';
        const consequences = new Set();
        if (absent.archipelagoRegions && scores.archipelagoSignificance === 0) {
            consequences.add('archipelago significance score 0.00 is below the minimum threshold.');
        }
        if (!g.chokepoints.length && scores.chokeValue === 0) {
            consequences.add('choke usefulness score 0.00 is below the minimum threshold.');
        }
        const other = failReasons.filter(reason => !consequences.has(reason));
        if (other.length) return other.every(reason => /^(macro diversity|route richness|choke usefulness|archipelago significance|history potential|center-periphery contrast) score [0-9.]+ is below the minimum threshold\.$/.test(reason)
            || reason === 'No macro routes or macro corridors are available for validation.') ? 'gameplay' : 'unknown';
        if (!g.macroRoutes.length) return 'unknown';
        return !admission.eligible && (missing.length || !admission.passages.length) ? 'geographic' : 'unknown';
    }

    function hasRegionalSources(regional) {
        return regional?.waterContinuityModel === 'stitched_cardinal_water_v2' && regional.elevationRaster
            && Array.isArray(regional.sourcePeaks) && regional.sourcePeaks.length && Array.isArray(regional.sourceVents)
            && regional.islandEnvironment && regional.summary?.areaSensitivity?.length
            && regional.summary.areaSensitivity.every(row => Number.isSafeInteger(row.largestConnectedEligibleCount));
    }

    function assessWorldSeed(seed, { generationVersion = defaultGenerationVersion } = {}) {
        if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff
            || !Object.values(generationVersions).includes(generationVersion)) throw new RangeError('Invalid seed or generation version.');
        try {
            const world = runWorldGenFoundation(seed, { generationVersion, includeAdmission: true });
            const { admission } = world;
            const status = admission.eligible ? 'accepted' : 'geographic';
            return { attempt: Object.freeze({ seed, generationVersion, status, strictExport: true, admission }),
                world: admission.eligible ? world : null };
        } catch (error) {
            const { admission, phase1Report, phase2Report } = error.evidence || {};
            const checks = Object.values(phase2Report || {}).flatMap(section => section?.checks || [])
                .filter(row => row.status !== 'pass').map(({ checkId, details }) => ({ checkId, details }));
            const attempt = systems.worldgenSelection.freeze({ seed, generationVersion, strictExport: false,
                status: error instanceof FoundationGenerationError ? error.kind : 'unknown',
                phase: error.phase, message: error.message, admission, checks,
                phase1Reasons: phase1Report?.failReasons, scores: phase1Report?.scores });
            return { attempt, world: null };
        }
    }

    const selectWorld = systems.worldgenSelection.createSelector(assessWorldSeed, generationVersions);
    systems.worldgenFoundation = Object.freeze({ runWorldGenFoundation, assessWorldSeed, selectWorld,
        generationVersions, defaultGenerationVersion });
})();
