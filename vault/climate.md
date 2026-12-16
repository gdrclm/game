# climate

**Активный Goal:** [B → C → D](../docs/context/06_A2_L_WATER_CYCLE_GOAL.md). Начать с консервативного переноса, затем термодинамика и сезонные резервуары. Диагностический стенд и исходные входы — [[procedural]].

Гидрология, сток, климат, морская обработка и источники воды.

[[00_INDEX]] · [[procedural|Измерения переноса влаги 06-A2-L]] · [[geology]] · [[phase2]]

## Код и ориентиры

- [[code/js/worldgen/macro/biome-envelope-helper|worldgen/macro/biome-envelope-helper.js]] · `js/worldgen/macro/biome-envelope-helper.js` · getBiomeEnvelopeClassificationContract / getBiomeEnvelopeHelperDescriptor
- [[code/js/worldgen/macro/climate-envelope-generator|worldgen/macro/climate-envelope-generator.js]] · `js/worldgen/macro/climate-envelope-generator.js` · generateWetnessField / generateRainShadowEffect
- [[code/js/worldgen/macro/climate-pressure-generator|worldgen/macro/climate-pressure-generator.js]] · `js/worldgen/macro/climate-pressure-generator.js` · generateClimatePressure
- [[code/js/worldgen/macro/environmental-coverage|worldgen/macro/environmental-coverage.js]] · `js/worldgen/macro/environmental-coverage.js` · buildEnvironmentalCoverage / validateEnvironmentalCoverage
- [[code/js/worldgen/macro/final-drainage|worldgen/macro/final-drainage.js]] · `js/worldgen/macro/final-drainage.js` · routeSurfaceDrainage / buildFinalDrainage
- [[code/js/worldgen/macro/hydrosphere-generator|worldgen/macro/hydrosphere-generator.js]] · `js/worldgen/macro/hydrosphere-generator.js` · createHydrospherePipeline / generateHydrosphere
- [[code/js/worldgen/macro/local-water|worldgen/macro/local-water.js]] · `js/worldgen/macro/local-water.js` · validRetentionToSurfaceWater / validateDrainageCoverage
- [[code/js/worldgen/macro/marine-carving-generator|worldgen/macro/marine-carving-generator.js]] · `js/worldgen/macro/marine-carving-generator.js` · getCoastJaggednessControlledLandWaterMaskFieldContract / getCoastJaggednessControlSummaryContract
- [[code/js/worldgen/macro/marine-climate-source|worldgen/macro/marine-climate-source.js]] · `js/worldgen/macro/marine-climate-source.js` · validMarineClimateRecord / validateMarineClimateSources
- [[code/js/worldgen/macro/river-system-generator|worldgen/macro/river-system-generator.js]] · `js/worldgen/macro/river-system-generator.js` · generateHydrologyDebugExport / generateRiverSystem
