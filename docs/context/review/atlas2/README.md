# WorldGen · worldgen-v1-06a2m-atlas-2

[Цель](../../06_A2_M_ATLAS_2_GOAL.md) · [План](PLAN.md) · [Отчёт](../../FOUNDATION_ATLAS_2.md) · [Карты](atlas.pdf) · [Сводка](evidence/comparison.json)

Явная лабораторная точка входа [check.sh](check.sh). Регистрации в игре нет. Команды для Linux из корня ветки. Node 22.23.5, Python 3.12.14 с включёнными assert, cc с C99, NumPy 2.3.5, SciPy 1.17.0, Matplotlib 3.10.8, Shapely 2.1.2, pyshp 2.3.1. Для байтового сравнения PDF нужны те же библиотеки и шрифт DejaVu Sans. Папка временной компиляции должна разрешать загрузку общей библиотеки. В разных процессах использовать разные T и U.

~~~bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
B=docs/context/review/atlas2
L=docs/context/review/procedural
# Синтетика и архивные контракты без L
bash "$B/check.sh"

# Подготовка D по неизменённому протоколу Atlas-1. Пропустить при наличии D.
D=$(mktemp -d)
for f in crust1.0.tar.gz crust1.0-addon.tar.gz; do
    curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$D/$f"
done
bash "$L/rebuild.sh" "$D" pre
for i in 0 1 2 3; do node "$L/lab.cjs" "$D/causal-slip" "$i" full; done
T=$(mktemp -d)
U=$(mktemp -d)
bash "$B/check.sh" "$D" "$T" "$U" full
# При наличии всех трёх каталогов без повторного интегрирования
bash "$B/check.sh" "$D" "$T" "$U" verify
~~~

Полная сборка создаёт в T только контрольный профиль и четыре запуска planet неизменённого [Atlas-1](../planetary/README.md). Исторические журналы не переписываются. В U остаются отдельный контроль оси L, четыре joint и четыре repeat, а также half, closed, wind, warmFall для индекса 0. [Сезонный расчёт](joint.py) сохраняет девять резервуаров в интегральных бюджетах и передаёт поля четырёх сезонов третьего года, высоты, региональные опоры и идентичность источников двум потребителям. Уровень воды решается до первого шага. Состояние наследуется без годовой переинициализации. Содержимое npz — измерения, не сохранение игры и не полное состояние для рестарта с середины сезона.

В режиме verify исходные запасы и плиты, атмосферные контроли, физика впадин, старые и новые маршруты, потребители, [сравнение](comparison.py) и [PDF](figures.py) проверяются заново. В обоих режимах три типа JSON в [evidence](evidence) должны совпасть с архивом по каждому корню. Файлы с номером содержат сезонные бюджеты, -strategy — физические опоры, маршруты и закрытия, -owners — записи наблюдений, контрольные суммы и ошибки строгого входа. Для полноразмерных массивов сравниваются байты независимых повторов на том же стенде. [Время и память](evidence/runtime.txt) зависят от параллельной нагрузки, поэтому не являются эталонной подписью.

- [Геология](GEOLOGY.md) · [родители, материальные бюджеты и вмешательства](geology.json) · [контроль оси](axis_check.json).
- [Впадины](BASIN.md) · [локальные тесты](basin.json) · [инверсия уровней](basin_joint.json).
- [Климат](WEATHER.md) · [поперечник](weather.json) · [разрешение](band.json).
- [Потребители](OBSERVATIONS.md) · [каналы и целостность](observations.test.json) · [география](STRATEGY.md) · [контроли путей](strategy_check.json).
