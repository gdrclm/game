# Повторение 06-A2-G

[Выводы](../../FOUNDATION_BOUNDED_GEOLOGICAL_INHERITANCE.md) · [План](PLAN.md) · [Контракт](CONTRACT.md) · [Операторы](OPERATORS.md) · [Атлас](atlas.pdf)

Из корня репозитория в Bash. Проверено под Linux, Python 3.12 с включёнными assert, NumPy 2.3.5, SciPy 1.17.0, Shapely 2.1.2 с GEOS 3.13.1, Matplotlib 3.10.8, DejaVu Sans и Node 22.23.5. Иные реализации геометрии, арифметики и шрифты могут менять хеши. Два архива UCSD читаются локально с проверкой SHA-256 по [журналу](../earth/ledger.json). Для уже загруженных архивов задайте A равным каталогу с ними и пропустите curl. Нужны закреплённые таблицы E/F в репозитории. Их независимое воспроизведение описано в [инструкции F](../composite/README.md).

```bash
set -eu
R=docs/context/review/bounded
D=$(mktemp -d)
A="$D"
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
for f in crust1.0.tar.gz crust1.0-addon.tar.gz
do
  curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$A/$f"
done
python3 "$R/check.py" "$A" "$D" "$(command -v node)"
python3 "$R/native.py" "$A" "$D/native"
node "$R/current.cjs" "$D"
node "$R/current.cjs" "$D/native"
node "$R/support.cjs" "$D/native"
python3 "$R/stocks.py" "$A" "$D"
python3 "$R/atlas.py" "$A" "$D"
for x in results.json current.json native/results.json native/current.json native/support.json stocks.json interfaces.json atlas.pdf
do
  cmp "$R/$x" "$D/$x"
done
pdftoppm -scale-to 950 -png "$D/atlas.pdf" "$D/page"
git diff --exit-code bc2e718 -- js tests index.html .github package.json
```

## Как читать журналы

- [results.json](results.json) содержит ключи, образцы, площади до и после конкуренции, отклонённые заявки, пути, ошибки проекции, водные решения и хеши. approved обозначает шаг, принятый в §13, без вывода о принятии модели. Код check.py записывает в D также полигоны WKB, индексы исходных профилей, роли и трассы. Три последних столбца fractions — ядро, переход и A1.
- [native/results.json](native/results.json) содержит другой набор размещений на полном прямоугольнике. native.py переопределяет рабочую рамку E в собственном процессе. Не импортировать этот режим в штатную сборку. В [stocks.json](stocks.json) есть интегралы для слоёв 3–8 по ролям. В каждой паре сначала мощность, затем масса на площадь, обе интегрированы по площади в L². bare отключает разрезы. Проверка длины общих сторон учитывает численную погрешность поворота 10⁻⁹ L, отбрасывает касания до 10⁻⁶ L для статистики. Буфер не участвует в запасе. Число пар полигонов зависит от дробления границы.
- [interfaces.json](interfaces.json) применяет метод F по доминирующему владельцу. Поле edges в results использует большинство суммарной площади вне A1. Эти два измерения не взаимозаменяемы.
- [current.json](current.json) и [native/current.json](native/current.json) записывают ветви в порядке existing, point, area, site. only — одно основание, current — только отклик контактов, exchange — только парный отклик от B, volcanic — только смещение цепи с уже полученным источником, combined — совместный результат. noExchange и noVolcano удерживают остальные слагаемые. restore повторяет решение, повторный run проверяет всю последовательность. Вмешательство foundation меняет вход композиции с B на ноль. Хеши карт относятся к файлам SEED-current.json в D и D/native.
- [native/support.json](native/support.json) повторяет нагруженную поверхность, проверяет её точный хеш и использует фактическую маску перед абразией. counts перечисляет числа крупных тел с достаточной связностью по старому полю и по трём вариантам веса перехода 0, ½ и 1. Тест намеренно сопоставляет новые измерения со старым контрактом без записи пакета.
