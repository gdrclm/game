# Повторение 06-A2-F

[Отчёт](../../FOUNDATION_COMPOSITE_GEOLOGICAL_BODIES.md) · [План](PLAN.md) · [Контракт](CONTRACT.md) · [Сводка](summary.json) · [Атлас](atlas.pdf)

Из корня репозитория в Bash. Проверено на Linux, Python 3.12 с включёнными assert, NumPy 2.3.5, SciPy 1.17.0, Shapely 2.1.2 с GEOS 3.13.1, Matplotlib 3.10.8, DejaVu Sans и Node 22.23.5. Использовать отдельную среду Python. Отличия геометрической библиотеки, арифметики или шрифтов могут изменить хеши.

```bash
set -eu
R=docs/context/review/composite
D=$(mktemp -d)
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg
cp "$R"/{survey,templates,transects}.json "$D/"
python3 "$R/check.py" "$D" "$(command -v node)"
python3 "$R/analysis.py" "$D"
python3 "$R/atlas.py" "$D"
for x in results.json summary.json atlas.pdf
do
  cmp "$R/$x" "$D/$x"
done
pdftoppm -scale-to 950 -png "$D/atlas.pdf" "$D/page"
```

Пересчёт наблюдений из архивов UCSD при тех же R и D. Для полного независимого повтора выполнить эту часть перед check.py вместо копирования трёх JSON. Архивы открываются без распаковки на диск. Проверяются SHA-256 из [закреплённого журнала](../earth/ledger.json).

```bash
base=https://igppweb.ucsd.edu/~gabi/crust1
for f in crust1.0.tar.gz crust1.0-addon.tar.gz
do
  curl -fsSL "$base/$f" -o "$D/$f"
done
python3 "$R/survey.py" "$D" "$D"
for x in survey.json templates.json transects.json
do
  cmp "$R/$x" "$D/$x"
done
```

## Структура журнала

- [survey.py](survey.py) строит [статистики и разложение 144 пар](survey.json), [разрезы](transects.json) и [геометрию](templates.json). Индекс исходной клетки равен 360 × ряд + столбец, с нуля от северо-запада. В cells после типа следуют столбцы survey.columns. Величины T в км, ρ в г/см³, m в 10⁶ кг/м². В статистиках тройки дают P05, медиану и P95. В templates координаты boxes и regions в L до поворота. profile соответствует нумерации ledger.states с нуля.
- [model.py](model.py) разделяет сборку, выбор целых разрезов, изменение вещества и проекцию. [check.py](check.py) использует неизменённые [мост](../bodies/bridge.cjs) и [проектор](../bodies/bodies.py). [results.json](results.json) хранит поля origins, active, excluded, budgets, grids и water по каждому seed. У active есть ID, индекс, направление и фон. Ключ для соединения с разрезами состоит из origins.sample, cell и face. claims в assemble сохраняют также альтернативные заявки. Для проверки конкретной клетки функция projection возвращает исходные тройки witnesses и разреженную матрицу долей частей. Временный SEED.json хранит проекты столбов T и ρ в порядке строк для каждого вызова воды.
- В budgets и active пары означают T и m. stock, exportA1, availableRock, availableSed, rawRock, rawSed и error интегрированы по площади в L². donor и receiver нормированы на единицу площади. Реестр active относится к XS. У S приёмник сохраняет собственную подложку. При нулевом действии область остаётся разметкой. В grids поле interfaces считает рёбра смены преобладающего происхождения между A1 и остальными. У осадков своя запись происхождения. Они не меняют ID основания.
- [analysis.py](analysis.py) сопоставляет массу на фактической площади с верхней границей бюджета одной клетки. [summary.json](summary.json) содержит результаты и абсолютные либо относительные ошибки по [описанию](../../FOUNDATION_COMPOSITE_GEOLOGICAL_BODIES.md). [atlas.py](atlas.py) проверяет хеш разбиения перед отрисовкой исходных полигонов и считывает численные поля из локального повтора. У карт разности симметричная логарифмическая шкала с линейным интервалом ±0,1 км только для отображения.
