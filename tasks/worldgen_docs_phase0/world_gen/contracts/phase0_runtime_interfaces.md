# DATA CONTRACT — PHASE 0 RUNTIME INTERFACES

## Required interface signatures

```js
createPhase0World(baseSeed, options?)
buildWorldSeedProfile(baseSeed, options?)
deriveWorldTendencies(worldSeedProfile)
deriveWorldSubSeedMap(baseSeed, worldSeedProfile)
validatePhase0Export(phase0Bundle)
buildPhase1SafeSummaryBundle(phase0Bundle)
buildFrozenPhase0OutputWrappers(phase0Bundle)
```

## Export bundle shape

```json
{
  "worldSeedProfile": {},
  "derivedWorldTendencies": {},
  "worldSubSeedMap": {},
  "validationReport": {}
}
```

## Phase 1-safe summary bundle shape

```json
{
  "exportKind": "phase0.phase1_safe_summary_bundle",
  "phaseId": "phase0",
  "phaseVersion": "phase0-v1",
  "freezePoint": "A",
  "immutable": true,
  "phase1Input": {
    "worldSeedProfile": {},
    "derivedWorldTendencies": {},
    "macroGeographySeed": 0
  },
  "summary": {
    "worldSeed": 0,
    "worldTone": "fractured_maritime_age",
    "macroGeographySeed": 0,
    "likelyWorldPattern": "trade_heavy_but_fragile",
    "likelyConflictMode": "dynastic_and_route_driven",
    "likelyArchipelagoRole": "bridge_then_wound",
    "geographyBiasSnapshot": {}
  }
}
```

## Frozen output wrappers shape

```json
{
  "exportKind": "phase0.frozen_output_wrappers",
  "phaseId": "phase0",
  "phaseVersion": "phase0-v1",
  "freezePoint": "A",
  "handoffSemantics": "read_only_frozen",
  "immutable": true,
  "outputs": {
    "phase0Bundle": {},
    "phase1SafeSummaryBundle": {}
  }
}
```

## Rules
1. interfaces must be pure and deterministic;
2. no UI dependency is allowed;
3. no gameplay runtime state is allowed as input;
4. outputs must match the official contracts.
5. Phase 1-safe summary exports may expose upstream-ready Phase 0 inputs for PHASE 1, but may not contain generated macro geography.
6. frozen output wrappers may add immutable handoff metadata, but may not rewrite the wrapped exports.
7. `phase1Input.derivedWorldTendencies` is the official descriptive-tendency payload for Phase 1 seed/profile intake; the `summary` section is readability-oriented and must not replace the full contract.

## Explicit stream contract, additive to phase0-v1

[Evidence and scope](../../../../docs/context/FOUNDATION_PHASE_0_CAUSAL_STREAMS.md). The signatures above and the untagged JSON shapes are the historical path. The [new-world default](../../../../docs/context/FOUNDATION_CAUSAL_STREAMS_SWITCH.md) for foundation run, assess and select is worldgen-v1-causal-streams. Direct unversioned Phase 0 primitives retain historical semantics. Strict import and checkpoint continuation require an explicit generationVersion, including for C3. Only worldgen-v1-causal-streams uses phase0-streams-v1. No guessing from map contents, no fallback on validation failure.

```js
const {worldgenPhase0: p, worldgenFoundation: f} = systems;
const version = p.causalStreams.version; // phase0-streams-v1
const bundle = p.createPhase0World(seed, {}, version);
const validation = p.validatePhase0Export(bundle, version);
const frozen = p.createPhase0OrchestrationAdapter(version).run(seed);
const config = {generationVersion: f.generationVersions.causal};
const world = f.runWorldGenFoundation(seed, config); // strict, may reject
const copy = f.importWorldGenFoundation(JSON.stringify(world), config);
```

With this explicit choice add required streamVersion to the Phase 0 bundle, frozen wrappers, Phase 1 safe summary and JSON snapshot (including its bundle). The corresponding contract getters accept the same version. The physical input and map keys stay unchanged. The version-aware address owner p.causalStreams.derive accepts only the normalized uint32. deriveWorldSubSeedMap remains historical. Diagnostics and validation recompute with the selected algorithm. The caller must pass the expected version to validatePhase0Export. Shape validation alone does not establish provenance.

The strict foundation importer accepts the JSON.stringify representation with producer field order, optionally including admission with the expected version. It parses and validates the Phase 0 boundary, replays the declared root with the caller's pinned version and compares the entire serialized export. Reordering keys, debug artifacts, lab overrides, selection envelopes and standalone downstream packages are outside this wire contract. The importer does not load or migrate gameplay saves. A strict failure, missing version or mismatch ends the operation.
