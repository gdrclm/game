# chokepoint-analyzer.js

Код — `js/worldgen/macro/chokepoint-analyzer.js` · загрузка через `index.html`
Раздел — [[transport]]

## Точки входа
`worldgenMacro.analyzeChokepoints`, `worldgenMacro.getChokepointAnalyzerDescriptor`, `worldgenMacro.getChokepointInputContract`, `worldgenMacro.getChokepointOutputContract`, `worldgenMacro.describeChokepointDependencyAvailability`

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.phaseVersion`, `worldgenMacro.registerModule`, `worldgenMacro.registerPipelineStep`
- [[code/js/worldgen/macro/region-contracts|worldgen/macro/region-contracts.js]] · `worldgenMacro.createChokepointRecordSkeleton`, `worldgenMacro.validateChokepointRecord`

## Где используется
- [[code/js/worldgen/macro/macro-layer/analyzers/index|worldgen/macro/macro-layer/analyzers/index.js]] · `worldgenMacro.analyzeChokepoints`
