# admission.js

Код — `js/worldgen/foundation/admission.js`
Раздел — [[foundation]]

## Точки входа
- `measureAdmission({ surface, regional, topology, geography: g, geographyAdmission }, admissionVersion = version)` — измеряет сушу, острова, высадки и связность по физическим входам. Возвращает запись допуска с eligible и reasons.
- `consistent(row)` — возвращает boolean, проверяя, воспроизводится ли решение из сохранённых измерений. Потребитель — [[code/js/worldgen/foundation/retry|retry.js]].

`worldgenAdmission.version`, `worldgenAdmission.assertVersion`, `worldgenAdmission.consistent`, `worldgenAdmission.measureAdmission`, `worldgenAdmission.historical`, `worldgenAdmission.measureIslands`, `worldgenAdmission.surveyExtent`, `worldgenAdmission.evaluate`

## Читает
- [[code/js/worldgen/macro/regional-archipelago-islands|worldgen/macro/regional-archipelago-islands.js]] · `worldgenMacro.validateRegionalIslandSurface`, `worldgenMacro.extractRegionalArchipelagoIslands`
- [[code/js/worldgen/macro/coastal-access-topology|worldgen/macro/coastal-access-topology.js]] · `worldgenMacro.forEachCardinalNeighbor`
- [[code/js/worldgen/macro/continental-crust|worldgen/macro/continental-crust.js]] · `worldgenMacro.publishContinentalCrust`
- [[code/js/worldgen/macro/continental-shoreline|worldgen/macro/continental-shoreline.js]] · `worldgenMacro.getContinentMinimumSize`
- [[code/js/worldgen/macro/regional-archipelago-surface|worldgen/macro/regional-archipelago-surface.js]] · `worldgenMacro.decodeRegionalElevation`
- [[code/js/worldgen/macro/regional-archipelago-water|worldgen/macro/regional-archipelago-water.js]] · `worldgenMacro.indexRegionalOpenWater`

## Где используется
- [[code/js/worldgen/foundation/index|worldgen/foundation/index.js]] · `worldgenAdmission.version`, `worldgenAdmission.assertVersion`, `worldgenAdmission.measureAdmission` и ещё 1
- [[code/js/worldgen/foundation/selection|worldgen/foundation/selection.js]] · `worldgenAdmission.version`, `worldgenAdmission.assertVersion`
- [[code/js/worldgen/foundation/retry|worldgen/foundation/retry.js]] · `worldgenAdmission.consistent`
