# field-helpers.js

Код — `js/worldgen/macro/field-helpers.js` · загрузка через `index.html`
Раздел — [[fields]]

## Точки входа
`worldgenMacro.normalizeFieldRange`, `worldgenMacro.clampFieldValue`, `worldgenMacro.lerpFieldValue`, `worldgenMacro.inverseLerpFieldValue`, `worldgenMacro.getFieldHelperDescriptor`, `worldgenMacro.normalizeFieldSampleMode`, `worldgenMacro.normalizeFieldEdgeMode`, `worldgenMacro.bilinearInterpolateFieldValue`

## Читает
- [[code/js/worldgen/macro/shared|worldgen/macro/shared.js]] · `worldgenMacro.registerModule`

## Где используется
- [[code/js/worldgen/phase2/normalization|worldgen/phase2/normalization.js]] · `worldgenMacro.normalizeFieldRange`, `worldgenMacro.clampFieldValue`, `worldgenMacro.inverseLerpFieldValue` и ещё 1
- [[code/js/worldgen/macro/biome-envelope-helper|worldgen/macro/biome-envelope-helper.js]] · `worldgenMacro.clampFieldValue`
- [[code/js/worldgen/phase2/debug/index|worldgen/phase2/debug/index.js]] · `worldgenMacro.normalizeFieldRange`
