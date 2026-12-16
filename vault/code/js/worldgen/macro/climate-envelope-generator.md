# climate-envelope-generator.js

Код — `js/worldgen/macro/climate-envelope-generator.js` · загрузка через `index.html`
Раздел — [[climate]]

## Точки входа
- `generateClimateEnvelope(input = {})` — получает seed, границы мира и контекст физических стадий. Возвращает климатические outputs.fields и outputs.records вместе с промежуточными результатами.
- `createClimateEnvelopePipeline(input = {})` — собирает климатический пакет. Правила повторного использования стадий находятся в [[code/js/worldgen/macro/macro-geography-generator|macro-geography-generator.js]].

`worldgenMacro.getClimateEnvelopeGeneratorDescriptor`, `worldgenMacro.describeIsolatedInlandWater`, `worldgenMacro.generateClimateEnvelope`, `worldgenMacro.getClimateEnvelopeInputContract`, `worldgenMacro.getClimateEnvelopeOutputContract`, `worldgenMacro.getLatitudeBandBaselineFieldContract`, `worldgenMacro.getPrevailingWindFieldContract`, `worldgenMacro.getHumidityTransportFieldContract`, `worldgenMacro.getTemperatureColdLoadFieldContract`, `worldgenMacro.getStormCorridorFieldContract` и ещё 27

## Внутренние функции для [[procedural|опыта 06-A2-L]]

- `materializeHumidityTransportFields(input,baseFields)` читает теплоту, ветер, океаническую связность, шельф и морское проникновение. Возвращает перенос и влажность до тени. Четыре пробы читают мощности источников.
- `materializeRainShadowEffect(input,baseFields)` читает шесть наветренных барьеров, вводит тень и местную прибавку. Возвращает rainShadowEffect и скорректированный wetnessField.
- [Повтор и отрицательные контроли](../../../../../docs/context/review/humidity/README.md). Измерения хранятся вне игровых пакетов.

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.phaseVersion`, `worldgenMacro.normalizeSeed`, `worldgenMacro.phaseId` и ещё 2
- [[code/js/worldgen/macro/deterministic-rng|worldgen/macro/deterministic-rng.js]] · `worldgenMacro.buildMacroSubSeedNamespace`, `worldgenMacro.deriveMacroSubSeed`
- [[code/js/worldgen/macro/region-contracts|worldgen/macro/region-contracts.js]] · `worldgenMacro.createClimateBandRecordSkeleton`, `worldgenMacro.assertClimateBandRecord`
- [[code/js/worldgen/macro/biome-envelope-helper|worldgen/macro/biome-envelope-helper.js]] · `worldgenMacro.generateBiomeEnvelopeClassification`

## Где используется
- [[code/js/worldgen/macro/physical/generators/index|worldgen/macro/physical/generators/index.js]] · `worldgenMacro.getClimateEnvelopeGeneratorDescriptor`, `worldgenMacro.generateClimateEnvelope`
- [[code/js/worldgen/macro/macro-geography-package-builder|worldgen/macro/macro-geography-package-builder.js]] · `worldgenMacro.describeIsolatedInlandWater`

Неоднозначные имена — `worldgenMacro.buildFieldDebugArtifact`.
