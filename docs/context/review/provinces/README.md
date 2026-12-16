# Воспроизведение 06-A2-K

Из корня проекта в Bash. Проверенный стек Linux, Node 22.23.5, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, Shapely 2.1.2, pyshp 2.3.1, Matplotlib 3.11.2, PyMuPDF и Pillow. Нужны обычные проверки assert. D должен быть абсолютным путём и содержать только данные опыта. Сетевой доступ нужен для fetch.sh. [Происхождение данных](sources.json).

## K5 и контроль входа

```bash
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
D=$(mktemp -d)
R=docs/context/review
K=$R/provinces
bash "$K/fetch.sh" "$D"
python "$K/audit.py" "$D"
cmp "$D/hashes.json" "$K/hashes.json"
cmp "$D/audit.json" "$K/audit.json"
node "$K/keys.cjs" > "$D/keys.json"
cmp "$D/keys.json" "$K/keys.json"
python "$R/local-material/registry.py" "$D" "$D"
cmp "$D/registry.json" "$R/local-material/registry.json"
for i in {0..5}; do python "$K/transfer.py" "$D" "$i"; done
python "$K/transfer.py" "$D" 0 causal
python "$K/transfer.py" "$D" 0
cmp "$K/first.json" "$D/historical2027808484-stocks.json"
python "$K/links.py" "$D" > "$D/links.json"
cmp "$D/links.json" "$K/links.json"
```

## Изолированные процессы

Вариант задаёт имя каталога. До полной сборки каждой версии требуется её pre. Для каждого входа первым выполняется контроль J. Загрузка исходных модулей I/J приватная, замены требуют ровно одного текстового совпадения. Не переносить лабораторный экспорт в игровой сохранённый мир. Эталон J и его историческая адресация описаны в [повторе](baseline.json). Команды rebuild.sh и baseline.py предназначены для отдельного восстановления K1.

```bash
for i in {0..5}; do
  for variant in J pairs null; do
    node "$K/lab.cjs" "$D/historical-$variant" "$i" pre
  done
done
for variant in J pairs null; do node "$K/lab.cjs" "$D/causal-$variant" 0 pre; done
python "$K/study.py" "$D" --pre
cmp "$D/pre.json" "$K/pre.json"
for i in {0..5}; do node "$K/lab.cjs" "$D/historical-pairs" "$i" full; done
for variant in historical-null causal-J causal-pairs; do
  node "$K/lab.cjs" "$D/$variant" 0 full
done
python "$K/study.py" "$D"
python "$K/verify.py" "$D"
python "$K/checkpoint.py" "$D" > "$D/checkpoint.json"
cmp "$K/checkpoint.json" "$D/checkpoint.json"
cmp "$D/comparison.json" "$K/comparison.json"
cmp "$D/footprints.json.gz" "$K/footprints.json.gz"
python "$K/atlas.py" "$D"
python "$K/preview.py" "$D"
```

## K9

```bash
sha256sum -c "$R/streams-switch/refs.sha256"
node "$R/causal-streams/verify.cjs"
node "$R/streams-adoption/verify.cjs"
node tests/worldgen-v1-selection.cjs
node "$R/causal-streams/addresses.cjs" | cmp - "$R/causal-streams/addresses.json"
node "$R/streams-adoption/versions.cjs" | cmp - "$R/streams-adoption/versions.json"
node "$R/causal-streams/compatibility.cjs" | cmp - "$R/causal-streams/compatibility.json"
node "$R/streams-adoption/reuse.cjs" | cmp - "$R/climate-reuse/recomputed.json"
git diff --exit-code 837c6bc -- js tests .github
```

## Как читать результаты

- В comparison.json каждая строка задаёт seed и адресацию. organization содержит назначенные пары и фактические грани. results содержит хеши реестров, 12 запасов T и M в порядке слоёв G и ошибки. В runs находятся вмешательства до абразии. Поле world появляется только после полной сборки. Данные островов в footprints.json.gz привязаны к имени каталога и seed.
- В региональном окне cells измеряется в узлах с шагом ⅛ макроклетки. material хранит интегралы площадей, columns содержит средние толщину, массу, доли ядра и перехода. bed относится к состоянию перед локальной обработкой. support включает совместный макроотклик. Идентификаторы компонент и источников сравнивать только внутри реализации. Квантили в массивах из пяти элементов даны от минимума до максимума с шагом 25 процентных пунктов.
- Сохранённые в D карты, профили, наблюдения и разреженные матрицы восстанавливаются указанными командами. Промежуточный журнал study.py допускает чтение готовых входов во время расчёта. Полноту итогового набора проверяет совпадение с зафиксированным результатом.

## K4 · источники совместной реконструкции

Дополнительно нужен pyGPlates 1.1.0. В том же окружении, что для K5, из корня проекта в Bash. Для чистого каталога выполнить также fetch.sh. 14 входов из hashes.json должны совпадать. Дополнительные материалы загружаются в частный рабочий каталог. Права и SHA-256 перечислены в [реестре](reconstruction-inputs.json). Для метаданных Curtin закреплены используемые поля версии 1, включая условия использования, с сортировкой ключей JSON. Полный текст Collins et al. не загружается.

```bash
set -eo pipefail
K=docs/context/review/provinces
D=$(mktemp -d)
bash "$K/fetch.sh" "$D"
bash "$K/reconstruction-fetch.sh" "$D"
python "$K/reconstruction.py" "$D" > "$D/reconstruction.json"
cmp "$K/reconstruction.json" "$D/reconstruction.json"
python "$K/reconstruction_test.py" -v
```

[Выводы и ограничения](../../FOUNDATION_PROVINCE_RECONSTRUCTION.md). rows содержит адрес квадрата CRUST1.0, ID движения центра, статус покрытия квадрата и ID объекта GPML. Столбец coreArea воспроизводит единицы площади сетки K. Сценарий не передаёт поля в генератор.

## K4 · первичные датировки

[Результат и границы](../../FOUNDATION_PROVINCE_PRIMARY_EVIDENCE.md). Используются pyshp и Shapely из указанного выше стека. Первичные публикации целиком в Git не хранятся. primary-samples.tsv и primary-ages.tsv содержат транскрипцию координат и описанных авторами возрастов. primary-reported.tsv сохраняет непрямые числа с отдельными ID записи. Цитированные статьи и версия источника закреплены в primary-inputs.json. Для PDF проверяются исходные байты, для Crossref — DOI и ключи ссылок на проверяемые публикации, для Curtin — выбранные поля записи. SHA-256 полной полученной копии сохранён для аудита, изменяемые поля каталога не входят в проверку воспроизводимости. Геопривязка использует shapefile Hasterok из K4.

```bash
set -eo pipefail
K=docs/context/review/provinces
D=$(mktemp -d)
bash "$K/fetch.sh" "$D"
bash "$K/primary-fetch.sh" "$D"
python "$K/primary-evidence.py" "$D" > "$D/primary-observations.json"
cmp "$K/primary-observations.json" "$D/primary-observations.json"
python "$K/primary-checks.py"
```

Сценарий проверяет существующие исходники и переводит таблицы в реестр. Для ручной сверки координат см. таблицу 1 на с. 255 PDF Kröner и др. (2000). Она растровая. Подпись рис. 11 и порядок панелей в тексте расходятся. При сверке возрастов M-1 и Mad 104 использовать идентификаторы образцов в тексте.
