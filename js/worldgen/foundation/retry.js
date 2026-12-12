(() => {
    const systems = window.Game.systems;
    const { worldgenMacro: macro, worldgenPhase2: phase2 } = systems;
    const version = 'measured-suitability-v1';
    const tension = 'phase2.design.tension_vs_relief';
    const relief = 'phase2.gameplay.relief_relevance';
    const causal = 'phase2.causal.pressure_rhythm_source_replay';
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    const stop = (phase, issue, status = 'integrity') => ({ phase, status, issue, verified: false });
    const macroSources = {
        chokeValue: ['chokepointRecords', 'strategicRegionCandidates', 'coastalAccessTopology'],
        archipelagoSignificance: ['archipelagoMacroZones', 'physicalCoastalTopology'],
        routeRichness: ['macroRoutes', 'macroCorridors', 'coastalOpportunityProfile', 'exceptionalCoastalNodes'],
        historyPotential: ['macroCorridors', 'archipelagoMacroZones', 'strategicRegionCandidates', 'validationReport.scores'],
        routeOrCorridor: ['hybridConnectivityGraph', 'macroRoutes', 'macroCorridors'],
        meanScore: ['validationReport.scores']
    };

    // The complete report is compared to its independent reconstruction for
    // integrity. Classification uses only the typed predicates at their owner.
    function measureRejection(context, g, admission) {
        const { validationReport, macroValidationDiagnostics: diagnostics, predicateEvidence: facts } =
            macro.replayMacroValidation(context);
        const { failures, rawScores, scores, meanScore } = facts;
        const { dependencyAvailability, sourceCounts } = diagnostics;
        if (!same(validationReport, g.validationReport) || dependencyAvailability.summary.missingDependencyCount
            || !Object.values(rawScores).every(Number.isFinite) || !Number.isFinite(meanScore)
            || failures.filter(row => row.id !== 'meanScore').length !== validationReport.failReasons.length) {
            return stop('phase1', 'incomplete_macro_validation');
        }
        const graph = context.connectivityGraph.outputs.intermediateOutputs;
        const { macroRoutes: routes, macroCorridors: corridors, hybridConnectivityGraph: hybrid } = graph;
        const endpoints = macro.selectMajorRouteEndpoints(hybrid);
        const nodes = new Set(hybrid.nodes.map(node => node.nodeId));
        const edges = new Set(hybrid.edges.map(edge => edge.edgeId));
        const candidates = context.strategicRegionSynthesis.outputs.intermediateOutputs.strategicRegionCandidates;
        const choke = context.chokepoints.outputs.intermediateOutputs.chokepointRecords;
        const { routeCount, corridorCount, chokepointCount, strategicCandidateCount } = sourceCounts;
        const published = new Set(g.macroRoutes.map(row => row.routeId));
        if (!routes.summary.routeSamplingPerformed || !corridors.summary.routeSamplingPerformed
            || !same(endpoints, routes.majorRouteEndpoints) || endpoints.some(row => !nodes.has(row.nodeId))
            || routeCount !== routes.summary.sampledRouteCount || routeCount !== published.size
            || !routes.candidateRoutes.every(row => published.has(row.routeId) && Number.isFinite(row.meanEdgeRouteCost)
                && row.nodePathIds.every(id => nodes.has(id)) && row.edgePathIds.every(id => edges.has(id)))
            || !Array.isArray(corridors.macroCorridors) || corridors.summary.sampledRouteCount !== routeCount
            || strategicCandidateCount !== candidates.summary.totalCandidateCount || !strategicCandidateCount
            || !candidates.disputedStrategicRegionCandidates.every(row => Number.isFinite(row.candidateScore))
            || sourceCounts.archipelagoMacrozoneCount !== g.archipelagoRegions.length) {
            return stop('phase1', 'route_or_candidate_sources');
        }
        if (!same(choke.chokepoints, g.chokepoints) || choke.seed !== g.macroSeed
            || choke.recordLinks.length !== chokepointCount || choke.summary.exportedRecordCount !== chokepointCount
            || g.chokepoints.some(row => !choke.recordLinks.some(link =>
                link.chokepointId === row.chokepointId && link.recordValidation?.isValid && link.sourceReferenceId))) {
            return stop('phase1', 'chokepoint_sources');
        }
        const predicates = [];
        for (const row of failures) {
            const sources = macroSources[row.id];
            if (!sources) return stop('phase1', row.id, 'unknown');
            let geographic = false;
            if (row.id === 'chokeValue') {
                geographic = !chokepointCount && !admission.passages.length && row.actual === 0;
                if (!geographic && !admission.passages.length) return stop('phase1', 'unmeasured_chokepoint');
            }
            if (row.id === 'archipelagoSignificance') {
                geographic = !admission.archipelagos.length && admission.physicalParents.length < 2 && row.actual === 0;
                if (!geographic) return stop('phase1', 'unclassified_archipelago', 'unknown');
            }
            // Zero routes is evidence only when the independently enumerated
            // endpoint set makes a pair impossible, never just an empty array.
            if (row.id === 'routeOrCorridor' && (routeCount || corridorCount || endpoints.length !== 1
                || routes.summary.candidatePairCount !== 0 || routes.summary.unreachablePairCount !== 0)) {
                return stop('phase1', 'unexplained_empty_routes', 'unknown');
            }
            predicates.push({ ...row, sources, geographic });
        }
        return { phase: 'phase1', verified: true, predicates, scores, meanScore, macroSeed: g.macroSeed,
            reportedFailures: validationReport.failReasons, sourceCounts, endpointIds: endpoints.map(row => row.nodeId),
            references: choke.recordLinks.map(row => [row.chokepointId, row.sourceReferenceId]),
            dependencies: dependencyAvailability.summary.availableDependencyCount };
    }

    function classifyPhase1(geography, expectedSeed, hasRegionalSources) {
        const { macroGeographyPackage: g, macroGeographyHandoffPackage: handoff, admission, rejection } = geography;
        const { isValid, failReasons, scores, diagnostics } = g.validationReport;
        const summary = handoff.validationSummary;
        const regional = g.regionalArchipelago;
        if (!macro.validateMacroGeographyPackage(g).isValid || g.macroSeed !== expectedSeed
            || admission.macroSeed !== expectedSeed || !g.plateContactProvenance || !g.continentalCrust?.reliefResponse
            || ![1, 2].includes(g.marineGeometryVersion) || !Array.isArray(g.marineRouteSurvey?.weatherByRoute)
            || (regional && !hasRegionalSources(regional)) || Boolean(regional) !== Boolean(admission.archipelagos.length)
            || isValid !== summary.isUsableDownstream || !same(summary.blockedPhases, diagnostics.blockedDownstreamPhases)
            || !same(summary.blockedPhases, isValid ? [] : ['exportPackage', 'MacroGeographyPackageAssembly'])) {
            return stop('phase1', 'macro_contract');
        }
        macro.assertFoundationRecordReferences(g);
        const missing = macro.getMacroGeographyPackageContract().semanticConstraints
            .filter(({ key, minLength }) => g[key].length < minLength).map(row => row.key);
        const absent = {
            continents: admission.continents.length < 2,
            mountainSystems: !admission.mountains.length,
            archipelagoRegions: admission.physicalParents.length < 2 && !regional,
            chokepoints: !admission.passages.length,
            macroRoutes: rejection?.predicates?.some(row => row.id === 'routeOrCorridor')
        };
        if (missing.some(key => !absent[key])) return stop('phase1', 'unexplained_missing_records');
        if (!isValid && !rejection?.verified) return rejection || stop('phase1', 'missing_macro_proof');
        if (isValid ? failReasons.length || rejection : !same(rejection.scores, scores)
            || rejection.macroSeed !== expectedSeed || !same(rejection.reportedFailures, failReasons) || !rejection.predicates?.length
            || rejection.predicates.filter(row => row.id !== 'meanScore').length !== failReasons.length) {
            return stop('phase1', 'inconsistent_macro_proof');
        }
        const gameplay = rejection?.predicates.some(row => !row.geographic);
        if (!gameplay && (admission.eligible || (!missing.length && admission.passages.length))) {
            return stop('phase1', 'unexplained_handoff', 'unknown');
        }
        return { ...rejection, phase: 'phase1', status: gameplay ? 'retryable_gameplay' : 'geographic',
            verified: true, missing, phase2: 'not_run' };
    }

    function checkPhase2(input, report) {
        const replay = phase2.createPhase2ValidationOrchestrationShell().run(input).report;
        if (!same(report, replay) || report.blockingReasons.length || report.finalStatus === 'pass') {
            return stop('phase2', 'validation_replay');
        }
        const checks = Object.values(report).flatMap(section => section?.checks || []);
        if (!checks.some(row => row.checkId === causal && row.status === 'pass')) return stop('phase2', causal);
        const predicates = [];
        for (const row of checks.filter(row => row.status !== 'pass')) {
            if (row.checkId === tension && row.status === 'rebalance_required') {
                const measure = phase2.measureTensionRelief(input.pressureFieldPackage, input.environmentalRhythmPackage);
                if (!measure.directRecovery || measure.pressureStats.count !== 7
                    || !(measure.overlySoft || measure.overlyPunishing)) return stop('phase2', 'missing_balance_inputs');
                predicates.push({ id: tension, ...measure, sources: row.affectedPaths });
            } else if (row.checkId === relief && row.status === 'fail') {
                const measure = phase2.measureReliefRelevance(input.environmentalRhythmPackage);
                if (!measure.summariesPresent || !Object.values(measure.reliefSignals).every(Number.isFinite)
                    || measure.presentCount >= measure.minimumCount) return stop('phase2', 'missing_relief_inputs');
                predicates.push({ id: relief, ...measure, sources: row.affectedPaths });
            } else return stop('phase2', row.checkId, 'unknown');
        }
        return predicates.length ? { verified: true, predicates } : stop('phase2', 'unexplained_block');
    }

    function classifyPhase2(input, result) {
        const output = result.output;
        const { validationReport, phase2InputBundle, rebalancePlan, exportResult } = output;
        const bundle = phase2.createPhase2InputBundle(input);
        if (!same(bundle, phase2InputBundle) || exportResult.exported !== false || !exportResult.blocked
            || exportResult.reason !== 'validation_gate_blocked' || exportResult.bundle !== null
            || exportResult.validation.finalStatus !== validationReport.finalStatus
            || !rebalancePlan?.triggerResponses?.length || rebalancePlan.triggerCount !== rebalancePlan.triggerResponses.length
            || !same(result.stageResults.map(row => [row.stageId, row.status]),
                ['intake', 'binding', 'pressure', 'recovery', 'rhythm', 'summaries', 'validation', 'rebalance', 'export']
                    .map((id, i) => [id, i >= 7 ? 'blocked' : 'pass']))) return stop('phase2', 'unverified_pipeline');
        const final = checkPhase2({ ...output, ...input }, validationReport);
        if (!final.verified) return final;
        const responses = [];
        for (const response of rebalancePlan.triggerResponses) {
            const { workingInput, revalidatedReport, triggerId } = response;
            if (!['relief_collapse', 'gameplay_irrelevance'].includes(triggerId)) return stop('phase2', triggerId, 'unknown');
            if (!response.localPhase2Only || response.rerunsPhase1Truth || response.importsForbiddenHandoffSemantics
                || !same(bundle, workingInput.phase2InputBundle) || input.pressureSeed !== workingInput.pressureSeed
                || input.rhythmSeed !== workingInput.rhythmSeed) return stop('phase2', 'rebalance_binding');
            const replay = checkPhase2({ ...workingInput, validationId: revalidatedReport.validationId }, revalidatedReport);
            if (!replay.verified) return replay;
            responses.push({ triggerId, predicates: replay.predicates });
        }
        return { ...final, phase: 'phase2', status: 'retryable_gameplay', responses, causal,
            binding: output.phase2RecordBindingLayer.recordBindingContextId, inputId: bundle.bundleId,
            pressureSeed: input.pressureSeed, rhythmSeed: input.rhythmSeed };
    }

    // Checkpoint data is locally trusted, but a status string alone is never
    // sufficient to continue. Only the versioned measurements below can retry.
    function validPhase2(row) {
        if (!row?.sources?.length) return false;
        if (row.id === relief) {
            const values = Object.values(row.reliefSignals || {});
            return row.summariesPresent === true && row.signalFloor === 0.18 && row.minimumCount === 3
                && values.length === 5 && values.every(Number.isFinite)
                && row.presentCount === values.filter(v => v >= row.signalFloor).length
                && row.presentCount < row.minimumCount;
        }
        const mean = row.pressureStats?.mean, recovery = row.resolvedRecoveryMean;
        return row.id === tension && row.directRecovery && row.pressureStats?.count === 7
            && Number.isFinite(mean) && Number.isFinite(recovery) && row.tensionReliefDelta === mean - recovery
            && row.limits?.highPressure === 0.55 && row.limits.minimumRecovery === 0.18 && row.limits.maximumSurplus === 0.08
            && ((row.overlySoft && recovery > mean + row.limits.maximumSurplus)
                || (row.overlyPunishing && mean >= row.limits.highPressure && recovery < row.limits.minimumRecovery));
    }

    function canRetry(row) {
        if (row?.retryPolicy !== version || row.admission?.version !== systems.worldgenAdmission.version) return false;
        const geographic = row.status === 'geographic' && row.admission.eligible === false && row.admission.reasons?.length > 0;
        if (row.strictExport === true) return geographic && !row.decision;
        const proof = row.decision;
        if (row.strictExport !== false || !proof?.verified || proof.issue || proof.status !== row.status
            || proof.phase !== row.phase || (!geographic && row.status !== 'retryable_gameplay')) return false;
        if (row.phase === 'phase2') {
            return !geographic && proof.causal === causal && !!proof.binding && !!proof.inputId
                && proof.predicates?.length > 0 && proof.predicates.every(validPhase2)
                && same(row.checks?.map(check => check.checkId), proof.predicates.map(p => p.id))
                && proof.responses?.length > 0 && proof.responses.every(r =>
                    r.predicates?.length > 0 && r.predicates.every(validPhase2));
        }
        if (row.phase !== 'phase1' || proof.phase2 !== 'not_run' || row.checks?.length) return false;
        if (!proof.predicates) return geographic && !row.phase1Reasons?.length;
        if (!proof.dependencies || !proof.sourceCounts || !same(proof.scores, row.scores)
            || !same(proof.reportedFailures, row.phase1Reasons)
            || proof.macroSeed !== row.admission.macroSeed || !Array.isArray(proof.predicates)
            || proof.predicates.filter(p => p.id !== 'meanScore').length !== row.phase1Reasons?.length
            || geographic !== proof.predicates.every(p => p.geographic)) return false;
        return proof.predicates.length > 0 && proof.predicates.every(p => {
            if (p.id === 'chokeValue' && !p.geographic && !proof.references?.length) return false;
            if (!macroSources[p.id] || !same(p.sources, macroSources[p.id]) || !Number.isFinite(p.actual)) return false;
            if (p.id === 'routeOrCorridor') return p.actual === 0 && p.minimum === 1 && proof.endpointIds?.length === 1;
            if (p.id === 'meanScore') return p.actual === proof.meanScore && p.actual < p.minimum && p.minimum === 0.55;
            return p.minimum === 0.3 && p.compared < p.minimum && p.compared === proof.scores[p.id]
                && p.compared === Math.round(p.actual * 10000) / 10000;
        });
    }

    systems.worldgenRetry = Object.freeze({ version, measureRejection, classifyPhase1, classifyPhase2, canRetry });
})();
