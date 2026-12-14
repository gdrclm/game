# Контракт географического допуска и подбора V1

## Создание и воспроизведение

[Основная версия новых миров](FOUNDATION_CAUSAL_STREAMS_SWITCH.md) — worldgen-v1-causal-streams. C3 доступна явно. runWorldGenFoundation, assessWorldSeed и новый selectWorld используют общий выбор. importWorldGenFoundation и selectWorld с resume требуют generationVersion от вызывающей стороны. При отсутствии ключа операция отклоняется до вычисления нового мира. Версия допуска прежней точки v1 также должна быть указана. Для v2 и measured-suitability-v1 проверяется совпадение действующих настроек с историей. Ключи нельзя восстанавливать по одному seed.

[Проверенная версия](FOUNDATION_PHASE_0_CAUSAL_STREAMS.md) выбирается через generationVersion = worldgenFoundation.generationVersions.causal в runWorldGenFoundation, assessWorldSeed и selectWorld. Только для worldgen-v1-causal-streams добавляется обязательная streamVersion = phase0-streams-v1 в заголовок, каждую попытку и ошибки генерации. До продолжения сверяются версия генерации и вывода в заголовке и строках, последовательность кандидатов, макроподсемя каждой новой записи из её корня, допуск и доказательство повторяемости отказа. Для старых версий поле отсутствует. Историю между версиями не переносить. Порядок uint32, measured-suitability-v1 и geography-admission-v2 остаются прежними. Число 30 служит ориентиром.

05-E2-B · [Критерии автора, §1, 6–8](WORLDGEN_APPROVED_GEOGRAPHY_CALIBRATION.md) · [Допуск](FOUNDATION_WORLD_SELECTION.md) · [Повторы](FOUNDATION_GAMEPLAY_RETRY.md)

## Статус версии и утверждённое изменение

AUTHOR, 2026-12-12: «Продолжать поиск при доказанной игровой непригодности, сохраняя все пороги и обязательную остановку при технических, неизвестных и неклассифицированных ошибках».

С `0839e8a` действует `measured-suitability-v1`. Это отдельная версия решения о повторе. География, строгая генерация и порядок кандидатов сохраняют свои версии. Результаты 05-E2 на `dd56b30` воспроизводятся на той ревизии.

## Эксперимент 06-A

В `c179539` параметр `generationVersion: worldgenFoundation.generationVersions.mainlandExperiment` выбирает [вариант конечной нагрузки](FOUNDATION_MAINLAND_MORPHOLOGY.md). Допуск, пороги, политика и обход остаются прежними. Несовпадение модели деформации с заявленной версией является ошибкой целостности. Контрольная точка одной физической версии не продолжается на другой. Смена основной версии не утверждена.

## Эксперимент 06-A2

В `bc2e718` явная версия `generationVersions.transmissionExperiment` сохраняет конечный контакт и отдельно передаёт амплитуду хребта. Оба признака происхождения проверяются до допуска. Подмена версии считается нарушением целостности. Политика `measured-suitability-v1` и границы контрольной точки прежние. [Ограниченная проверка](FOUNDATION_MAINLAND_TRANSMISSION.md) проводилась без подбора. Внедрение отклонено по результатам эксперимента.

## Граница ответственности

Системы доступны через `loadWorldGen().worldgenFoundation` из [node.cjs](../../js/worldgen/foundation/node.cjs) и через `window.Game.systems.worldgenFoundation` после загрузки того же набора скриптов в браузере. Входы подбора — только целые числа от 0 до 4294967295. Версии генерации — `worldgen-v1-causal-streams` по умолчанию, по явному запросу доступны `worldgen-v1-legacy`, `worldgen-v1-c3` и эксперименты `worldgen-v1-06a-finite-contact` и `worldgen-v1-06a2-ridge-load`. Указание неизвестной версии или недопустимого seed у подбора вызывает RangeError до первой попытки. Вызовы не записывают сохранения.

| Вызов | Результат |
|---|---|
| `runWorldGenFoundation(input, { generationVersion })` | Строгий прежний запуск Phase 0–2. Один вход, один результат или исключение. Положительный результат может быть непригоден для игры. |
| `runWorldGenFoundation(input, { generationVersion, includeAdmission: true })` | Дополнительное поле `admission` вне трёх пакетов или `error.evidence.admission`, если измерение доступно. |
| `assessWorldSeed(seed, { generationVersion })` | Синхронно возвращает `{ attempt, world }`. Мир доступен только при положительном строгом экспорте и допуске. |
| `await selectWorld(requestedSeed, { generationVersion, retryPolicy, signal, onAttempt, resume })` | Возвращает исходный seed, версию физики, `retryPolicy`, `algorithm`, `admissionVersion`, `status`, `cursor`, `history`, `effectiveSeed`, `world`. Последние два поля равны null до принятия. |

## Действующая geography-admission-v2

[06-B0 и доказательства](FOUNDATION_DYNAMIC_ARCHIPELAGO_CONTRACT.md). Во всех трёх вызовах с измерением доступен параметр admissionVersion. По умолчанию действует geography-admission-v2. Исторический запуск требует явной строки geography-admission-v1, в том числе при resume. Пример для локального журнала с подтверждённой политикой measured-suitability-v1 приведён ниже.

```js
await f.selectWorld(seed, { generationVersion: savedV1.generationVersion, admissionVersion: 'geography-admission-v1', resume: savedV1 });
```

Две версии используют общие физические измерения и первые пять строк таблицы ниже. Только v1 применяет последние три строки и возвращает minimumIslands. В v2 shaped, landed и connected остаются измерениями. Дополнительное поле extent содержит detached, emergent, clipped и площади dryArea, detachedArea, marineIslandArea, openWaterArea, envelopeArea в квадратах макрошагов. При доказанном отсутствии архипелага extent равно null, действует причина archipelago. Потеря данных при наличии родителей прерывает обработку. Подбор не требует высадки на каждом острове. Строгая валидация физической сети и игровых критериев остаётся обязательной.

Перед продолжением v2 проверяются согласованность тел и высадок, полнота распределения по сетям, измерения опоры, итоговые счётчики и причины. Несовпадение версии в заголовке или строках отклоняется до нового кандидата. Изменять номер прежнего журнала для продолжения по новой политике нельзя.

## Историческая geography-admission-v1

[Измеритель](../../js/worldgen/foundation/admission.js) работает после сборки физического мира. Он получает временные исходные поля до их освобождения. Критерии не участвуют в выборе геологии, уровня моря, рельефа или маршрутов. Пропущенные физические источники и противоречивые записи блокируют продолжение. При отсутствии самой физической группы архипелага (меньше двух измеренных родительских островов) региональная сетка не строится. В этом случае отказ относится к архипелагу, нулевые счётчики не означают измерения на отсутствующей сетке.

* На финальном поле `finalRelativeElevationField` суша определяется строго положительным знаком. Кардинальные компоненты считаются заново, без старых идентификаторов материков. Минимум площади равен `max(12, round(0.025 × width × height))`. При 256×128 это 819. Используются типизированные источники `continentalCrust.sources` и совпадение маски с опубликованными полосами суши. Для каждого тела сохраняются опорная клетка, площадь, сумма и максимум связных участков с q > 0,5. Равенство q = 0,5 исключено. Нужно два тела, каждое с `2 × largestContinentalPatchCells >= landCells`.
* Для канонического архипелага повторяется выделение физических тел на финальном региональном растре. Учитывается существующая область происхождения архипелага. Обрезанные краем фрагменты и не относящиеся к нему тела в окружающем окне не становятся его островами. Сверяются точный Float32-растр, идентификаторы, целые связные отпечатки, береговые рёбра, площади и физические источники. При subdivision 8 нужны 16 сухих клеток (0,25 макроклетки), сухой квадрат 2×2 и клетка с четырьмя сухими соседями в том же теле. Другая сетка требует новой версии.
* Высадка должна соединять сухую клетку с соседней водной через фактическое ребро берега. Открытая вода прослеживается от морской границы окна по кардинальным водным клеткам, исключая выходы в сушу и внутренние воды макросетки. Разметка моря начинается от действительных высадок. Полный граф измеренных водных путей, включая малые острова, должен давать те же компоненты. Внутренние озёра, разрывы связей и слияние независимых морей через условную общую вершину исключены. Физические острова без подходящей формы или площади с высадкой сохраняются в `transitIds`. В одной компоненте нужны минимум 30 разных `eligibleIds`. Роли не назначаются.
* Сохраняются обязательные горные системы, архипелаг и опубликованные морские горловины, связанные через ссылки записей с измеренными проходами. Полезность горловин проверяет существующий игровой валидатор Phase 1 с минимумом 0,30. Прохождение географии само по себе не даёт разрешения на экспорт.

В `admission` входят версия, `macroSeed`, `eligible`, массив причин `reasons`, измерения материков и физических родителей, идентификаторы гор, проходов и архипелагов, островные тела, высадки и морские компоненты. Для каждой нарушенной ступени приводятся `code`, `actual`, `required`, `sources`. Счётчики относятся к разным этапам одного измерения. Причина следующей ступени приводится, если она вносит дополнительное сокращение ниже нормы.

| Код | Измерение | Минимум |
|---|---|---|
| continent_count | Крупные связные тела на финальной суше | 2 |
| connected_continental_support | Из них с единым участком опоры от половины площади | 2 |
| mountain_system | Горные системы | 1 |
| archipelago | Физические группы с опубликованным архипелагом | 1 |
| measured_maritime_chokepoint | Горловины с измеренными морскими проходами | 1 |
| island_capacity | Тела требуемой площади и формы, `shaped` | 30 |
| open_water_landfall | Из них с высадкой, `landed` | 30 |
| marine_connectivity | Максимум в одной морской компоненте, `connected` | 30 |

## Одна попытка и терминальные результаты

`attempt` содержит seed, версию физики, статус, признак `strictExport` и доступное измерение. У отказа строгого конвейера также сохраняются фаза, сообщение и доступные основания Phase 1, баллы, отрицательные проверки Phase 2. При аварии до измерений допуск неизвестен. Географию при таких авариях не следует интерпретировать как нулевую.

| Статус попытки | Решение |
|---|---|
| accepted | Возвратить первый полностью валидный мир. |
| geographic | Продолжать. Подтверждена географическая непригодность без отдельной ошибки. |
| retryable_gameplay | Продолжать при доказанном игровом отказе, в том числе совместном с географическим. Строгий экспорт отклонён. |
| integrity | Остановиться при нарушении источников, структуры, ссылок или целостности конвейера. |
| execution | Остановиться при исключении выполнения. |
| unknown | Остановиться при нераспознанном основании или нетипизированном сбое. |

При строгом отказе решение о повторе требует проверенного `decision` той же фазы. Приоритет остановки действует и при непригодной географии. Подбор проверяет все доступные причины. После блокировки в Phase 1 в записи стоит `phase2: "not_run"`. Список сообщений служит для диагностики и проверки целостности отчёта. Выбор опирается на типизированные измерения.

* Phase 1 сверяет источники, структуру пакета, ссылки, передачу и воспроизведённую валидацию. Отсутствие физических носителей может объяснять ноль по архипелагу или горловинам. Для существующих горловин, разнообразия маршрутов, исторического потенциала, среднего и невозможности построить пару конечных узлов действуют отдельные условия. Сохраняются `actual`, порог `minimum`, пути `sources` и для отдельных баллов значение `compared` после штатного округления. Отсутствие записи само по себе не доказывает отсутствия носителя.
* Phase 2 требует полного повтора валидатора с причинными проверками для итогового входа и каждого локального ответа. Допускаются только измеренные `phase2.design.tension_vs_relief` и `phase2.gameplay.relief_relevance` в предусмотренных состояниях. Сохраняются исходные показатели и границы, привязка, семена и ответы. Точные условия приведены в [реестре](FOUNDATION_GAMEPLAY_RETRY.md).
* Иной предикат, неполное доказательство, несогласованная передача или исключение блокируют продолжение. Одинаковые правила действуют для обоих генераторов. Таблицы разрешённых seed нет.

## Алгоритм uint32-weyl-9e3779b9-v1

Индексация начинается с нуля. Кандидат с индексом i вычисляется как `(requestedSeed + Math.imul(i, 0x9e3779b9)) >>> 0`. Первый кандидат — запрос. Если два результата равны, 2³² делит произведение разности индексов на нечётное число. Тогда 2³² делит саму разность. В пределах одного обхода это возможно только для одинаковых индексов. Последовательность не зависит от числа отказов по отдельной причине и не использует таблицы проверенных миров.

* Результаты поиска — `accepted`, `stopped` при терминальном отказе, `cancelled` по сигналу до следующей попытки и `exhausted` после 2³² подтверждённых отказов, допускающих повтор. Произвольного лимита попыток в API нет. Успех не гарантирован.
* `cursor` равен числу завершённых попыток и индексу следующего кандидата. `history` — массив страниц до 256 попыток. Для небольших журналов достаточно `history.flat()`. При длинном поиске обходите страницы последовательно. Журнал в памяти растёт линейно. Исчерпание проверяется на малой конечной перестановке, сохранение миллиардов попыток в браузере практически недоступно.
* Сигнал AbortSignal проверяется между целыми попытками. Уже принятый мир или терминальный отказ сохраняют приоритет. Наблюдатель `onAttempt(attempt, count)` может быть асинхронным. Его исключение передаётся вызывающей стороне. Генерация одного мира синхронна.
* Для продолжения передайте результат `cancelled` через `resume`, с тем же исходным seed и версией. Поддерживается сериализация JSON. Сверяются `requestedSeed`, `algorithm`, `generationVersion`, `admissionVersion`, `retryPolicy`, курсор, порядок и допустимость каждой попытки по сохранённым доказательствам. Политика по умолчанию доступна как `worldgenFoundation.retryPolicy`. Неизвестная политика или контрольная точка без версии, включая 05-E2, вызывает RangeError до генерации. Для старого поиска используйте исходную ревизию либо явно начните новый поиск. Автоматической миграции нет. Это локальная доверенная контрольная точка без криптографической аутентификации. Терминальные отказы нельзя передавать как продолжение.

```js
const { worldgenFoundation: f } = require('./js/worldgen/foundation/node.cjs').loadWorldGen();
(async () => {
    const control = new AbortController();
    const paused = await f.selectWorld(0, {
        signal: control.signal,
        onAttempt: () => control.abort()
    });
    if (paused.status === 'cancelled') {
        const result = await f.selectWorld(paused.requestedSeed, {
            generationVersion: paused.generationVersion,
            admissionVersion: paused.admissionVersion,
            retryPolicy: paused.retryPolicy,
            resume: JSON.parse(JSON.stringify(paused))
        });
        console.log(result.status, result.effectiveSeed, result.cursor);
    }
})();
```

## Историческая формулировка от 13 декабря 2026

Указанный ниже переход был отложен до 06-B0. Сейчас действует v2. [Проверка версий](FOUNDATION_CAUSAL_STREAMS_ADOPTION.md) не изменяет порядок обхода, критерии или политику повторов. Для импорта и продолжения явно закреплять ожидаемую версию генератора и допуска. При несовпадении истории не пытаться автоматически переиграть её в другой версии.

AUTHOR, 2026-12-13 — canonical decision superseding the mandatory 30-island rule: continue the integrated research model (option A): retain local contact segments and independent volcanic sources as provisional research approximations and investigate causal mismatch between continental substrate and emergent relief in 06-A2-J. C3 remains the canonical executable generator until candidate adoption is explicitly approved. Prioritize inherited and interconnected submarine tectonic structures, plate environment and faults as causal sources of archipelago formation. Approximately 30 emergent islands is a recommended reference, not a minimum, quota or mandatory single-network capacity. Island count must be able to vary dynamically with island-count and archipelago-area parameters through causal generation. Do not force bodies, delete excess islands or fit geometry to a target count. Distinguish all emergent island bodies from landfall-eligible bodies and connected transport capacity. Independent origins remain possible; proximity alone is not ancestry. Other approved thresholds and technical stop rules remain unchanged unless separately authorized.

Canonical design takes effect now; executable C3 admission remains historical until a versioned implementation is verified. Preserve historical generation/export hashes and old admission/retry/checkpoint semantics when explicitly requested; no silent reinterpretation of old checkpoints. The 30-island criterion must not cause rejection in the new policy, directly or indirectly through a disguised count gate. Audit existing archipelago existence, significance, capacity and connectivity checks; preserve independently justified gameplay/access requirements, do not silently waive other thresholds. Report conflicts requiring author decision.
Состояние после проверки [06-B0](FOUNDATION_DYNAMIC_ARCHIPELAGO_CONTRACT.md) отражено выше в действующем контракте v2.
