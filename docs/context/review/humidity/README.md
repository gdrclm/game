# Повтор диагностики атмосферной влаги

[Постановка](../../06_A2_L_HUMIDITY_GOAL.md) · [План](PLAN.md) · [Отчёт](../../FOUNDATION_HUMIDITY_TRANSPORT.md) · [Входы L](../procedural/README.md)

## Быстрая проверка без генерации

Из корня репозитория в Bash, Node 22.23.5, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, с включёнными проверками assert. График требует Matplotlib 3.11.2. Команда `bash docs/context/review/humidity/test.sh` проверяет все архивы без доступа к сети и сравнивает [журнал](journal.json), [группы](cohorts.csv) и [вмешательства](interventions.csv) побайтно.

Для получения изменённых рядов и [карты](coverage.png) в отдельном каталоге выполнить

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
H=docs/context/review/humidity
T=$(mktemp -d)
for seed in 2027808484 1168653571 1541067307 2027109451; do
    node "$H/replay.cjs" "$H/readings/$seed-humidity.json.gz" "$T/$seed.json"
done
python "$H/audit.py" "$T"
python "$H/controls.py" "$T"
python "$H/plot.py" "$T"
```

## Снять показания заново

[trace.cjs](trace.cjs) действует только в отдельном процессе лабораторной сборки L. Для двух независимых каталогов A и B подготовить по две копии архивов UCSD по инструкции L. Проверка полного экспорта в самом стенде относится к лабораторной версии. Вмешательства в него не подставляются.

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
unset L_VOLATILITY
L=docs/context/review/procedural
H=docs/context/review/humidity
A=$(mktemp -d)
B=$(mktemp -d)
for f in crust1.0.tar.gz crust1.0-addon.tar.gz; do
    curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$A/$f"
    cp "$A/$f" "$B/"
done
for dir in "$A" "$B"; do bash "$L/rebuild.sh" "$dir" pre; done
for i in 0 1 2 3; do
    node "$L/lab.cjs" "$A/causal-slip" "$i" full
    node -r "./$H/trace.cjs" "$L/lab.cjs" "$B/causal-slip" "$i" full
done
bash "$H/compare.sh" "$A/causal-slip" "$B/causal-slip"
for f in "$H"/readings/*.gz; do
    cmp <(gzip -dc "$f") <(gzip -dc "$B/causal-slip/$(basename "$f")")
done
```

## Схема показаний

В readings один сжатый JSON на seed, контрольная сумма SHA-256 относится к распакованным байтам. Размер 256 × 128. Индекс i = 256y + x. Все скаляры хранятся с точностью наблюдаемых JS Number. Сохраняются результаты последнего прохода, сверенные с опубликованными полями L. Первый проход до регионального согласования отмечен отдельно. calls включает повтор при импорте. Проходы не являются эпохами.

| Ключ | Содержание |
|---|---|
| source[i] | широтная теплота, связность воды, шельф, проникновение моря, рассчитанный источник |
| wind[i] | нормированные x, y и величина ветра |
| samples, sampleValues, sampleWeights | плоский индекс 4i + j − 1, j от 1 до 4. Адрес, прочитанный источник и вес, включая возможные повторения |
| transport[i] | числитель, сумма весов, возмущение, перенос, влажность до тени |
| terrain[i] | маска стадии, высота после уровня воды и mountainAmplification |
| upwindSamples | шесть адресов барьера со смещением 6i. Значение по адресу p хранится в shadow[p][0] |
| shadow[i] | барьер, взвешенный наветренный барьер, потенциальное детерминированное возмущение, тень, орографическая прибавка и итоговая влажность. Возмущение применяется только при положительном наветренном барьере |
| firstLand, firstOcean, firstWet | суша, связность воды и влажность первого прохода |
| final, forms, thermal | итоговая суша, код макроформы и индекс теплоты последнего прохода |

[replay.cjs](replay.cjs) повторяет арифметику на сохранённых входах, без повторного получения случайных значений. [audit.py](audit.py) фиксирует выборки до вмешательств. В cohorts.csv численности заканчиваются колонкой invasion, далее средние и три максимума. ocean, shelf, invasion учитывают местную и четыре прочитанные позиции. Эти множества могут пересекаться. first1…first4 означают первое попадание на данном шаге при нулевом местном источнике. Непредставленные группы пусты. В interventions.csv delta равна средней разности опыт минус исходное состояние. outOfDry означает переход вверх через 0,34, outOfHumid — вниз через 0,52. Все счётчики относятся к исходным клеткам группы. Изменения не суммировать между разными выключениями.

[controls.py](controls.py) проверяет геометрию четырёх шагов, край сетки, верхние границы, разбиение выборки и направления эффектов. Тесты повреждения адреса, барьера и восстановления входа находятся в replay.cjs.
