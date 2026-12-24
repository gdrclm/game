# macro-validation-and-rebalance.js

`worldgenMacro.validateMacroReportForDownstream(report)` проверяет контракт, блокировки и пороги производителя на входе [[phase2]]. Для проверки самого измерения нужен повторный расчёт.

Код — `js/worldgen/macro/macro-validation-and-rebalance.js` · загрузка через `index.html`
Раздел — [[macro]]

## Точки входа
`worldgenMacro.validateAndRebalanceMacroWorld`, `worldgenMacro.getMacroValidationAndRebalanceDescriptor`, `worldgenMacro.getMacroValidationAndRebalanceInputContract`, `worldgenMacro.getMacroValidationAndRebalanceOutputContract`, `worldgenMacro.describeMacroValidationDependencyAvailability`, `worldgenMacro.replayMacroValidation`

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.phaseVersion`, `worldgenMacro.normalizeSeed`, `worldgenMacro.registerModule` и ещё 1
- [[code/js/worldgen/macro/contracts|worldgen/macro/contracts.js]] · `worldgenMacro.createValidationReportSkeleton`

## Где используется
- [[code/js/worldgen/macro/macro-geography-generator|worldgen/macro/macro-geography-generator.js]] · `worldgenMacro.validateAndRebalanceMacroWorld`
- [[code/js/worldgen/macro/macro-geography-package-builder|worldgen/macro/macro-geography-package-builder.js]] · `worldgenMacro.validateAndRebalanceMacroWorld`
- [[code/js/worldgen/macro/macro-layer/analyzers/index|worldgen/macro/macro-layer/analyzers/index.js]] · `worldgenMacro.validateAndRebalanceMacroWorld`
