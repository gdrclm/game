# macro

[Уклон и выбор выхода](../docs/context/review/phase2-lab/REGIONAL_BEARING.md) · `regional_bearing.py:study` → `bearing_source.py:measure, anchor` → `bearing_cost.cjs:get` и `bearing_paths.py:assess`. Уклон измеряется на исходном пролёте, длина пути по точным адресам. [[phase2]]

[Ветви и устья](../docs/context/review/phase2-lab/OUTLETS.md) · `coast_outlets.reach` → `coast_physics.build` → `opportunity.cjs:apply` в `docs/context/review/phase2-lab/`. [Пределы пяти компонент](../docs/context/review/phase2-lab/COAST_OPPORTUNITY.md) измерены отдельно от погодной нагрузки. Вход строителя `records.coastalOpportunityMap`.

[Берег, длина и время](../docs/context/review/phase2-lab/COAST_CLOCK.md) · `environment_shores.scan` → `approach_run.at_clock` → `coast_clock.sections`. Проверка `environment_coast_check.audit`. На стыке карт одной паре могут соответствовать две грани. Для конкретного маршрута сверяй его точки и время отдельно.

`js/worldgen/macro/contracts.js` → `validateMacroRecordCollections` сверяет значения и связи. Общий вызов из `foundation/record-references.js` и [[phase2]]. [Причина](../docs/context/review/phase2-lab/RECORD_BOUNDARY.md).

[Связность островов](../docs/context/review/phase2-lab/LOCAL_CONNECTIONS.md) · `docs/context/review/phase2-lab/local_water.py:geometry` → `alternative.py:explain` → `local_service.cjs:connect`. Временные окна 847 пар и 219 групп проверяет `local_check.py`. Обход между прежними высадками не меняет выбор стратегических терминалов.

[Морские связи](../docs/context/review/phase2-lab/MARINE_LINKS.md) · `docs/context/review/phase2-lab/open_water.py:physical` → `marine_links.py:bind` → `incidence.cjs:carriers`. Предварительное движение, погода, фактическое участие группы и срез пути раздельны.

[Проверенные входы](../docs/context/review/phase2-lab/GEOLOGICAL_ROOT.md) · `docs/context/review/phase2-lab/geophysical.py:derive` и `geological.cjs:project` для плит и вулканических зон. `ground.py:subset` читает lab-spherical-source-2. Старые измерения нельзя переносить по одному знаку высоты. [[geology]]

[Доступ по времени](../docs/context/review/phase2-lab/COAST_ACCESS.md) · `docs/context/review/phase2-lab/approach_run.py:calculate` → `approach.cpp:approach` → `approach_verify.py:inspect`. Высадка, иное тело и конкретная линия хранятся отдельно.

[Берега](../docs/context/review/phase2-lab/SHORES.md) · `docs/context/review/phase2-lab/shore_source.py:measured` → `shores.py:Mesh.distance,clusters` → `shore_join.py:ports,verify_ports,shape` → `locality.py:analysis`. Различать географию, пересечение A/B, доступ и роль. [[phase2]]

Сборка Phase 1, ограничения, пакет географии и его проверка.

[[00_INDEX]] · [[procedural|Опыт 06-A2-L]] · [[geology]] · [[fields]] · [[provinces|Опыт 06-A2-K]]

## Код и ориентиры

- [[code/js/worldgen/macro/contracts|worldgen/macro/contracts.js]] · `js/worldgen/macro/contracts.js` · validateMacroGeographyPackage / assertMacroGeographyPackage
- [[code/js/worldgen/macro/debug/index|worldgen/macro/debug/index.js]] · `js/worldgen/macro/debug/index.js` · buildFieldDebugArtifact / buildDebugArtifactBundle
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `js/worldgen/macro/deterministic-rng.js` · createRng / createChildRng
- [[code/js/worldgen/macro/index|worldgen/macro/index.js]] · `js/worldgen/macro/index.js` · getMacroEntryPoints
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `js/worldgen/macro/macro-geography-generator.js` · generateMacroGeographyPackage / getMacroGenerationScaffoldStatus
- [[code/js/worldgen/macro/macro-geography-package-builder|worldgen/macro/macro-geography-package-builder.js]] · `js/worldgen/macro/macro-geography-package-builder.js` · getMacroGeographyPackageBuilderInputContract / getMacroGeographyPackageBuilderOutputContract
- [[code/js/worldgen/macro/macro-layer/analyzers/index|worldgen/macro/macro-layer/analyzers/index.js]] · `js/worldgen/macro/macro-layer/analyzers/index.js` · freezeValue / getMacroLayerAnalyzerEntryPoints
- [[code/js/worldgen/macro/macro-layer/contracts/index|worldgen/macro/macro-layer/contracts/index.js]] · `js/worldgen/macro/macro-layer/contracts/index.js` · freezeValue / getMacroLayerContractEntryPoints
- [[code/js/worldgen/macro/macro-layer/debug/index|worldgen/macro/macro-layer/debug/index.js]] · `js/worldgen/macro/macro-layer/debug/index.js` · freezeValue / getMacroLayerDebugEntryPoints
- [[code/js/worldgen/macro/macro-layer/index|worldgen/macro/macro-layer/index.js]] · `js/worldgen/macro/macro-layer/index.js` · freezeValue / getMacroLayerEntryPoints
- [[code/js/worldgen/macro/macro-seed-profile|worldgen/macro/macro-seed-profile.js]] · `js/worldgen/macro/macro-seed-profile.js` · buildMacroSeedProfileDebugExport / getMacroSeedProfileContract
- [[code/js/worldgen/macro/macro-types|worldgen/macro/macro-types.js]] · `js/worldgen/macro/macro-types.js` · getMacroTypeRegistries / getMacroTypesApi
- [[code/js/worldgen/macro/macro-validation-and-rebalance|worldgen/macro/macro-validation-and-rebalance.js]] · `js/worldgen/macro/macro-validation-and-rebalance.js` · getMacroValidationAndRebalanceOutputContract / validateAndRebalanceMacroWorld
- [[code/js/worldgen/macro/master-constraints-intake|worldgen/macro/master-constraints-intake.js]] · `js/worldgen/macro/master-constraints-intake.js` · intakeMasterConstraints
- [[code/js/worldgen/macro/orchestration/index|worldgen/macro/orchestration/index.js]] · `js/worldgen/macro/orchestration/index.js` · freezeValue / getPhysicalMacroOrchestrationEntryPoints
- [[code/js/worldgen/macro/physical/contracts/index|worldgen/macro/physical/contracts/index.js]] · `js/worldgen/macro/physical/contracts/index.js` · freezeValue / getPhysicalContractEntryPoints
- [[code/js/worldgen/macro/physical/debug/index|worldgen/macro/physical/debug/index.js]] · `js/worldgen/macro/physical/debug/index.js` · freezeValue / getPhysicalDebugEntryPoints
- [[code/js/worldgen/macro/physical/generators/index|worldgen/macro/physical/generators/index.js]] · `js/worldgen/macro/physical/generators/index.js` · freezeValue / getPhysicalGeneratorEntryPoints
- [[code/js/worldgen/macro/physical/index|worldgen/macro/physical/index.js]] · `js/worldgen/macro/physical/index.js` · freezeValue / getPhysicalLayerEntryPoints
- [[code/js/worldgen/macro/region-contracts|worldgen/macro/region-contracts.js]] · `js/worldgen/macro/region-contracts.js` · assertMacroRouteRecord / assertStrategicRegionRecord
- [[code/js/worldgen/macro/seed-constraint-bounds|worldgen/macro/seed-constraint-bounds.js]] · `js/worldgen/macro/seed-constraint-bounds.js` · createDefaultPhase1SeedConstraints / normalizePhase1SeedConstraints
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `js/worldgen/macro/shared.js` · getPipelineStepDescriptors / getExpectedPipelineStepIds
- [[code/js/worldgen/macro/validation-report-builder|worldgen/macro/validation-report-builder.js]] · `js/worldgen/macro/validation-report-builder.js` · buildMacroValidationReport
