# Повторение 06-A2-I

[Отчёт](../../FOUNDATION_SEGMENTED_TECTONIC_VOLCANIC_SOURCES.md) · [Контракт](CONTRACT.md) · [План](PLAN.md) · [Атлас](atlas.pdf) · [Контроли](checks.json) · [Сводка](summary.json)

Linux, Node 22.23.5, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, Shapely 2.1.2 / GEOS 3.13.1, Matplotlib 3.10.8, DejaVu Sans. Рабочий каталог — корень ветки. Использовать Bash, обычный режим assert, отдельные процессы. Для локальных архивов UCSD задать A и пропустить цикл загрузки. Контрольные суммы исходных архивов проверяет загрузчик D. Скрипты не обращаются к сетевым сервисам генерации.

```bash
set -eu
D=$(mktemp -d)
A="$D"
H=docs/context/review/local-material
B=docs/context/review/bounded
R=docs/context/review/segmented
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
for f in crust1.0.tar.gz crust1.0-addon.tar.gz
do
  curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$A/$f"
done
python3 "$H/registry.py" "$A" "$D"
cmp "$H/registry.json" "$D/registry.json"
node "$B/current.cjs" "$D"
node "$B/support.cjs" "$D"
node "$H/verify.cjs" "$D"
python3 "$H/summary.py" "$D"
cmp "$H/results.json" "$D/results.json"
cmp "$H/summary.json" "$D/summary.json"
bash "$R/run.sh" "$D" "$A"
for file in "$R"/*.json "$R"/*.json.gz "$R"/atlas.pdf
do
  cmp "$file" "$D/i/${file##*/}"
done
pdftoppm -scale-to 950 -png "$D/i/atlas.pdf" "$D/i/page"
git diff --exit-code bc2e718 -- js tests index.html .github package.json
```

## Границы и чтение

- `check.cjs` фиксирует проверки до запуска оркестратора. В `checks.json` поле changed означает смену знака относительно первой нагруженной поверхности I. full меняет только столб для механики, upper только предел каймы в пробах, joint оба. noHot и noArcs выключают соответствующий канал. Вторая ветвь пересчитывает кандидатов без влияния дуг. Вмешательство waterPlus проверяет монотонность на том же свободном ложе.
- `world.cjs … grid` определяет область регионального процесса до допуска. `project.py` измеряет её на исходных полигонах. `world.cjs` повторяет вход и сверяет границы и источник до финального расчёта. Совпадающие проекции при повторном прогоне можно переиспользовать, проверяются хеши. `audit.cjs` читает записи с диска в свежем процессе и сверяет физические ссылки, ранжирование, проходы и общие узлы.
- `<seed>.json.gz` содержит JSON. Ключ root ведёт к внешнему реестру H через registry. rows содержат кинематику, parts — участок и его faces с индексами двух клеток, длиной, разностью плавучести в км аналога. Через cells → pieces → profiles восстанавливаются владельцы, траектории, пары толщины и массы, в том числе нули. arcs ссылаются на segment. eligible и selected относятся к впадинам. Для каждой пробы ledger сохраняет площадь, material, оба предельных ответа o и d, фактический c и score. Только prepared получает порядковые ссылки. winner и chain показывают победителя и реальный след.
- `<seed>-result.json` содержит уровни, ошибки, контрольные суммы, причины отказа, результаты импорта и измерения допуска. В regional хранятся хеши пересечений, двоичных массивов и случаи повторной проверки площади. В `<seed>-islands.json` каждая строка задаёт ID, площадь в дочерних клетках, механизм, среднюю долю ядра и перехода по пересечениям. Ячейки с краю области не становятся островными телами. `summary.json` хранит морфологию прежнего измерителя и попарные сопоставления. Большие рабочие растры, архивы UCSD и временные пакеты в git не включены.
- Самостоятельный запуск одного индекса после получения checks.json возможен командами из тела цикла run.sh. Другие входы требуют самостоятельного закрепления источников. Это изолированный эксперимент с шестью входами, без нового канонического API и без автоматического выбора мира.
