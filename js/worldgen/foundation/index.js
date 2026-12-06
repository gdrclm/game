(() => {
    const systems = window.Game.systems;
    const { worldgenPhase0: phase0, worldgenMacro: phase1, worldgenPhase2: phase2 } = systems;
    const generationVersions = Object.freeze({
        legacy: 'worldgen-v1-legacy',
        independent: 'worldgen-v1-c3'
    });
    const defaultGenerationVersion = generationVersions.independent;

    class FoundationGenerationError extends Error {
        constructor(phase, message, { cause, evidence, generationVersion } = {}) {
            super(`[worldgen/foundation] ${phase}: ${message}`, { cause });
            this.name = 'FoundationGenerationError';
            this.phase = phase;
            this.evidence = evidence;
            this.generationVersion = generationVersion;
        }
    }

    function runWorldGenFoundation(input, {
        generationVersion = defaultGenerationVersion,
        includeDebugArtifacts = false,
        includeCausalDiagnostics = false
    } = {}) {
        if (!Object.values(generationVersions).includes(generationVersion)) {
            throw new RangeError('Unsupported WorldGen foundation generation version.');
        }
        let currentPhase = 'phase0';
        let evidence;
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
                includeDebugArtifacts,
                attachDebugToPackage: false,
                includeCausalDiagnostics
            });
            const { macroGeographyPackage, macroGeographyHandoffPackage, geographyAdmission,
                causalDiagnostics, endToEndDebugExport } = geography;
            evidence = Object.freeze({
                phase1Report: macroGeographyPackage.validationReport,
                geographyAdmission,
                ...(includeDebugArtifacts && { physicalWorldDebugBundle: endToEndDebugExport }),
                ...(includeCausalDiagnostics && { maritime: causalDiagnostics })
            });
            phase1.assertMacroGeographyPackage(macroGeographyPackage, { requireSemanticCompleteness: true });
            if (!geographyAdmission?.measuredMaritimeChokepointIds?.length) {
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
                throw new Error('Invalid Phase 1 handoff.');
            }
            phase1.assertFoundationRecordReferences(macroGeographyPackage);
            const regional = macroGeographyPackage.regionalArchipelago;
            if (regional?.waterContinuityModel !== 'stitched_cardinal_water_v2'
                || !regional.elevationRaster || !Array.isArray(regional.sourcePeaks) || !regional.sourcePeaks.length
                || !Array.isArray(regional.sourceVents) || !regional.islandEnvironment
                || !regional.summary?.areaSensitivity?.length
                || regional.summary.areaSensitivity.some(row => !Number.isSafeInteger(row.largestConnectedEligibleCount))) {
                throw new Error('New Phase 1 export lacks canonical regional physical sources or carrier capacity.');
            }

            currentPhase = 'phase2';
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
                throw new Error('Phase 2 export blocked by validation.');
            }

            return Object.freeze({
                generationVersion,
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
            throw new FoundationGenerationError(currentPhase, error.message, { cause: error, evidence, generationVersion });
        }
    }

    systems.worldgenFoundation = Object.freeze({ runWorldGenFoundation, generationVersions, defaultGenerationVersion });
})();
