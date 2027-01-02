# phase2
[[phase2_handoff|Участок и ячейка]] · [Проекция сфер](../docs/context/review/phase2-lab/ROOT_VIEW.md) · `root_projection.cjs:project` → `root_windows.cjs:ledger` → [[weather_sources]]. [Адреса возврата](../docs/context/review/phase2-lab/RECOVERY_ADDRESSES.md) · `recovery_addresses.cjs:run`. [Автономная поставка](../docs/context/review/phase2-lab/ROOT_AUTONOMY.md) · `root_clean.py:stage`. [Импорт](../docs/context/review/phase2-lab/ROOT_IMPORT.md) · `import_candidate.py:restore`, [допуск](../docs/context/review/phase2-lab/ROOT_ADMISSION.md) · `root_geography.py:material`, `root_admission.cjs:survey,classify`. [Запуск от seed](../docs/context/review/phase2-lab/ROOT_PIPELINE.md) — `run_candidate.py:execute` → `root_bound.cjs:boundFrom` → `root_engine.cjs:execute`. [T3 и отчёты](../docs/context/review/phase2-lab/ROOT_ADMISSION.md) · [Шлюзы](../docs/context/review/phase2-lab/GATES.md) · [Блокеры](../docs/context/review/phase2-lab/DEFECTS.md) · [Полные отчёты](../docs/context/review/phase2-lab/PROFILE_BASELINE.md) → [восстановление](../docs/context/review/phase2-lab/RECOVERY_FIRST.md) · `recovery_surface.py:project` → `recovery_source.cjs:build` → `recovery_engine.cjs:run`. · [Пересечения](../docs/context/review/phase2-lab/PROFILE_LOCAL.md) — `profile_space.cjs:load` и `profile_local.cjs:configure`. · [Выдача и повтор](../docs/context/review/phase2-lab/REENTRY.md) — `joined_engine.cjs:invoke`, `joined_wire.cjs:strict`.
[Адресное время](../docs/context/review/phase2-lab/WIND_ADDRESSES.md) · `wind_binding.cjs:load` → [[weather_sources]]. [Погода и строгий вход](../docs/context/review/phase2-lab/WEATHER_RECORDS.md) · `docs/context/review/phase2-lab/weather_read.cjs:source,probes` → `phase2/pressure/index.js:createCatastropheSusceptibilityGenerator`, `phase2/rhythm/index.js:createStormCadenceInterpreter` в `js/worldgen/`. Четыре мира 5, 6, 10, 11. Строгий вход 13 коллекций через [стратегию](../docs/context/review/phase2-lab/STRATEGY.md) и `strategy_binding.cjs:load` → [[transport]]. [Передача погоды](../docs/context/review/phase2-lab/STORM_TRANSFER.md) и [разделение опасностей](../docs/context/review/phase2-lab/HAZARD_CHANNELS.md) проверены в T3. [Адреса полей](../docs/context/review/phase2-lab/OWNER_ADDRESSES.md) · `owner_probe.cjs:verify` → `fact_owner.cjs`, `address_owner.cjs:tables` → `address_engine.cjs:prepare`. [[weather_sources]] · [Пути и окна](../docs/context/review/phase2-lab/ALL_SHORES.md) [[transport]]
[Вмешательства в морской обмен](../docs/context/review/phase2-lab/MARINE_COLUMN.md) · `marine_environment.py:advance` → `marine_seal.py:authenticate` → `marine_receipt.cjs:assess` → `marine_contrast.py:cross`. Сопоставлять общие адреса и синхронные интервалы. Эффекты на владельцах ещё не означают строгий экспорт. [[weather_sources]]

[Островные измерения](../docs/context/review/phase2-lab/ISLAND_GUARD.md) · `js/worldgen/phase2/intake/index.js:validateIslands` → `js/worldgen/macro/regional-island-environment.js:validateIslandEvidence`. Первичная карта нужна для проверки места высадки. Тест `island_guard.cjs`.

[Площади и водная опора](../docs/context/review/phase2-lab/COVERAGE_GUARD.md) · `js/worldgen/phase2/intake/index.js:validateSourceCoverage` → `js/worldgen/macro/environmental-coverage.js:validateProjectedEnvironmentalCoverage`. Для проекции нет первичных ветвей дренажа. Проверка `coverage_guard.cjs`.

[Сравнение текущих носителей](../docs/context/review/phase2-lab/ENVIRONMENT.md) · `environment_records.cjs` → `environment_domains.cjs` → `environment_probe.cjs` в `docs/context/review/phase2-lab/`. Прямые расчёты и строгий отказ проверяются раздельно.

[Валидность записей](../docs/context/review/phase2-lab/RECORD_BOUNDARY.md) · `js/worldgen/phase2/intake/index.js` → `validateSourceRecords` проверяет пакет и готовый вход через [[macro]]. Тест `docs/context/review/phase2-lab/record_guard.cjs`.

[Проверка проливов и воздушных слоёв](../docs/context/review/phase2-lab/CHECKPOINT.md) · `docs/context/review/phase2-lab/crossing_check.py`. Отсутствие цены хранится отдельно от отсутствия пересечения. [[macro]] · [[weather_sources]]

[Вода и время](../docs/context/review/phase2-lab/WATER_FIELDS.md) · `docs/context/review/phase2-lab/carriers.cjs:ownership` → `water_fields.cjs:interpret` → `water_chain.cjs:sources`. `intersection.py:measure` и `cadence.cjs:timing` различают порядок. Для наземной области `exposure.py:measure` → `dry.cjs:scope`. Это пробы владельцев. Полный строгий вход ещё открыт. [[weather_sources]]

[География и погода](../docs/context/review/phase2-lab/CHECKPOINT.md) · `docs/context/review/phase2-lab/check.py:settled,weather` сверяет журнал с десятью исходными корнями, пути см. [[macro]], контроль ветра [[weather_sources]].

[24 оси](../docs/context/review/phase2-lab/PROJECTION.md) · `docs/context/review/phase2-lab/projection.cjs:fromVerified` читает полный проверенный пакет. `projection-test.cjs:reversible` проверяет окно маршрута. Четыре оси неполны. Погодные ограничения см. [[weather_sources]].

[Сквозной вход](../docs/context/review/phase2-lab/CHECKPOINT.md) · `js/worldgen/phase2/intake/index.js:validateSourceReport` → `worldgenMacro.validateMacroReportForDownstream`. `intake.cjs` сверяет 9 стадий, привязки и 7 семейств, `replay.cjs` сверяет байты двух миров. Экспериментальная география ещё не допущена.

[Итог Atlas-5](../docs/context/FOUNDATION_ATLAS_5.md) · `wire5.py:expose` → `bridge5.cjs` проверяет 2D независимо от строгого запуска. `confirm5.py:verify` связывает измерения и проекции. Правила [B/B/B/B/B/B](../docs/context/PHASE_2_PERSISTENT_MANDATE.md).

[Проверка водосборов](../docs/context/review/atlas5/SUPPLY.md) · `strict5.cjs:interpret` проверяет 11 публичных полей и строгий вход. `water5.cjs:createMeasuredOwner` отделяет время доступа, обмен, возобновление и изменчивость затопления. Источники в [[water_cycle]].

[[climate|Локальный ответ Atlas-5]] · `docs/context/review/atlas5/local5.py:inspect` сохраняет адреса и абсолютную величину повторения. `footprint5.py:compare` отделяет числовой эффект от перемены границ. [Результаты](../docs/context/review/atlas5/SCALE.md).

[[climate|Atlas-5]] · В `docs/context/review/atlas5/` использовать `measure5.py:evaluate` для адресов и `signals5.cjs:project` для передачи. `observed5.cjs:createObservedOwner` — изолированное чтение. [Измерения](../docs/context/review/atlas5/OWNER_PLAN.md).

[[climate|Atlas-4]] · В `docs/context/review/atlas4/` начинать с `assay4.py:packet` и `probe`, `owners4.cjs` связывает типы, `contract4.cjs:active` сверяет с публичными моделями. Строгий вход 0/8. Источники и пропуски в [OWNERS.md](../docs/context/review/atlas4/OWNERS.md), целостность в `verify4.py:verify`.

[[water_cycle|Atlas-3]] · Лаборатория `docs/context/review/atlas3/`. `intake.py` проверяет подачу. `regions.cjs` связывает области. `observations.cjs` и `observations.owners.cjs` вызывают владельцев и проверяют строгий отказ. [Интерпретация](../docs/context/review/atlas3/INTERPRETATION.md).

[[water_cycle|Atlas-2]] · Лаборатория `docs/context/review/atlas2/`. `observations.py` проверяет передачу. `observations.cjs` и `observations.owners.cjs` · диагностические вызовы и строгий отказ. Оценки без физического основания остаются null.

Приём физической среды, давление, ритмы, восстановление и экспорт. Исторические события здесь не моделируются.

[[00_INDEX]] · [[macro]] · [[foundation]]

## Код и ориентиры

- [[code/js/worldgen/phase2/binding/index|worldgen/phase2/binding/index.js]] · `js/worldgen/phase2/binding/index.js` · assertPhase2RecordBindingLayer / bindMacroRouteCarriers
- [[code/js/worldgen/phase2/contracts/index|worldgen/phase2/contracts/index.js]] · `js/worldgen/phase2/contracts/index.js` · getRhythmSynthesizedSchemaContract / getPhase2ContractExportIndex
- [[code/js/worldgen/phase2/debug/index|worldgen/phase2/debug/index.js]] · `js/worldgen/phase2/debug/index.js` · createPhase2RecordProfileCollectionSnapshot / getPhase2DebugSnapshotScaffoldDescriptor
- [[code/js/worldgen/phase2/deterministic-rng|worldgen/phase2/deterministic-rng.js]] · `js/worldgen/phase2/deterministic-rng.js` · createRng / createChildRng
- [[code/js/worldgen/phase2/environmental-context|worldgen/phase2/environmental-context.js]] · `js/worldgen/phase2/environmental-context.js` · landWeightedPressure / interpretRegionalIslandEnvironment
- [[code/js/worldgen/phase2/export/index|worldgen/phase2/export/index.js]] · `js/worldgen/phase2/export/index.js` · getValidationBlockingSnapshot / createPhase2ExportEnvelopeShell
- [[code/js/worldgen/phase2/index|worldgen/phase2/index.js]] · `js/worldgen/phase2/index.js` · getPhase2SkeletonStatus / getPhase2PublicApi
- [[code/js/worldgen/phase2/intake/index|worldgen/phase2/intake/index.js]] · `js/worldgen/phase2/intake/index.js` · assertPhase2InputBundle / getPhase2RequiredMacroRootRecordKeys
- [[code/js/worldgen/phase2/normalization|worldgen/phase2/normalization.js]] · `js/worldgen/phase2/normalization.js` · getPhase2FieldNormalizationLayerDescriptor / getPhase2NormalizationModuleStub
- [[code/js/worldgen/phase2/orchestration/index|worldgen/phase2/orchestration/index.js]] · `js/worldgen/phase2/orchestration/index.js` · restampPackagesFromReport / createPhase2Engine
- [[code/js/worldgen/phase2/pressure/index|worldgen/phase2/pressure/index.js]] · `js/worldgen/phase2/pressure/index.js` · createPressureSynthesis / getPhase2PressureModuleStub
- [[code/js/worldgen/phase2/rebalance/index|worldgen/phase2/rebalance/index.js]] · `js/worldgen/phase2/rebalance/index.js` · createPhase2SelectiveRebalancePlanSkeleton / createPhase2SelectiveRebalanceShell
- [[code/js/worldgen/phase2/recovery/index|worldgen/phase2/recovery/index.js]] · `js/worldgen/phase2/recovery/index.js` · getPhase2RecoveryModuleStub
- [[code/js/worldgen/phase2/rhythm/index|worldgen/phase2/rhythm/index.js]] · `js/worldgen/phase2/rhythm/index.js` · createEnvironmentalRhythmSynthesis / getPhase2RhythmModuleStub
- [[code/js/worldgen/phase2/summaries/index|worldgen/phase2/summaries/index.js]] · `js/worldgen/phase2/summaries/index.js` · createPhase2SummaryGeneratorScaffold / getPhase2SummaryModuleStub
- [[code/js/worldgen/phase2/tests/index|worldgen/phase2/tests/index.js]] · `js/worldgen/phase2/tests/index.js` · runPhase2TestHarness / getPhase2TestsModuleStub
- [[code/js/worldgen/phase2/validation/index|worldgen/phase2/validation/index.js]] · `js/worldgen/phase2/validation/index.js` · createPhase2ValidationOrchestrationShell / getPhase2ValidationReportHelpersDescriptor
