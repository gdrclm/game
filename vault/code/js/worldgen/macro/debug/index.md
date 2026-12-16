# index.js

Код — `js/worldgen/macro/debug/index.js` · загрузка через `index.html`
Раздел — [[macro]]

## Точки входа
`worldgenMacro.buildDebugArtifactBundle`, `worldgenMacro.buildSeedProfileDebugArtifact`, `worldgenMacro.getDebugArtifactKinds`, `worldgenMacro.buildSeedProfileSnapshotArtifact`, `worldgenMacro.buildScalarFieldHeatmapDebugArtifact`, `worldgenMacro.buildDirectionalFieldVectorDebugArtifact`, `worldgenMacro.buildFieldDebugArtifact`

## Читает
- [[code/js/worldgen/macro/macro-seed-profile|worldgen/macro/macro-seed-profile.js]] · `worldgenMacro.createMacroSeedProfileSnapshot`, `worldgenMacro.buildMacroSeedProfileDebugExport`
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.createTodoContractedError`, `worldgenMacro.registerModule`
- [[code/js/worldgen/macro/directional-field-vector-export|worldgen/macro/directional-field-vector-export.js]] · `worldgenMacro.buildDirectionalFieldVectorArtifact`
- [[code/js/worldgen/macro/physical-world-debug-bundle|worldgen/macro/physical-world-debug-bundle.js]] · `worldgenMacro.buildPhysicalWorldDebugBundle`
- [[code/js/worldgen/macro/scalar-field-heatmap-export|worldgen/macro/scalar-field-heatmap-export.js]] · `worldgenMacro.buildScalarFieldHeatmapArtifact`

## Где используется
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `worldgenMacro.buildDebugArtifactBundle`
- [[code/js/worldgen/macro/macro-layer/debug/index|worldgen/macro/macro-layer/debug/index.js]] · `worldgenMacro.buildDebugArtifactBundle`
- [[code/js/worldgen/macro/physical/debug/index|worldgen/macro/physical/debug/index.js]] · `worldgenMacro.buildSeedProfileDebugArtifact`

Неоднозначные имена — `worldgenMacro.buildFieldDebugArtifact`.
