# geology

[Подача магмы](../docs/context/review/phase2-lab/GEOLOGICAL_ROOT.md) · `docs/context/review/phase2-lab/solid_source.py:generate` → `material_share.py:shares` → `../atlas4/crust.py:assemble`. `ground.py:subset` и `ground.cjs:records` проверяют четыре коллекции. Океаническая доля переносится напрямую, без вычитания. [[macro]]

Случаи A/20995 и B/20930 — [карты, с. 5](../docs/context/review/atlas4/atlas.pdf). Следующая проверка — материальные координаты жёсткого переноса.

[[water_cycle|Atlas-4]] · `docs/context/review/atlas4/` · `seeds.py` и `core.cjs` дают исходные данные для произвольного uint32. `crust.py` → `processes.py` · перенос, питание и берег. [Проверка](../docs/context/review/atlas4/CHECKPOINT.md).
- `docs/context/review/atlas4/kinship.py` · split, submarine, discharge и mountain_systems. Регрессия 20995 в `check_identity.py`. Отделять перенос растровых средних от деформации.

[[water_cycle|Atlas-3]] · Лаборатория `docs/context/review/atlas3/`. `heritage.py` · birth и build. `ancestors.py` проверяет бюджет и вращение. `identity.py` · split и ranges. Не назначать родство по соседству.

[[water_cycle|Atlas-2]] · Лаборатория `docs/context/review/atlas2/`. `geology.py` · build, transfer и solve. `region.py` · refine сохраняет знак и объём при 8×8. Контроль стыка 81/174 в `geology_check.py`.

Плиты, кора, рельеф, поднятие и независимый уровень воды.

[[00_INDEX]] · [[procedural|Опыт 06-A2-L]] · [[climate]] · [[islands]] · [[provinces|Опыт 06-A2-K]]

## Код и ориентиры

- [[code/js/worldgen/macro/continental-cohesion-analyzer|worldgen/macro/continental-cohesion-analyzer.js]] · `js/worldgen/macro/continental-cohesion-analyzer.js` · getContinentalCohesionOutputContract / analyzeContinentalCohesion
- [[code/js/worldgen/macro/continental-crust|worldgen/macro/continental-crust.js]] · `js/worldgen/macro/continental-crust.js` · evaluateContinentalCrust / validateContinentalCrust
- [[code/js/worldgen/macro/continental-shoreline|worldgen/macro/continental-shoreline.js]] · `js/worldgen/macro/continental-shoreline.js` · inspectLevel / resolveSupportedChain
- [[code/js/worldgen/macro/crust-relief-response|worldgen/macro/crust-relief-response.js]] · `js/worldgen/macro/crust-relief-response.js` · describeCrustReliefResponse / validateCrustReliefResponse
- [[code/js/worldgen/macro/final-terrain|worldgen/macro/final-terrain.js]] · `js/worldgen/macro/final-terrain.js` · oceanForm / buildFinalTerrain
- [[code/js/worldgen/macro/finite-contact|worldgen/macro/finite-contact.js]] · `js/worldgen/macro/finite-contact.js` · finiteContactWeight / primitive
- [[code/js/worldgen/macro/hotspot-drift-trace|worldgen/macro/hotspot-drift-trace.js]] · `js/worldgen/macro/hotspot-drift-trace.js` · bendHotspotTrack
- [[code/js/worldgen/macro/independent-water-datum|worldgen/macro/independent-water-datum.js]] · `js/worldgen/macro/independent-water-datum.js` · visit / buildIndependentShoreline
- [[code/js/worldgen/macro/offshore-elevation|worldgen/macro/offshore-elevation.js]] · `js/worldgen/macro/offshore-elevation.js` · raiseOffshoreHotspotChain / depositInheritedHotspotChain
- [[code/js/worldgen/macro/relief-elevation-generator|worldgen/macro/relief-elevation-generator.js]] · `js/worldgen/macro/relief-elevation-generator.js` · generateReliefElevation / getReliefElevationGeneratorDescriptor
- [[code/js/worldgen/macro/tectonic-skeleton-generator|worldgen/macro/tectonic-skeleton-generator.js]] · `js/worldgen/macro/tectonic-skeleton-generator.js` · generateContactDeformationTectonicSkeleton / getTectonicSkeletonGeneratorDescriptor
