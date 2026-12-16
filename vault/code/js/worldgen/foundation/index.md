# index.js

Код — `js/worldgen/foundation/index.js`
Раздел — [[foundation]]

## Точки входа
`worldgenFoundation.defaultGenerationVersion`, `worldgenFoundation.runWorldGenFoundation`, `worldgenFoundation.importWorldGenFoundation`, `worldgenFoundation.assessWorldSeed`, `worldgenFoundation.selectWorld`, `worldgenFoundation.generationVersions`, `worldgenFoundation.retryPolicy`

## Читает
- [[code/js/worldgen/foundation/admission|worldgen/foundation/admission.js]] · `worldgenAdmission.version`, `worldgenAdmission.assertVersion`, `worldgenAdmission.measureAdmission` и ещё 1
- [[code/js/worldgen/foundation/retry|worldgen/foundation/retry.js]] · `worldgenRetry.measureRejection`, `worldgenRetry.classifyPhase1`, `worldgenRetry.classifyPhase2` и ещё 1
- [[code/js/worldgen/foundation/selection|worldgen/foundation/selection.js]] · `worldgenSelection.freeze`, `worldgenSelection.createSelector`

## Где используется
- [[code/js/worldgen/foundation/selection|worldgen/foundation/selection.js]] · `worldgenFoundation.defaultGenerationVersion`
