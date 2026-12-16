# selection.js

Код — `js/worldgen/foundation/selection.js`
Раздел — [[foundation]]

## Точки входа
`worldgenSelection.createSelector`, `worldgenSelection.freeze`, `worldgenSelection.candidate`

## Читает
- [[code/js/worldgen/foundation/admission|worldgen/foundation/admission.js]] · `worldgenAdmission.version`, `worldgenAdmission.assertVersion`
- [[code/js/worldgen/foundation/retry|worldgen/foundation/retry.js]] · `worldgenRetry.version`, `worldgenRetry.canRetry`
- [[code/js/worldgen/foundation/index|worldgen/foundation/index.js]] · `worldgenFoundation.defaultGenerationVersion`
- [[code/js/worldgen/phase0/causal-streams|worldgen/phase0/causal-streams.js]] · `worldgenPhase0.causalStreams`

## Где используется
- [[code/js/worldgen/foundation/index|worldgen/foundation/index.js]] · `worldgenSelection.freeze`, `worldgenSelection.createSelector`
