# region-contracts.js

Код — `js/worldgen/macro/region-contracts.js` · загрузка через `index.html`
Раздел — [[macro]]

## Точки входа
`worldgenMacro.getRegionContractRegistry`, `worldgenMacro.createRiverBasinRecordSkeleton`, `worldgenMacro.createClimateBandRecordSkeleton`, `worldgenMacro.getPlateRecordContract`, `worldgenMacro.getContinentRecordContract`, `worldgenMacro.getSeaRegionRecordContract`, `worldgenMacro.getMountainSystemRecordContract`, `worldgenMacro.getVolcanicZoneRecordContract`, `worldgenMacro.getRiverBasinRecordContract`, `worldgenMacro.getClimateBandRecordContract` и ещё 40

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.todoContractedCode`, `worldgenMacro.phaseVersion`, `worldgenMacro.registerModule`
- [[code/js/worldgen/macro/marine-climate-source|worldgen/macro/marine-climate-source.js]] · `worldgenMacro.validMarineClimateRecord`

## Где используется · показано 10 из 13
- [[code/js/worldgen/macro/physical/contracts/index|worldgen/macro/physical/contracts/index.js]] · `worldgenMacro.getPlateRecordContract`, `worldgenMacro.getContinentRecordContract`, `worldgenMacro.getSeaRegionRecordContract` и ещё 5
- [[code/js/worldgen/macro/macro-layer/contracts/index|worldgen/macro/macro-layer/contracts/index.js]] · `worldgenMacro.getArchipelagoRegionRecordContract`, `worldgenMacro.getChokepointRecordContract`, `worldgenMacro.getMacroRouteRecordContract` и ещё 1
- [[code/js/worldgen/macro/chokepoint-analyzer|worldgen/macro/chokepoint-analyzer.js]] · `worldgenMacro.createChokepointRecordSkeleton`, `worldgenMacro.validateChokepointRecord`
- [[code/js/worldgen/macro/climate-envelope-generator|worldgen/macro/climate-envelope-generator.js]] · `worldgenMacro.createClimateBandRecordSkeleton`, `worldgenMacro.assertClimateBandRecord`
- [[code/js/worldgen/macro/hydrosphere-generator|worldgen/macro/hydrosphere-generator.js]] · `worldgenMacro.createSeaRegionRecordSkeleton`, `worldgenMacro.createRiverBasinRecordSkeleton`
- [[code/js/worldgen/macro/macro-types|worldgen/macro/macro-types.js]] · `worldgenMacro.getRegionContractRegistry`, `worldgenMacro.getRegionRecordEntryPoints`
- [[code/js/worldgen/macro/relief-elevation-generator|worldgen/macro/relief-elevation-generator.js]] · `worldgenMacro.createContinentRecordSkeleton`, `worldgenMacro.createReliefRegionRecordSkeleton`
- [[code/js/worldgen/macro/river-system-generator|worldgen/macro/river-system-generator.js]] · `worldgenMacro.createRiverBasinRecordSkeleton`, `worldgenMacro.validateRiverBasinRecord`
- [[code/js/worldgen/macro/tectonic-skeleton-generator|worldgen/macro/tectonic-skeleton-generator.js]] · `worldgenMacro.createPlateRecordSkeleton`, `worldgenMacro.createMountainSystemRecordSkeleton`
- [[code/js/worldgen/macro/archipelago-significance-generator|worldgen/macro/archipelago-significance-generator.js]] · `worldgenMacro.createArchipelagoRegionRecordSkeleton`
