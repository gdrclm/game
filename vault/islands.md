# islands

Проверка опоры, формы, высадок и моря в `docs/context/review/atlas4/extent4.py:inspect`. Для [[geology]] проверка устойчивости пары 21168/21431 в `sensitivity4.py`. Связь между двумя малыми телами не удостоверяет стратегическую роль.

Региональная поверхность, острова, водные компоненты и среда.

[[00_INDEX]] · [[climate]] · [[transport]]

Atlas-4 в `docs/context/review/atlas4/`. Проверка signed по полному контуру — `regional4.py` и `regional4.cjs`. Интерьер по запросу — `sampling4.py`. Двойные грани — `patches4.py`. Ограничения в HANDOFF.md.

## Код и ориентиры

- [[code/js/worldgen/macro/archipelago-significance-generator|worldgen/macro/archipelago-significance-generator.js]] · `js/worldgen/macro/archipelago-significance-generator.js` · getArchipelagoSignificanceOutputContract / generateArchipelagoSignificance
- [[code/js/worldgen/macro/regional-archipelago-islands|worldgen/macro/regional-archipelago-islands.js]] · `js/worldgen/macro/regional-archipelago-islands.js` · extractRegionalArchipelagoIslands / validateRegionalIslandSurface
- [[code/js/worldgen/macro/regional-archipelago-surface|worldgen/macro/regional-archipelago-surface.js]] · `js/worldgen/macro/regional-archipelago-surface.js` · buildVentRaster / buildRegionalArchipelagoSurface
- [[code/js/worldgen/macro/regional-archipelago-water|worldgen/macro/regional-archipelago-water.js]] · `js/worldgen/macro/regional-archipelago-water.js` · measureRegionalCarrierCapacity / measureRegionalIslandEligibility
- [[code/js/worldgen/macro/regional-archipelago|worldgen/macro/regional-archipelago.js]] · `js/worldgen/macro/regional-archipelago.js` · bindRegionalArchipelago / validateRegionalArchipelago
- [[code/js/worldgen/macro/regional-island-environment|worldgen/macro/regional-island-environment.js]] · `js/worldgen/macro/regional-island-environment.js` · countIslandSeaLinks / validateRegionalIslandEnvironment
- [[code/js/worldgen/macro/regional-island-terrain|worldgen/macro/regional-island-terrain.js]] · `js/worldgen/macro/regional-island-terrain.js` · measureIslandPhysicalSetting / validateIslandPhysicalSetting
- [[code/js/worldgen/macro/regional-water-projection|worldgen/macro/regional-water-projection.js]] · `js/worldgen/macro/regional-water-projection.js` · crossesWater / allowsRegionalWaterStep
