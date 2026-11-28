# Next milestone — author policy decision after 05-C

Branch worldgen/v1-foundation-closure. Reviewed documentation HEAD `77448c9098c75b73d46e887cbc3b8c453237cf4c`; tested program 9e1585c0751bc3de32e68cb4beedcef4cc529317, CI 46113026911. 05-B and bounded 05-C are complete; do not restart them. 189/189 prior known seeds plus 14/16 fresh = 203/205 unique exports. [Evidence](FOUNDATION_GAMEPLAY_SUFFICIENCY_REVIEW.md). No new execution claimed by reconciliation.

## Current gate: author decisions, not a new physics sprint

Read AUTHOR_REVIEW_QUEUE, WORLDGEN_GAMEPLAY_PHYSICAL_SUFFICIENCY, WORLDGEN_NUMERICAL_CAUSAL_FOUNDATION, WORLDGEN_PHASE_EVOLUTION_PROTOCOL and PROJECT_STATE. The two new failures are reproduced on 05-B. No confirmed new technical defect in tested paths. Neither green CI nor a bounded model comparison constitutes author acceptance.

Decisions to request (recommendations only, not approved):
1. Separate physical validity from admissibility for the current 30-island expedition. A genuinely mountain-free world may be physically valid; require actual consumer compatibility and retain mandatory mountains only if justified by game design. Do not label low hills mountains just to pass. A physically valid map without an observed connected archipelago is not automatically playable for this expedition. Distinguish incomplete map-window coverage from physical absence; no artificial islands or implicit wrapping.
2. A genuinely redundant open transport network may have zero measured bottlenecks; document negative evidence and audit consumers before changing cardinality. Do not infer there are no bottlenecks anywhere from a bounded path survey.
3. Retain the documented tectonic hybrid as a bounded V1 approximation if author accepts measured tradeoffs, preserving G1 limitations and the tested alternative for future improvements. No universal physics claim. Continental land-area vs crust criterion remains a separate decision.
4. Evaluate playable scale and functional diversity on concrete local scenario requirements (movement, sources, shelter, collection, POIs), not an arbitrary macrocell-area threshold or quotas on geological labels. Keep physical capacity distinct from 30 gameplay roles; no silent acceptance of the scale.

## After explicit author direction

If contract changes are approved, perform a narrow implementation/consumer audit (recommended High / Standard for schema changes, Medium / Standard for bounded evidence work). Trace mountainSystems, archipelagoRegions, chokepoints, validity and admission through all consumers, including Phase 2 and the future 17.5 contract. Define structured outcome for invalid or physically valid but ineligible world; a rejected expedition seed is not a successful playable export. No implicit retries or hidden seed substitution. Do not change contracts without explicit approval. Preserve 203 successful seeds where compatible with the approved policy, explicitly account for intentional admission changes, retain all 205 as known regression cases, 49 mandatory and 34 checks, deterministic repeats, Phase 0 audit, runtime/browser/CI. Fresh predeclared holdout only after actual contract/algorithm changes and a stable candidate; distinguish validity from admission and report all attempts.

Once scope and blockers are resolved or explicitly categorized, prepare 06 author package (Medium / Standard): minimum eight contrasted actual maps and controls, including both current failures and tectonic tradeoffs, four island-area diagnostics and functional island examples; show tectonics, signed heights/depth, archipelago/landfalls, origin, climate, drainage, water access, independent pressure/rhythm/recovery and routes/cuts. Label physical approximations and unavailable gameplay data. Include seed/revision/legends, compact numeric evidence, author choices and source links. Store in docs/context/review/foundation-final/ (README, AUTHOR_ACCEPTANCE_REPORT, PDF atlas and machine evidence). No new history or gameplay realization. Stop at author gate.

07/F9 only after explicit acceptance: apply approved decisions, reconcile contracts, actual code, exports, regressions, documentation and Phase 0–2 to Phase 3 handoff. No Phase 3, main merge or deployment before approval. Keep underwater, landscape memory and numerical extension directions; no full future simulation now.

Previous 05-C charter retained in git at `df0eb7d3a66f4fb624f3399ef1482ed9fb6ed396` and executed results in FOUNDATION_GAMEPLAY_SUFFICIENCY_REVIEW.md.
