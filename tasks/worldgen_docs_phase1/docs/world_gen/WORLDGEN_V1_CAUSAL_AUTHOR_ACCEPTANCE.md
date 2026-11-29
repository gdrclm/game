# WorldGen V1 — author review and causal acceptance

Status: working acceptance protocol; no new gameplay phase or player-facing UI.
Extends WORLDGEN_V1_PHASE0_2_VISUAL_PRODUCTION_REGISTER and
ARCHIPELAGO_GAMEPLAY_PROJECTION_BRIDGE. Existing phase contracts remain authoritative.

## Iteration rule

1. Implement a minimal causal mechanism based on upstream records.
2. Validate structure, determinism, reference integrity and fail-closed handoffs.
3. Run paired counterfactuals with a fixed local seed and upstream context. Change one
   semantic input at a time; report the expected effect and independent controls.
4. Review real exported worlds, including atypical cases and negative examples.
5. Author reviews meaning, variety, narrative potential, and eventually gameplay.
6. Translate accepted feedback into rule/contract changes and repeat on unseen seeds.
   Never patch an individual generated story to make a seed pass.

## Causal evidence, not merely variety

A different map from a different seed is not proof of a specific influence.
Phase 0 → 1 may change both profile and derived sub-seeds; a diagnostic intervention
must freeze downstream randomness to distinguish these pathways.
An input appearing in a contract is not proof it is consumed by the algorithm.

Initial implemented intervention: maritimeDependence changes the strategic
connective value of existing archipelago zones, gated by actual supported marine
routes and sea-region reach. No geometry, route creation, or physical danger is
changed by this social/strategic tendency. The neutral value preserves the former
formula. The bounded 0.20 coefficient is provisional, to be calibrated from
real seed distributions and author review. Missing supported cases are reported as
not_exercised, never treated as positive evidence.

Other documented inputs (environmentalVolatility, conflictPressure, routeFragilityBias,
collapseIntensity, etc.) require their own channel-specific evidence; do not claim
they are implemented merely because the master profile transports them.

## Visual and author gates

- Phase 0–2: read-only diagnostics of actual seed profiles, geography, pressure,
  seasonality and recovery; inspect maps, metrics, local context and paired deltas.
- Phase 3–17: review generated facts and causal chains, cultural/individual variation,
  contradictions, mundane life, history and material consequences; no invented
  examples presented as canonical generation, no premature gameplay realization.
- Phase 17.5: review whether established history projects into distinct travel,
  survival, resources, social access and investigation choices. No rewriting history.
- Phase 18–25: review actual isometric spatial realization and narrative carriers.
- Phase 26: test real gameplay and new seeds, not only valid JSON.

The Observatory consumes debug exports. It must neither mutate generator packages
nor add player-facing functionality. Gameplay/narrative previews before 17.5 are
explicitly hypotheses derived from available facts, not runtime content.

## Author feedback

Report seed, phase, actual evidence, observed problem, expected qualitative change,
proposed rule, invariant to preserve, and regression/holdout test. Distinguish
technical decisions from decisions requiring author approval. Living narrative
requires autonomy, ordinary life, ambiguity, contradictions, material consequences,
and meaningful non-combat decisions. No requirement to make every event tragic,
every conversation a quest, or every story resolve to one interpretation.

## Settlement history acceptance (future historical phases)

Apply the [author direction](../../../../docs/context/SETTLEMENT_MIGRATION_AND_TERRITORIAL_CONTINUITY.md) at its relevant gates. Use controlled pairs to distinguish physical ability to move from willingness to move; verify migration feasibility, optional vacancy, persistence of population identity across a move and valid ordering of occupation layers. Demonstrate different cultural/social decisions under similar physical circumstances, and material traces that reference established historical facts. Cases are proposed checks, not mandatory per-world plot outcomes. Do not require implementation during the current Phase 0–2 milestone.

Also verify distinct actor and community trajectories: a physically supported relocation of a leader or subgroup does not imply survival of the community, and collective collapse does not erase a surviving actor. Use independent interventions on institutional obligations, actor access and host acceptance where those variables exist. Validate chronology and the survival/identity of the actor before realizing an NPC. These are proposed future causal tests; no prescribed moral judgement or required narrative outcome.

## Reopened phase acceptance

Earlier phase approval is relative to its checked baseline. For a later-feature-driven change, re-exercise the affected causal and author criteria and downstream consumers; retain unchanged approvals/evidence where applicable. Compare old/new revisions with fixed seeds, preserve unchanged invariants, and explicitly explain intentional output changes and save compatibility. Do not silently regenerate an existing player world. [Phase evolution protocol](../../../../docs/context/WORLDGEN_PHASE_EVOLUTION_PROTOCOL.md).

## Landscape history and memory acceptance (future extensions)

Apply [author direction](../../../../docs/context/WORLDGEN_LANDSCAPE_HISTORY_AND_MEMORY.md): distinguish actual previous physical states and transitions from algorithmic intermediate states, verify temporal feasibility of settlements and routes, and test cultural-memory variation while physical history remains fixed. Include forgotten events, unverified legends, no human witnesses to prehuman events and material traces on land or underwater. These are proposed future tests, not new mandatory outcomes or current 05-B implementation.

## Numerical causal foundation and future gameplay consumers

Apply [author direction](../../../../docs/context/WORLDGEN_NUMERICAL_CAUSAL_FOUNDATION.md). Evaluate physical detail for turn-based strategic and detective use, not only visual naturalness or export success. Verify units/normalization, scale, provenance, independent input effects and meaningful resolution. Distinguish model precision from empirical accuracy and source quantities from gameplay costs/presentation. When consumers exist, exercise controlled gameplay effects; before then label potential use explicitly. Do not add unapproved gameplay mechanics to Phase 0–2 or discard useful data merely because a later consumer is absent.

## Gameplay-facing physical sufficiency (author direction, 2026-11-28)

Apply [scope and criteria](../../../../docs/context/WORLDGEN_GAMEPLAY_PHYSICAL_SUFFICIENCY.md). Assess meaningful route, resource, physical, strategic and history-facing differences rather than scientific realism alone. Conditional coherent values are allowed; preserve independent data and contract invariants. Deep excavation/geological investigation is not a current pillar. Deferring additional physics does not waive demonstrated critical defects or author gates. Reopen causal owners when future consumers require them.

## Author-confirmed mandatory geography and macro scale

Mountains and measured maritime bottlenecks are required in admitted V1 worlds. Retain documented hybrid as accepted bounded V1 policy, not proof of universal physical accuracy. Determine macro island size now using connected capacity, footprint and access evidence before closing Phase 0–2. Exact thresholds and admission/retry semantics need explicit decision; no fabricated structures, no hidden seed retries or counting rejected worlds as successful exports. [Direction](../../../../docs/context/WORLDGEN_V1_GEOGRAPHY_AND_ISLAND_SCALE.md).

## Causal island size and crust admission (05-E)

Verify size/shape changes with controlled physical causes and supported ancestry/transition evidence, no forced composition profiles. Reject purely oceanic continent-sized bodies under independent modeled crust criterion, verify two distinct supported continents. Test deterministic selection through more than four expected rejects to a valid world, strict replay, no duplicate seeds, interruption/resume and fail-fast on integrity defects. Report strict acceptance separately from successful selection. Exact numerical calibration remains subject to review. [Direction](../../../../docs/context/WORLDGEN_CAUSAL_ISLAND_SCALE_AND_ADMISSION.md).

## Approved E1 calibration and coupling gate (2026-11-29)

Use connected half criterion for each of two area-qualified land bodies and 0.25 with dry 2×2, interior and measured landfall for >=30 distinct candidates in one network. Require controlled material-only intervention on canonical height/depth and downstream physical effects; classification alone insufficient. Explain E1 fault fragment and Phase 2 regressions; preserve causal controls, not necessarily identical intended changed topography. No quota or retry masking physical defects. [Approved calibration](../../../../docs/context/WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md).
