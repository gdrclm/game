# climate

[Чувствительность Atlas-5](../docs/context/FOUNDATION_ATLAS_5.md) · `trace5.py:measure` локализует изменения массы, выпадения и конденсации вне экваториальной полосы. [[water_cycle]] → [[phase2]].

[[water_cycle|Atlas-5]] · `sensitivity5.py:contrasts` разделяет форму и шаг. `season_end` восстанавливает конечную температуру. Для путей проверять часы наблюдения. [Сравнение](../docs/context/review/atlas5/CALENDAR.md).

Связь с [[phase2]] · `docs/context/review/atlas5/verify5.py:compare` проверяет баланс, происхождение и эпизоды. `measure5.py:payload` сохраняет серии каждого реального покрытия. Числа и доли проверяются раздельно.

[Atlas-5](../docs/context/review/atlas5/PLAN.md) · `docs/context/review/atlas5/calendar5.py:weights` и `Schedule.step` вычисляют календарь при неизменном давлении. `checks5.py:restore_span` возвращает исходное состояние. Переход к [[water_cycle]].

Связь с [[phase2]] в Atlas-4 — `docs/context/review/atlas4/bands4.py` и `bands4.cjs`. Обратные скачки при смене имени проверяет `contract4.cjs`. Влажность, дефицит и шторм имеют разные опоры.

[[water_cycle|Atlas-4]] · `docs/context/review/atlas4/exchange4.py` — profile, Overturn, Snow и Clock. `climate_controls.py:checks` — локальные профили и отрицательные контроли. `proof4.py:events` независимо восстанавливает превышения из битовых рядов. Временной артефакт подтверждён, см. `phaseclock.py:restore`, `window` и [сравнение](../docs/context/review/atlas4/evidence/phaseclock.json). Наблюдение не даёт частоты штормов.

[[water_cycle|Atlas-3]] · Лаборатория `docs/context/review/atlas3/`. `convective.py` · onset и Moist.advance. `experiments.py` · strip и climate. `episodes.py` проверяет длительность активности, не число штормов.

[[water_cycle|Atlas-2]] · Лаборатория `docs/context/review/atlas2/`. `weather.py` · atmosphere, transfer, integrate. `weather_check.py` проверяет профиль. `band.py` сравнивает сетки в одной полосе.

[[water_cycle|Лаборатория B → C → D]] · [Результат](../docs/context/FOUNDATION_WATER_CYCLE.md). Четыре входа L, 12 сезонов, два строгих экспорта. В игру не перенесено.

Гидрология, сток, климат, морская обработка и источники воды.

[[00_INDEX]] · [[procedural|Измерения переноса влаги 06-A2-L]] · [[geology]] · [[phase2]]

## Код и ориентиры

- [[code/js/worldgen/macro/biome-envelope-helper|worldgen/macro/biome-envelope-helper.js]] · `js/worldgen/macro/biome-envelope-helper.js` · getBiomeEnvelopeClassificationContract / getBiomeEnvelopeHelperDescriptor
- [[code/js/worldgen/macro/climate-envelope-generator|worldgen/macro/climate-envelope-generator.js]] · `js/worldgen/macro/climate-envelope-generator.js` · generateWetnessField / generateRainShadowEffect
- [[code/js/worldgen/macro/climate-pressure-generator|worldgen/macro/climate-pressure-generator.js]] · `js/worldgen/macro/climate-pressure-generator.js` · generateClimatePressure
- [[code/js/worldgen/macro/environmental-coverage|worldgen/macro/environmental-coverage.js]] · `js/worldgen/macro/environmental-coverage.js` · buildEnvironmentalCoverage / validateEnvironmentalCoverage
- [[code/js/worldgen/macro/final-drainage|worldgen/macro/final-drainage.js]] · `js/worldgen/macro/final-drainage.js` · routeSurfaceDrainage / buildFinalDrainage
- [[code/js/worldgen/macro/hydrosphere-generator|worldgen/macro/hydrosphere-generator.js]] · `js/worldgen/macro/hydrosphere-generator.js` · createHydrospherePipeline / generateHydrosphere
- [[code/js/worldgen/macro/local-water|worldgen/macro/local-water.js]] · `js/worldgen/macro/local-water.js` · validRetentionToSurfaceWater / validateDrainageCoverage
- [[code/js/worldgen/macro/marine-carving-generator|worldgen/macro/marine-carving-generator.js]] · `js/worldgen/macro/marine-carving-generator.js` · getCoastJaggednessControlledLandWaterMaskFieldContract / getCoastJaggednessControlSummaryContract
- [[code/js/worldgen/macro/marine-climate-source|worldgen/macro/marine-climate-source.js]] · `js/worldgen/macro/marine-climate-source.js` · validMarineClimateRecord / validateMarineClimateSources
- [[code/js/worldgen/macro/river-system-generator|worldgen/macro/river-system-generator.js]] · `js/worldgen/macro/river-system-generator.js` · generateHydrologyDebugExport / generateRiverSystem
