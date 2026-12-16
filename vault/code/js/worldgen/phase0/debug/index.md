# index.js

Код — `js/worldgen/phase0/debug/index.js` · загрузка через `index.html`
Раздел — [[phase0]]

## Точки входа
`worldgenPhase0.getPhase0DebugArtifactKinds`, `worldgenPhase0.buildPhase0JsonSnapshotExport`, `worldgenPhase0.buildPhase0DebugSummaryExport`, `worldgenPhase0.buildPhase0DebugArtifactBundle`, `worldgenPhase0.buildPhase0MarkdownSummary`, `worldgenPhase0.serializePhase0JsonSnapshot`

## Читает
- [[code/js/worldgen/phase0/shared|worldgen/phase0/shared.js]] · `worldgenPhase0.phaseId`, `worldgenPhase0.phaseVersion`, `worldgenPhase0.registerModule`
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.assemblePhase0Bundle`
- [[code/js/worldgen/phase0/subseed-deriver|worldgen/phase0/subseed-deriver.js]] · `worldgenPhase0.getPhaseSubSeedNamespaceRegistry`
- [[code/js/worldgen/phase0/validation|worldgen/phase0/validation.js]] · `worldgenPhase0.buildPhase0ValidationReport`
- [[code/js/worldgen/phase0/world-profile-synthesizer|worldgen/phase0/world-profile-synthesizer.js]] · `worldgenPhase0.getWorldSeedProfileAxisFieldIds`

## Где используется
Прямых ссылок из других файлов в карте нет.
