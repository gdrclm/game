# Повторение J и B0

Вход d44d1c0. [План](PLAN.md) · [Результаты](../../FOUNDATION_CONTINENTAL_EMERGENCE.md) · [Атлас](atlas.pdf). Команды выполняются из корня на стеке [I](../segmented/README.md), с обоими архивами UCSD в D. Установить Node 22.23.5 как node, Python с зависимостями I как python3. Временный каталог D хранит большие растры. Для свежего D выполнить из README I блок от set -eu до cmp "$H/summary.json" включительно, включая скачивание архивов, H и переменные. При переиспользовании H сохранить D и оба архива. Порядок индексов закреплён в [реестре](../local-material/registry.json). Для сравнения C3 генератор historical.json выполнялся до переключения политики, в коде вызова теперь также явно указана v1.

```bash
set -eu
J=docs/context/review/inheritance
R=docs/context/review/segmented
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
mkdir -p "$D/i" "$D/j" "$D/jr/i" "$D/jr/j"
node "$R/check.cjs" "$D"
cmp "$R/checks.json" "$D/i/checks.json"
for i in 0 1 2 3 4 5
do
  node "$R/world.cjs" "$D" "$i" grid
  python3 "$R/project.py" "$D" "$D" "$i"
  node "$J/replay.cjs" "$D" "$i"
done
node "$R/audit.cjs" "$D"
python3 "$J/owners.py" "$D"
python3 "$J/cores.py" "$D"
node "$J/stages.cjs" "$D"
cp "$D"/i/*{.bin,-proof.json,.json.gz} "$D/i/checks.json" "$D/jr/i/"
cp "$D"/j/*-capture.json "$D/jr/j/"
cp "$D"/*-{registry,input}.json "$D/jr/"
for i in 0 1 2 3 4 5
do
  node "$J/variant.cjs" "$D/jr" "$i" variant
done
node "$R/audit.cjs" "$D/jr"
node "$J/ridges.cjs" "$D"
node "$J/phase.cjs"
node "$J/legacy.cjs" "$D"
cmp "$J/historical.json" "$D/j/historical.json"
node "$J/policy.cjs" "$D"
node "$J/holdout.cjs"
python3 "$J/diagnose.py" "$D"
python3 "$J/families.py"
python3 "$J/verify.py" "$D"
python3 "$J/atlas.py" "$D"
pdftoppm -scale-to 560 -png "$J/atlas.pdf" "$D/v"
node tests/worldgen-v1-selection.cjs --real
node tests/worldgen-v1-gameplay-retry.cjs
node tests/worldgen-v1-finite-contact.cjs
node tests/worldgen-v1-ridge-load.cjs
git diff --exit-code HEAD -- "$J"
```

Эквивалентный короткий путь при уже воспроизведённом I с проверенными checks, сетками и проекциями — вызвать только replay для каждой строки, далее с первого audit. Для нового повтора J копировать оригиналы I перед циклом. Каждый запуск J в новом процессе, только для шести входов. Вызов replay проверяет побайтно результат, список островов и сжатый реестр I. Встроенный аудит проверяет проекцию и кинематику, обработчик J меняет текст только по однозначным совпадениям в памяти. Код не загружается приложением. Источник направления из повторённого I сверяется с растровым входом до применения. Пакеты проходивших миров повторно проверяются после JSON и пересборки Phase 2 в том же изолированном контексте. Штатный клиент их не импортирует.

## Схема

- [ledger.json](ledger.json) содержит worldSeed → info, stages, forms, steps, effects, local, fine, trials, passages, drainage, integrated. Ключ worlds общий. info хранит профиль, W, хеш реестра, уровни, ошибки и хеши числовых полей. В stages у каждой крупной компоненты bounds дают два набора [площадь материала, крупнейшее связное пятно, достаточно ли половины]. Первый только ядро, второй с переходами. Метрики форм описаны в отчёте. В steps направление от предыдущего состояния, в effects от pre к указанному, кроме regional от I к J. В fine.delta направление от выключенного механизма к J. lost и new относятся к суше. В trials до повторного уровня, поле balance после. В passages индексы макро и составные вершины разделены. drainage — число рёбер и минимальное падение.
- [sources.json.gz](sources.json.gz) хранит ID, площадь до рамки, в рамке и после перекрытия, связность ведущей доли и её выход над водой. [cores.json](cores.json) даёт контроль непрерывного объединения и точные вклады в крупнейшие растровые компоненты. Не смешивать доминирующий цвет клетки с измерением всех пересечений.
- [islands.json.gz](islands.json.gz) содержит по каждому seed массив bodies со всеми телами. id — номер по строкам начиная с 1, anchor — первый линейный индекс с нуля. edge означает цензурирование, marine — контакт с открытой водой. material — площади по ID, A1#i различает фрагменты субстрата по индексу в pieces. columns — средние T, m, core, margin. bed — минимум, среднее, максимум унаследованной высоты на финальном уровне. inherited, noLocal, noWave — пересечения с компонентами, ноль означает воду. drowned считает затопленные клетки данного тела при отключении. vent — гистограмма доминирующих жерл, allVents и peak — сумма положительных вкладов в высоты до ограничений стыка по индексу жерла и макроячейке пика. Суммы не равны массе. terms — диапазон и среднее вкладов. fracture и ridge — гистограммы угловых узлов, -1 при отсутствии источника, индексы с нуля ссылаются на массивы той же записи. Контакт ведёт к boundaryId и участкам [I](../segmented/README.md), роль узла не означает самостоятельное происхождение острова. floor — классы macroSeafloorFormField. Пустая привязка record или portSea не удаляет тело. Чтение через gzip и json.
- [phase.json](phase.json) различает изменение профиля и прямой отклик. [historical.json](historical.json), [policy.json](policy.json) и [holdout.json](holdout.json) содержат изолированные результаты политики. Строгий хеш вычислен по JSON до присоединения допуска. Проверки отдельных скриптов можно повторять без запуска матрицы.
- [families.json](families.json) повторно группирует фактические тела после измерения. В groups каждый столбец задан как [число, минимум, медиана, максимум]. Порядок колонок — площадь в дочерних клетках, T, m, q, среднее наследуемое z, тектоническое смещение угловых узлов, средние вулканический, волновой и разломный вклады. В pairs сохранены раздельные основания общности. Ближайшая и дальняя пары — [расстояние между центрами в макрошаге, отношение площадей, id первого и второго тела]. У disjointObservedSources нет обнаруженного пересечения пяти носителей в масштабе съёмки. Независимость на всех масштабах из этого не следует.
