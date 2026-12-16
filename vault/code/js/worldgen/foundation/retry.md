# retry.js

Код — `js/worldgen/foundation/retry.js`
Раздел — [[foundation]]

## Точки входа
- `canRetry(row)` — принимает запись попытки и возвращает boolean. Проверяет версию, целостность допуска и доказательства отказа соответствующей фазы. [[code/js/worldgen/foundation/selection|selection.js]] использует результат для продолжения или остановки.

`worldgenRetry.version`, `worldgenRetry.measureRejection`, `worldgenRetry.classifyPhase1`, `worldgenRetry.classifyPhase2`, `worldgenRetry.canRetry`

## Читает
- [[code/js/worldgen/foundation/admission|worldgen/foundation/admission.js]] · `worldgenAdmission.consistent`

## Где используется
- [[code/js/worldgen/foundation/index|worldgen/foundation/index.js]] · `worldgenRetry.measureRejection`, `worldgenRetry.classifyPhase1`, `worldgenRetry.classifyPhase2` и ещё 1
- [[code/js/worldgen/foundation/selection|worldgen/foundation/selection.js]] · `worldgenRetry.version`, `worldgenRetry.canRetry`
