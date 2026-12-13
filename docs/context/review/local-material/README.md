# Повторение 06-A2-H

[Отчёт](../../FOUNDATION_LOCAL_MATERIAL_ATTRIBUTION.md) · [План](PLAN.md) · [Контракт](CONTRACT.md) · [Аудит](CONSUMERS.md) · [Сводка](summary.json) · [Атлас](atlas.pdf)

Bash из корня ветки. Проверено на Linux, Python 3.12 с включёнными assert, NumPy 2.3.5, SciPy 1.17.0, Shapely 2.1.2 с GEOS 3.13.1, Matplotlib 3.10.8, DejaVu Sans и Node 22.23.5. Версии геометрической библиотеки, арифметики и шрифтов могут влиять на хеши. Два архива UCSD читаются с проверкой SHA-256 по журналу D. Для загруженных ранее архивов назначить их каталог переменной A и пропустить curl.

```bash
set -eu
R=docs/context/review/local-material
B=docs/context/review/bounded
D=$(mktemp -d)
A="$D"
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
for f in crust1.0.tar.gz crust1.0-addon.tar.gz
do
  curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$A/$f"
done
python3 "$R/registry.py" "$A" "$D"
cmp "$R/registry.json" "$D/registry.json"
node "$B/current.cjs" "$D"
node "$B/support.cjs" "$D"
cmp "$B/native/current.json" "$D/current.json"
cmp "$B/native/support.json" "$D/support.json"
node "$R/verify.cjs" "$D"
python3 "$R/summary.py" "$D"
python3 "$R/atlas.py" "$D"
for x in results.json summary.json atlas.pdf
do
  cmp "$R/$x" "$D/$x"
done
pdftoppm -scale-to 950 -png "$D/atlas.pdf" "$D/page"
git diff --exit-code bc2e718 -- js tests index.html .github package.json
```

## Структура результатов

- [registry.json](registry.json) фиксирует ожидаемые хеши шести полных реестров. Файлы SEED-registry.json в D содержат все свидетели пересечений, ID частей и профили. Для произвольной клетки i прочитать cells[i], для каждого [j,w] взять pieces[j] и profiles[pieces[j][1]]. Полигон восстанавливается из native.generate из G. Выборочная трасса для якорей приведена в examples.
- [results.json](results.json) содержит шесть строк. publication — новое измерение среза G. controls — локальные замены реальных столбов, порядок ролей и поворот. normal — проверяемая категориальная гипотеза. В segments записаны типы граней, покомпонентные средние обеих сторон и хеш. В trials порядок oceanic, continental, mixed. fixed — классы, для которых измерение собственного отпечатка подтверждает исходный класс. При отсутствии единственного решения ranks.peak остаётся null. Варианты center и aperture вычисляются независимо. final относится к отбору впадин.
- low/high — крайние трактовки перехода, swapped — инверсия стороны при равном классе, column и crystalline — две гипотезы участия осадков. stats хранит отклонения от базовой условной ветви. alternative сравнивает непосредственно два расчёта по столбам. layer относится к базовой ветви после воды до абразии. В SEED-local.json в D — поля атласа, кинематические владельцы и пары прилегающих клеток с проекционным весом в порядке segments.
- [operators.cjs](operators.cjs) и [response.cjs](response.cjs) временно инструментируют точные места в загрузчике Node. Несовпадение ожидаемых мест останавливает запуск. Выполнять как отдельный процесс. Приложение и CI не импортируют стенд.
