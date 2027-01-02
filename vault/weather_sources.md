# Источники погоды

[Область опоры](../docs/context/review/phase2-lab/WINDOW_SCOPE.md) · `root_window_audit.py:extract` → `root_window_effects.cjs:run` сверяют календарь, длительности, профили и сводки. [[phase2_handoff]]

[Четыре опасности](../docs/context/review/phase2-lab/HAZARD_CHANNELS.md) · `hazard_owner.cjs:prepare` → `hazard_engine.cjs:run`, `joined_axes.cjs:verify` · адресный напор W4, совместное сравнение только в агрегате и диагностике. [[phase2]]

[События года](../docs/context/review/phase2-lab/STORM_TRANSFER.md) · `storm_evidence.py:project` → `storm_owner.cjs:measured,bind,prepare` → [[phase2]].
[Время пути](../docs/context/review/phase2-lab/NAVIGATION.md) · `navigation_support.py:write` → [[transport]].
[Частота при заданном состоянии](../docs/context/review/phase2-lab/WIND_RATES.md) · `wind_rates.py:threshold_edges,expectation` → `wind_rate_worlds.py:test`. Нет события, нет массы и нет опоры проверять раздельно. WX-1 → [[phase2]].

[Ветер по адресам](../docs/context/review/phase2-lab/WIND_ADDRESSES.md) · `docs/context/review/phase2-lab/wind_addresses.py:groups` → `wind_partition.py:test` → `wind_binding.cjs:load` читает источник из `weather_read.cjs:source`. `wind_record_checks.cjs` проверяет климат, рельеф, моря, водосборы и ложное совпадение по морю. → [[phase2]]

[Пересечения](../docs/context/review/phase2-lab/WIND_TIMING.md) · `docs/context/review/phase2-lab/wind_pulse.py:calculate,metrics` → `wind_series_owner.py:one`. Возврат требует полного прошлого. Редкие начала отличать от нарастания фонового напора.

[Прямая опора](../docs/context/review/phase2-lab/WIND_NEIGHBORS.md) · `docs/context/review/phase2-lab/wind_neighbors.py` → `Support.query`, `links`, `run`. Удалённость и выход из диапазона группы независимы. Следующий контроль `WIND_TIMING_PLAN.md`.

[Общая сетка](../docs/context/review/phase2-lab/WIND_AREA.md) · `docs/context/review/phase2-lab/wind_area.py:mapping, project, differences` измеряют пересечения на шве и полюсах. `wind_area.py:run` сверяет каскадные и прямые измерения.

[Приборы и перенос](../docs/context/review/phase2-lab/WIND_GAUGES.md) · `docs/context/review/phase2-lab/wind_gauges.py:gauges, stats` сравнивают широтную опору с архивом. `wind_gauge_fit.py:train, check, test` сверяют три изолированных варианта. Числа для редких событий требуют проверки.

[Ветер на пути](../docs/context/review/phase2-lab/WIND_LINES.md) · `docs/context/review/phase2-lab/` → `wind_sphere.py:series,events`, `wind_lines.py:aggregate,measured`, `wind_overlap_tests.py`. На входе фактические часы всей линии из [[transport]]. Уточнение границ в `WIND_COMPAT_PLAN.md`.

[Память ветра](../docs/context/review/phase2-lab/WIND_MEMORY.md) · `docs/context/review/phase2-lab/` → `wind_memory.py:rank_law`, `memory_events.py:path,spatial`, `wind_material.py:fit`, `surface_events.py:sample,signal`. Временные стыки, поверхность и редкие превышения проверять раздельно. [[transport]]

`docs/context/review/phase2-lab/SPELLS.md` · `spell_library.py`, `spell_test.py`, `spell_events.py:episode,compare`. Длительность и соседство отдельны. Комбинация пика и фазы разрывает стык. Основа новой проверки в `MEMORY_PLAN.md`.

[Над морем и сушей](../docs/context/review/phase2-lab/WEATHER_RECORDS.md) · `docs/context/review/phase2-lab/` → `wind_parent.py:matched`, `weather_basin.py:geometry`, `weather_source.py:make`, `weather_owner.cjs:control,hazard`, `weather_records.cjs:linked`. Акватория и погодная нагрузка на суше измеряются раздельно. Переход в [[phase2]].

[Испарение и два слоя](../docs/context/review/phase2-lab/MARINE_COLUMN.md) · `docs/context/review/phase2-lab/marine_column.py:Marine`, `marine_verify.py:run`, `marine_energy.py:view`. [Годовой напор](../docs/context/review/phase2-lab/WIND_TRANSFER.md) · `wind_coverage.py:held` → `wind_bridge.py:trial`. [[phase2]]

[Пар по высоте](../docs/context/review/phase2-lab/COLUMN_TEST.md) · `humidity_support.inspect` сверяет опору, `profile_ratio.decompose` разделяет давление, `profile_holdout.accepted` проверяет коэффициент и независимый год. Быстро проверить через `python docs/context/review/phase2-lab/profile_check.py`. Общий запас здесь задан.

[Воздушный перенос до нагрузки и ритма](../docs/context/review/phase2-lab/ENVIRONMENT.md) · `docs/context/review/phase2-lab/environment_join.py` → `environment_scope.py` на часах конкретного варианта. Сверка адресов `environment_contrast.py` → [[phase2]].

[Ветер W4](../docs/context/review/phase2-lab/WIND_LOAD.md) · `docs/context/review/phase2-lab/wind_native.py` → `build`, `wind_clock.py` → `align`, `samples`, `wind_check.py` → `check`. Статистика пика, ряды и время открытой воды раздельны. Ограничения переноса см. `transfer_audit.py`.

[Пар и время](../docs/context/review/phase2-lab/VAPOUR_SILL.md) · `docs/context/review/phase2-lab/condensable.py` → `ProfileFlow.transfer`, `duration.py` → `Measure`, `physical_access.py` → `rebuild`. Для проверки записей `python "$I/sill_check.py"`, локальные массивы проверяются с аргументом `"$O"`. [[phase2]]

[Переход склона](../docs/context/review/phase2-lab/AIR_TRANSIT.md) · `docs/context/review/phase2-lab/run_air.py:prepare` → `transit.py:MoistFlow` → `slope_work.py:Stratified` → `air_record.py:Witness`. Проверки в `air_verify.py`, превышение при насыщении в `profile_capacity.py`.

[Связность W3](../docs/context/review/phase2-lab/SYNOPTIC.md) · `docs/context/review/phase2-lab/synoptic_cov.py:signals` → `wind3.py:quantiles,audit`. 2018 через `wind_year.py:verify`. Доказаны разные границы для 17,2 и 24,5 м/с. `lift.py:report`, `sill_air.py:run` — пределы переноса на гребне. [[phase2]]

[Границы переноса](../docs/context/review/phase2-lab/ATMOSPHERIC_SUPPORT.md) · `docs/context/review/phase2-lab/column_support.py:layers,survey` считает диапазон массы пара. `precipitation.py:world` проверяет пространственную концентрацию и баланс.

[W2](../docs/context/review/phase2-lab/REANALYSIS.md) · `docs/context/review/phase2-lab/arco.py:field` и `ice.py:centres` → `blocks.py:make` → `wind2.py:evaluate,coherence`. W1 в `wind_analogues.py`. Оба метода исключены из экспорта. [[phase2]]

[Постановка и разделение](../docs/context/review/phase2-lab/WEATHER.md) · [[climate]] · [[phase2]] · [[water_cycle]]

## Наблюдение

В каталоге `docs/context/review/phase2-lab/` использовать следующие точки входа.

- `forcing.py:support` проверяет пределы конвекции и поток на сохранённых столбах.
- `buoys.py:fetch` сохраняет годовой ряд NDBC в рабочий каталог. Манифесты `evidence/buoys.json`, `evidence/extra.json`. Повторная загрузка нужна только при отсутствии исходников.
- `marine_observations.py:load` проверяет подпись, единицы и время.
- `usable` различает полноту входов, наличие температур воды и воздуха, применимость жидкой ветви.
- `runs` отделяет эпизоды от порывов, учитывает оба края и пропуски.
- `wind-receipt.py:receipt` сводит основные ряды отдельно от отложенных.

Нет автоматического перехода от регистрации ветра к шторму в мире. Не заполнять пропуски нулями.
