# Воспроизведение 05-E2

[Отчёт](../../FOUNDATION_WORLD_SELECTION.md) · [Контракт и причины](../../WORLDGEN_ADMISSION_CONTRACT.md) · [Атлас](atlas.pdf) · [Журнал](attempts.json) · [Сводка и измерения](verification.json)

Программная ревизия `dd56b30510252a7f79d9017a71c4046aeb15fbb0`. Скрипты в этой папке добавлены в следующем коммите документации. Работайте из корня репозитория с Node 22, Python 3, NumPy и Matplotlib. Для браузерного теста нужны Playwright, Chromium и запущенный в корне локальный HTTP-сервер.

## Независимые испытания

```bash
node tests/worldgen-v1-selection.cjs --real
node tests/worldgen-v1-c3-transport-adoption.cjs
node tests/worldgen-v1-independent-locality.cjs
node tests/worldgen-v1-c3-causal-coverage.cjs --default
node tests/worldgen-v1-foundation-audit.cjs --generation-version worldgen-v1-legacy --cohort regional-regression --causal
```

[Матрица](../../../../.github/workflows/worldgen-v1-c3-replays.yml) определяет полные группы и номера частей. Пример запуска одной части новой группы приведён ниже.

```bash
C3_REPLAY_MODE=default node tests/measure-worldgen-v1-c3-replays.cjs admissionHoldout 0 4
```

В строках с `seed` хранятся полные результаты измерений и повтор, в строках с `selection` — история вызова API. Для предыдущих групп прямо в матрице сравниваются хеши, результат строгого экспорта и точный текст отказа с закреплёнными данными C3. Отдельная выборка не участвует в выборе критериев.

## Сборка доказательств

```bash
raw="$(mktemp -d)"
review=docs/context/review/selection
mkdir -p "$raw/artifacts"
node "$review/observe.cjs" "$raw"
node "$review/maps.cjs" "$raw" 2027808484 1168653571 1541067307 2027109451
python "$review/atlas.py" "$raw" "$review/atlas.pdf"
node tests/measure-worldgen-v1-causal-reconciliation.cjs --candidate default --repeat --admission --local-recovery 3271942068 1205520015 2638811423 > "$raw/supplemental.jsonl"
node tests/collect-worldgen-v1-browser-audit.cjs http://127.0.0.1:8774/ /usr/bin/chromium > "$raw/browser.json"
gh run download 48930796535 -n worldgen-foundation-report -D "$raw"
gh run download 48930796535 -n worldgen-c3-causal-coverage -D "$raw"
gh run download 48930796656 -D "$raw/matrix"
for part in "$raw"/matrix/c3-*
do
    cp "$part/cases.jsonl" "$raw/artifacts/$(basename "$part").jsonl"
done
python "$review/ledger.py" "$raw"
```

При истечении срока хранения артефактов повторите команды обоих workflow на программной ревизии и сохраните JSON в тех же местах. Для сверки поля revision браузерное измерение также выполняется на этой ревизии. Бинарная упаковка PDF зависит от графических библиотек. Для проверки физических данных используйте хеши полей, а не только PDF.

## Чтение журнала

В `verification.json` поле `cohorts` задаёт непересекающиеся группы первичного прогона. `mandatory` — указатель на исходные 49. `supplemental` и повторы транспортных контролей не увеличивают знаменатель. У каждого мира `strict` означает успешный экспорт, `eligible` — отдельный географический допуск. `landAndPatch` содержит пары площадей тела и его крупнейшего континентального ядра. Список `reasons` использует коды и единицы [контракта](../../WORLDGEN_ADMISSION_CONTRACT.md). Отсутствие архипелага означает отсутствие регионального измерения. Числа для остальных ступеней можно сверить по столбцам `shaped`, `landed`, `connected`. Поэлементные носители и полные объекты причин доступны в `attempt.admission` и в артефактах матрицы. Контрольная сумма всех 397 результатов допуска вычислена по упорядоченному по seed массиву, через Python JSON с сортировкой ключей без пробелов. Хеши старой физики и пакетов хранятся в [журнале внедрения C3](../f8t/closure/independent-datum/c3-adoption-verification.json).

В `attempts.json` приведены сокращённые истории запросов, без крупных физических полей и без повторного подсчёта экспериментов возобновления. Для реального продолжения используйте неизменённый результат отмены API. `admissionHoldout` — новая выборка, `transportControls` — отдельно выбранные контроли, `local` — дополнительные серии 0 и 42, `legacyFirstAttempt` — наблюдение только первой попытки старой версии.
