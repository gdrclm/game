# DATA CONTRACT — WORLD SUB-SEED MAP

## Root contract

```json
{
  "macroGeographySeed": 0,
  "pressureSeed": 0,
  "rhythmSeed": 0,
  "religionSeed": 0,
  "mentalSeed": 0,
  "civilizationSeed": 0,
  "dynastySeed": 0,
  "eventSeed": 0,
  "collapseSeed": 0,
  "archipelagoSeed": 0,
  "islandHistorySeed": 0,
  "settlementSeed": 0,
  "spatialSeed": 0,
  "npcSeed": 0
}
```

## Rules
1. all keys are deterministic under base seed;
2. sub-seeds must remain phase-namespaced;
3. later phases may read but not mutate this map;
4. adding new downstream namespaces requires contract update.

## Addressing versions

The existing map and reservation order are unchanged. Untagged Phase 0 bundles use the historical profile signature. For the explicit [phase0-streams-v1 contract](phase0_runtime_interfaces.md#explicit-stream-contract-additive-to-phase0-v1), derive each address from the normalized root, stream algorithm version, namespaceId and contractKey only. The optional collision index uses the same inputs. Neither numeric circumstances nor descriptive classifications participate. Carry the provenance on the containing bundle, never infer it from a detached map. Extending or reordering the reservation registry requires an explicit compatibility review.
