# index.js

`validateSourceReport` проверяет отчёт при приёме источника и `rootSupport`, с обязательным владельцем [[code/js/worldgen/macro/macro-validation-and-rebalance|Phase 1]].

Код — `js/worldgen/phase2/intake/index.js`
Раздел — [[phase2]]

## Точки входа
`worldgenPhase2.createPhase2InputBundle`, `worldgenPhase2.validatePhase2InputBundle`, `worldgenPhase2.assertPhase2InputBundle`, `worldgenPhase2.__contractFirstStubs`, `worldgenPhase2.intake`, `worldgenPhase2.getPhase2IntakeModuleStub`, `worldgenPhase2.getPhase2InputBundleContract`, `worldgenPhase2.getPhase2FilteredHandoffIntakeContract`, `worldgenPhase2.getPhase2RequiredMacroRootRecordKeys`, `worldgenPhase2.createFilteredPhase2HandoffIntake` и ещё 3

## Читает
- [[code/js/worldgen/macro/environmental-coverage|worldgen/macro/environmental-coverage.js]] · `worldgenMacro.validateEnvironmentalCoverage`
- [[code/js/worldgen/macro/marine-route-geometry|worldgen/macro/marine-route-geometry.js]] · `worldgenMacro.validateMarineRouteGeometry`
- [[code/js/worldgen/macro/regional-island-environment|worldgen/macro/regional-island-environment.js]] · `worldgenMacro.validateRegionalIslandEnvironment`
- [[code/js/worldgen/phase2/deterministic-rng|worldgen/phase2/deterministic-rng.js]] · `worldgenPhase2.resolvePhase2SeedInput`
- [[code/js/worldgen/phase2/environmental-context|worldgen/phase2/environmental-context.js]] · `worldgenPhase2.measureReplenishmentReference`

## Где используется
- [[code/js/worldgen/phase2/binding/index|worldgen/phase2/binding/index.js]] · `worldgenPhase2.assertPhase2InputBundle`
- [[code/js/worldgen/phase2/orchestration/index|worldgen/phase2/orchestration/index.js]] · `worldgenPhase2.createPhase2InputBundle`
- [[code/js/worldgen/phase2/validation/index|worldgen/phase2/validation/index.js]] · `worldgenPhase2.validatePhase2InputBundle`

Неоднозначные имена — `worldgenPhase2.__contractFirstStubs`.
