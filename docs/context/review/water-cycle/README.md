# Повтор B → C → D

[Постановка](../../06_A2_L_WATER_CYCLE_GOAL.md) · [Фиксация до опыта](PLAN.md) · [Шкала](SCALE.md) · [Журнал](LOG.md) · [Результаты](../../FOUNDATION_WATER_CYCLE.md)

Из корня репозитория в [среде L](../procedural/README.md) с включёнными assert. Для быстрых тестов достаточно Bash, Python с NumPy, Node и репозитория. Все пять таблиц давления и температуры уже включены в [profiles.json](profiles.json). Быстрая проверка B/C/D и ключей Phase 0 без пересборки миров занимает несколько секунд.

```bash
W=docs/context/review/water-cycle
bash "$W/check.sh"
```

При желании отдельно сверить таблицы по исходным файлам AFGL. Изменение байтов у поставщика остановит сверку.

```bash
set -euo pipefail
A=$(mktemp -d)
for f in afglt afglms afglmw afglss afglsw; do
    curl -fsSL "https://raw.githubusercontent.com/ashiklom/libradtran/master/data/atmmod/$f.dat" -o "$A/$f.dat"
done
python "$W/profiles.py" "$A" | cmp - "$W/profiles.json"
```

Для полной проверки нужны четыре результата causal-slip в каталоге D из L, включая исходные временные .bin и .f32. Если они сохранены, пропустить подготовку. Команды при отсутствии D используют [исходные архивы и проверки L](../procedural/rebuild.sh), без повторения K и вмешательств в климат.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
L=docs/context/review/procedural
D=$(mktemp -d)
for f in crust1.0.tar.gz crust1.0-addon.tar.gz; do
    curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$D/$f"
done
bash "$L/rebuild.sh" "$D" pre
for i in {0..3}; do node "$L/lab.cjs" "$D/causal-slip" "$i" full; done
```

Полная ограниченная проверка. Нужен отдельный пустой каталог T. Третий параметр — необязательный корень второго экземпляра D. По умолчанию оба расчёта читают одни входы. В отчётном опыте использованы две ранее независимо подготовленные копии L.

```bash
T=$(mktemp -d)
bash "$W/check.sh" "$D" "$T"
```

[check.sh](check.sh) перечисляет точные команды, включая тест подмены входов, расчёт сезонных состояний, половинный шаг, проверку границ, [строгий пересчёт](integrate.cjs), [сопоставление](report.py), повтор положительных пакетов и [архивный контроль](history.cjs). Проверяются числовые массивы внутри npz, а не время упаковки. В старом каталоге L пакет Phase 2 первого мира может лежать под replay/causal-slip/i. Не подменять им отвергнутые миры. Временные данные остаются в T. Карты создаются там же, шрифты и сжатие могут различаться.

Параметр индекса 0…3 следует порядку [pairs](../procedural/results.json). Команды проверены поэтапно. Сводная оболочка без аргументов проверена отдельно. Повторять весь дорогой расчёт при простой сверке журналов не требуется. Запускать адаптер только в отдельном процессе Node. Лабораторные пакеты не загружать в игру.
