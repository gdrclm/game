# Наследование климатических данных Phase 1

14 декабря 2026 · [Задание B](CAUSAL_STREAMS_SWITCH_AND_CLIMATE_REUSE_CODEX_PROMPT.md) · [Отдельное переключение A](FOUNDATION_CAUSAL_STREAMS_SWITCH.md) · [Контракт](../../tasks/worldgen_docs_phase1/docs/world_gen/contracts/field_contracts.md)

**При передаче готового climateEnvelope сборщик заново вычисляет климат и зависимые стадии.** На двух входах частичный расчёт совпал с полным до результата Phase 2, включая обоснованный отказ на втором входе. Это ограниченная гарантия при достоверных пяти ранних стадиях.

## Воспроизведение и первая ошибка

На 494e0c5, уже после смены основной версии, прежний `node docs/context/review/streams-adoption/reuse.cjs` побайтно воспроизвёл [контрпример](review/streams-adoption/reuse.json), SHA-256 6e03264e824f9eb61eba443a992c4d01279afd65ef6694e4a1f797912e3d97cf. На 2027808484 при изменённой environmentalVolatility и неизменных потоках источник оставался `macroGeographyPackage:phase1-v1:1690824539`. При передаче результата A [выбор готового блока](../../js/worldgen/macro/macro-geography-generator.js#L210) пропускал вызов климатического оператора. [Сборка](../../js/worldgen/macro/macro-geography-generator.js#L325) допускала ту же подстановку после проекции материков. Проверка готового мира давала valid=true. Она не доказывала соответствие климата его входам.

| Расчёт при B | Пакет Phase 1 | Передача | Вход Phase 2 |
|---|---|---|---|
| Полный B | a5c2a97712fb | 00687f717b15 | 52b016d5c96c |
| Старый код с климатом A | c8af5aff0c53 | cdd097af7caf | 6bd194f4d46d |
| Исправленный код с климатом A | a5c2a97712fb | 00687f717b15 | 52b016d5c96c |

После исправления старое утверждение о равенстве пакету A упало именно на этой паре хешей. [Нынешний тест](review/streams-adoption/reuse.cjs) сохраняет сравнение с прежними A, B и возвратом A, а для подстановки требует полный B. [Новый журнал](review/climate-reuse/recomputed.json) имеет SHA-256 332c91474357017ce3ac03be29c9f6b2543839671ec7c7d11f4a82c6344ca864. Хеши объектов в таблицах сокращены, вычислены над JSON.stringify в порядке производителя. Хеши файлов охватывают также пробелы и переводы строк.

## Что определяет климат

Для [исполняемой последовательности](../../js/worldgen/macro/climate-envelope-generator.js#L5472) различаются численные входы, геометрическая атрибуция, адреса и диагностическая доступность источников.

- В опыте worldgen-v1-causal-streams, phase0-streams-v1, macroSeed 1690824539 и 2081892875. Оператор climateEnvelopeGenerator, шаг climateEnvelope, phaseId и phaseVersion берутся из реализации macro с исходными phase1 и phase1-v1. [Нормализация](../../js/worldgen/macro/climate-envelope-generator.js#L323) использует macroSeed с резервом seed, uint32, worldBounds.width и height с округлением вниз, минимумом 1 и стандартными 256×128. В сборке границы при отсутствии явных также могут поступить из reliefElevation. debugOptions копируются, численного множителя не дают. Реализация определяет константы, округление, схемы записей и доступность помощников биомов и отладки. includeDebugArtifacts и attachDebugToPackage управляют внешней сборкой.
- Из обстоятельств Phase 0 напрямую читается [environmentalVolatility](../../js/worldgen/macro/climate-envelope-generator.js#L1653) из phase1Constraints, при null или отсутствии из macroSeedProfile, с ограничением [0,1] и резервом 0,5. worldTone и будущие интерпретации не участвуют. Первый численный эффект при одинаковой физике и адресах возникает в [коридоре штормов](../../js/worldgen/macro/climate-envelope-generator.js#L1825). Множитель исходного шторма равен `1 + (2v − 1) × 0.12 × maritimeExposure`, затем применяются ограничение и округление.
- [Чтение полей](../../js/worldgen/macro/climate-envelope-generator.js#L687) проверяет fields, outputs.fields, затем такие же пары в reliefElevation, hydrosphere, marineCarving, riverSystem по порядку. Учитываются наличие, идентификатор, размеры и values с переносом по ближайшей нормированной координате. Для влажности и морской экспозиции нужны oceanConnectivityMaskField, coastalShelfDepthField и marineInvasionField. В орографии, температуре, различении суши и воды, сезонности и стрессе также участвуют mountainAmplificationField, seaLevelAppliedElevationField, landmassCleanupMaskField и basinDepressionField. Независимый запас воды и конечный знаковый растр напрямую не читаются.
- [Группы и записи](../../js/worldgen/macro/climate-envelope-generator.js#L707) дают mountainSystems для орографии и ссылок через сам вход, records, outputs.records и обе формы records в reliefElevation и tectonicSkeleton. Для intermediateOutputs порядок поиска совпадает с полями. В [пространственной привязке](../../js/worldgen/macro/climate-envelope-generator.js#L4038) и [сводках стресса](../../js/worldgen/macro/climate-envelope-generator.js#L3396) участвуют reliefRegionExtraction.reliefRegionBodies, continentBodies.continentBodies, seaRegionClusters.seaRegionClusters. Собственные climateZoneClassification и regionalClimateSummaries имеют приоритет перед резервными входами.
- [Классификация среды](../../js/worldgen/macro/climate-envelope-generator.js#L2924) может получить готовую biomeEnvelopeClassification. Иначе [помощник](../../js/worldgen/macro/biome-envelope-helper.js#L14) получает temperatureColdLoadField, wetnessField, seasonalityField, высоту, маску суши и climateZoneClassification. Дополнительно доступны stormCorridorField, coastalDecayBurdenField, горы, впадины, regionalClimateSummaries, reliefRegionExtraction, climateBands и reliefRegions. [Проверка наличия](../../js/worldgen/macro/climate-envelope-generator.js#L846) также регистрирует coastalDepthApproximation, watershedSegmentation, majorRiverCandidates, riverBasins, seaRegions. Отметка доступности сама по себе не доказывает влияния значений на климат.

[Адреса](../../js/worldgen/macro/climate-envelope-generator.js#L860) выводятся из macroSeed через deriveMacroSubSeed в пространстве macro.climateEnvelope. Числовые ключи перечислены в operator.seedHooks обоих журналов.

| Суффикс | Ключи детерминированных выборок |
|---|---|
| latitudeBands | axialTiltBias, equatorOffset |
| prevailingWind | (y, lat), (x, lon), (x, y, x), (x, y, y), последний элемент каждого кортежа строковый |
| humidityTransport, rainShadow, temperatureColdLoad | x, y и соответственно humidity, shadow, temperature |
| stormDecaySeasonality | x, y и отдельные corridor, coastalDecay, seasonality, predictability |
| climateBands, climateStress, dependencyIntake, debugExport | Зарегистрированные адреса без отдельной численной выборки шума в этих проходах |

## Граница исправления

[Единственное изменение исполняемой части B](../../js/worldgen/macro/macro-geography-generator.js#L863) внесено до формирования контекста generateMacroGeographyEndToEnd. Присутствие собственного ключа climateEnvelope исключает этот блок из копии входа вместе с continentalCohesion, coastalOpportunity, connectivityGraph, chokepoints, isolationPeriphery, archipelagoSignificance, strategicRegionSynthesis, псевдонимом strategicRegionSynthesizer и validationRebalance. Последовательность берётся из STAGE_SEQUENCE. Это важно и для [вложенного чтения](../../js/worldgen/macro/biome-envelope-helper.js#L257) старого климата. Стандартный порядок повторной проекции сохраняется.

Самостоятельный блок не связывает содержимое со всеми перечисленными входами. Проверка заявленного хеша, версии либо ID оставила бы возможность ошибочной подстановки. Поэтому даже правильный B требует затрат на повтор климата и последующих вычислений. Формат пакетов, строгий импорт и версии физики не изменились. При отсутствии ключа действует прежний путь. Вызывающая сторона по-прежнему отвечает за соответствие исходных полей, обстоятельств и ранних стадий. Не проверены произвольные прямые подстановки fields, intermediateOutputs, отдельных более поздних стадий без climateEnvelope или вызовы низкоуровневых помощников вне этой сборки.

## Два контроля A → B → A

[Проверка](review/climate-reuse/check.cjs) в отдельном загрузчике задаёт профиль через hardConstraintsProfile и наблюдает реальный основной запуск. A соответствует исходному профилю, B меняет одну ось на +0,10. Для каждого корня проведено десять расчётов. После полных A и B проверены только пять ранних стадий, добавление устаревшего A, актуального B, испорченной ячейки 999 с заявленным хешем настоящего B, неизвестной версии, блока без происхождения, старого климата вместе с подложными зависимыми стадиями и валидацией. Последний опыт возвращает A с переданным климатом B.

| Измерение | [2027808484](review/climate-reuse/2027808484.json) | [1168653571](review/climate-reuse/1168653571.json) |
|---|---|---|
| environmentalVolatility | 0,38138498853064245 → 0,4813849885306425 | 0,8144957431828453 → 0,9144957431828453 |
| Первая ячейка шторма, индекс 0 | 0,346940 → 0,353245 | 0,373288 → 0,379577 |
| Изменено ячеек шторма из 32768 | 28918 | 27783 |
| Региональная высота | 28cdccbdd18f → ba0e4cc05a3b | c0007cd561b8 → 3578961a86fa |
| Погода на путях | b9aed5b43633 → 7a4af99ee79e | 06241db03c38 → 9b0165d47d0b |
| Вход Phase 2 | 6bd194f4d46d → 52b016d5c96c | 028992836181 → 6772173a7cfa |
| Строгий результат | Экспорт 405de5596fb2 → 830482852b3d | Отказ, свидетельство c80c3776db4a → 0c0bdf1fae37 |

В обоих опытах изменились четыре поля из девяти — шторм, прибрежная нагрузка, сезонность и климатический стресс. Шторм участвует в [волновом воздействии](../../js/worldgen/macro/regional-archipelago-surface.js#L321), поэтому изменился зависимый растр. На первом входе сохранились сетка 313×353 и 17 островных записей. Равенство количества не доказывает неизменность высот.

Проверены хеши выходов tectonicSkeleton, reliefElevation, hydrosphere, marineCarving, riverSystem. В частичных опытах сборщик передал те же пять объектов и ни разу не вызвал их генераторы. На каждом входе климат вычислялся один раз за запуск. Совпали карта подсемян, адреса климата, независимая выборка запаса при полном расчёте, pressureSeed и rhythmSeed. Сравнение охватывает весь результат Phase 1, допуск, пакет передачи, фактическое потребление погоды в createPhase2InputBundle и итоговый экспорт либо свидетельство отказа. Все семь частичных B на каждом входе равны полному B. Оба возврата совпали с A.

На 2027808484 пакет Phase 2 сменился с 763a99c4963e на 127837795593. На 1168653571 подтверждён phase2.design.tension_vs_relief, разность −0,08238757142857142 и −0,08444071428571434 при пределе избытка восстановления 0,08. Ни одного фиктивного экспорта. SHA-256 журналов в порядке столбцов — 5736240f0c107c8ecf01d1810522f869b4f0e906fbc265b00fd50e359ff71f88 и e8ae2b09a4035af3c6298ebb93410c05e683aaa1af0f11ff3934d9bc98f6458a.

## Повтор и границы

В копии 494e0c5 выполнить `node docs/context/review/streams-adoption/reuse.cjs | cmp - docs/context/review/streams-adoption/reuse.json`. После B использовать команды из корня с Bash и Node 22.23.5.

```bash
set -euo pipefail
D=docs/context/review/streams-adoption
B=docs/context/review/climate-reuse
S=docs/context/review/causal-streams
node "$D/reuse.cjs" | cmp - "$B/recomputed.json"
for seed in 2027808484 1168653571; do
    node "$B/check.cjs" "$seed" | cmp - "$B/$seed.json"
done
for name in history baseline; do
    node "$S/$name.cjs" | cmp - "$S/$name.jsonl"
done
for name in addresses description consumption; do
    node "$S/$name.cjs" | cmp - "$S/$name.json"
done
for seed in 2027808484 1168653571 42 3224355349; do
    node "$S/probe.cjs" "$seed"
done | cmp - "$S/interventions.jsonl"
node "$S/verify.cjs"
node "$S/../canon-propagation/check.cjs" --check
node "$D/transition.cjs" | cmp - "$D/transition.jsonl"
sha256sum -c "$S/../streams-switch/refs.sha256"
```

[Эталоны](review/streams-switch/refs.sha256) оставлены прежними. До и после исправления все [20 строк перехода](review/streams-adoption/transition.jsonl) совпали побайтно с журналом до переключения, SHA-256 ffa2b61036292bd40c425bf52df713ac030d6eaddbb65cd822b677074fb8cfab. На шести корнях проверены Legacy, C3 и Causal Streams, на первом также finite-contact и ridge-load. Повтор включал импорт каждого успешного мира и проверку каждого отказа. Отдельно совпали baseline, history, addresses, description и consumption.

Повторены 26 одиночных вмешательств, четыре исходных профиля и два возврата. SHA-256 всех строк e6bff3d405570581ed447d92fb701934cbb8f786f4886509bd3316b9cbeca736. [Пороговые опыты](review/canon-propagation/results.json) на исторических потоках вернули прежние 15 и 7 изменённых получателей стока, 8 и 0 изменений потока, 12 и 0 изменений доступа к воде. Зависимость допускает и распространение, и отсутствие дальнейшего эффекта. Результат не устанавливает правила для будущего изменения географии обществами.

Открыты критерии безопасного использования других переданных стадий и цена верификации полноценного кэша. Реальный поиск от 42 остановлен после восьми попыток, успех не установлен. [Следующий ограниченный вопрос](NEXT_ENGINEERING_MILESTONE.md) о провинциях только предложен. Историческая симуляция, Phase 3 и F8/F9 в эту работу не входят.
