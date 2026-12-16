# shared.js

Код — `js/worldgen/phase0/shared.js` · загрузка через `index.html`
Раздел — [[phase0]]

## Точки входа
`worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`, `worldgenPhase0.normalizeSeed`, `worldgenPhase0.phaseVersion`, `worldgenPhase0.phaseId`, `worldgenPhase0.getRegisteredModules`, `worldgenPhase0.getPipelineStepDescriptors`, `worldgenPhase0.getExpectedPipelineStepIds`, `worldgenPhase0._moduleRegistry`, `worldgenPhase0._pipelineRegistry` и ещё 3

## Читает
Прямых ссылок на другие файлы в карте нет.

## Где используется · показано 10 из 12
- [[code/js/worldgen/phase0/master-seed-generator|worldgen/phase0/master-seed-generator.js]] · `worldgenPhase0.normalizeSeed`, `worldgenPhase0.getRegisteredModules`, `worldgenPhase0.getPipelineStepDescriptors` и ещё 5
- [[code/js/worldgen/phase0/deterministic-rng|worldgen/phase0/deterministic-rng.js]] · `worldgenPhase0.normalizeSeed`, `worldgenPhase0.phaseId`, `worldgenPhase0.phaseVersion` и ещё 2
- [[code/js/worldgen/phase0/adapters/index|worldgen/phase0/adapters/index.js]] · `worldgenPhase0.phaseId`, `worldgenPhase0.phaseVersion`, `worldgenPhase0.registerModule`
- [[code/js/worldgen/phase0/contracts|worldgen/phase0/contracts.js]] · `worldgenPhase0.phaseVersion`, `worldgenPhase0.normalizeSeed`, `worldgenPhase0.registerModule`
- [[code/js/worldgen/phase0/debug/index|worldgen/phase0/debug/index.js]] · `worldgenPhase0.phaseId`, `worldgenPhase0.phaseVersion`, `worldgenPhase0.registerModule`
- [[code/js/worldgen/phase0/subseed-deriver|worldgen/phase0/subseed-deriver.js]] · `worldgenPhase0.normalizeSeed`, `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`
- [[code/js/worldgen/phase0/world-profile-synthesizer|worldgen/phase0/world-profile-synthesizer.js]] · `worldgenPhase0.normalizeSeed`, `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`
- [[code/js/worldgen/phase0/derived-tendencies|worldgen/phase0/derived-tendencies.js]] · `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`
- [[code/js/worldgen/phase0/validation|worldgen/phase0/validation.js]] · `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`
- [[code/js/worldgen/phase0/world-tone-synthesizer|worldgen/phase0/world-tone-synthesizer.js]] · `worldgenPhase0.registerModule`, `worldgenPhase0.registerPipelineStep`

Неоднозначные имена — `worldgen.phase0`.
