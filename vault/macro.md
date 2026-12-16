# macro

Сборка Phase 1, ограничения, пакет географии и его проверка.

[[00_INDEX]] · [[geology]] · [[fields]]

## Код и ориентиры

- `js/worldgen/macro/contracts.js` · validateMacroGeographyPackage / assertMacroGeographyPackage
- `js/worldgen/macro/debug/index.js` · buildFieldDebugArtifact / buildDebugArtifactBundle
- `js/worldgen/macro/deterministic-rng.js` · createRng / createChildRng
- `js/worldgen/macro/index.js` · getMacroEntryPoints
- `js/worldgen/macro/macro-geography-generator.js` · generateMacroGeographyPackage / getMacroGenerationScaffoldStatus
- `js/worldgen/macro/macro-geography-package-builder.js` · getMacroGeographyPackageBuilderInputContract / getMacroGeographyPackageBuilderOutputContract
- `js/worldgen/macro/macro-layer/analyzers/index.js` · freezeValue / getMacroLayerAnalyzerEntryPoints
- `js/worldgen/macro/macro-layer/contracts/index.js` · freezeValue / getMacroLayerContractEntryPoints
- `js/worldgen/macro/macro-layer/debug/index.js` · freezeValue / getMacroLayerDebugEntryPoints
- `js/worldgen/macro/macro-layer/index.js` · freezeValue / getMacroLayerEntryPoints
- `js/worldgen/macro/macro-seed-profile.js` · buildMacroSeedProfileDebugExport / getMacroSeedProfileContract
- `js/worldgen/macro/macro-types.js` · getMacroTypeRegistries / getMacroTypesApi
- `js/worldgen/macro/macro-validation-and-rebalance.js` · getMacroValidationAndRebalanceOutputContract / validateAndRebalanceMacroWorld
- `js/worldgen/macro/master-constraints-intake.js` · intakeMasterConstraints
- `js/worldgen/macro/orchestration/index.js` · freezeValue / getPhysicalMacroOrchestrationEntryPoints
- `js/worldgen/macro/physical/contracts/index.js` · freezeValue / getPhysicalContractEntryPoints
- `js/worldgen/macro/physical/debug/index.js` · freezeValue / getPhysicalDebugEntryPoints
- `js/worldgen/macro/physical/generators/index.js` · freezeValue / getPhysicalGeneratorEntryPoints
- `js/worldgen/macro/physical/index.js` · freezeValue / getPhysicalLayerEntryPoints
- `js/worldgen/macro/region-contracts.js` · assertMacroRouteRecord / assertStrategicRegionRecord
- `js/worldgen/macro/seed-constraint-bounds.js` · createDefaultPhase1SeedConstraints / normalizePhase1SeedConstraints
- `js/worldgen/macro/shared.js` · getPipelineStepDescriptors / getExpectedPipelineStepIds
- `js/worldgen/macro/validation-report-builder.js` · buildMacroValidationReport
