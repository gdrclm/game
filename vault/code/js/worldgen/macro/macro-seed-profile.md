# macro-seed-profile.js

Код — `js/worldgen/macro/macro-seed-profile.js` · загрузка через `index.html`
Раздел — [[macro]]

## Точки входа
`worldgenMacro.getMacroSeedProfileContract`, `worldgenMacro.ingestMacroSeedProfile`, `worldgenMacro.createMacroSeedProfileSnapshot`, `worldgenMacro.buildMacroSeedProfileDebugExport`, `worldgenMacro.assertMacroSeedProfile`, `worldgenMacro.getWorldSeedConstraintFieldIds`, `worldgenMacro.getMacroSeedTendencyFieldIds`, `worldgenMacro.getDefaultWorldSeedConstraintBounds`, `worldgenMacro.createDefaultWorldTendencies`, `worldgenMacro.createDefaultWorldSeedConstraints` и ещё 6

## Читает
- [[code/js/worldgen/macro/seed-constraint-bounds|worldgen/macro/seed-constraint-bounds.js]] · `worldgenMacro.getPhase1SeedConstraintFieldIds`, `worldgenMacro.getPhase1SeedConstraintDescriptor`, `worldgenMacro.getPhase1SeedConstraintBounds` и ещё 3
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.phaseVersion`, `worldgenMacro.normalizeSeed`, `worldgenMacro.phaseId` и ещё 1
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.buildMacroSubSeedNamespace`, `worldgenMacro.deriveMacroSubSeed`

## Где используется
- [[code/js/worldgen/macro/debug/index|worldgen/macro/debug/index.js]] · `worldgenMacro.createMacroSeedProfileSnapshot`, `worldgenMacro.buildMacroSeedProfileDebugExport`
- [[code/js/worldgen/macro/master-constraints-intake|worldgen/macro/master-constraints-intake.js]] · `worldgenMacro.ingestMacroSeedProfile`, `worldgenMacro.assertMacroSeedProfile`
- [[code/js/worldgen/macro/contracts|worldgen/macro/contracts.js]] · `worldgenMacro.getMacroSeedProfileContract`
