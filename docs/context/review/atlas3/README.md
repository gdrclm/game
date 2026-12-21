# WorldGen · worldgen-v1-06a2m-atlas-3

[Задание](../../06_A2_M_ATLAS_3_GOAL.md) · [Протокол до измерений](PLAN.md) · [Отчёт](../../FOUNDATION_ATLAS_3.md) · [Атлас](atlas.pdf) · [Сводка](evidence/comparison.json)

Явный стенд Linux. В игре версии нет. Тот же [стек и подготовка L](../atlas2/README.md) с Node 22.23.5, Python 3.12.14 без оптимизации, NumPy 2.3.5, SciPy 1.17.0, Matplotlib 3.10.8, Shapely 2.1.2, pyshp 2.3.1, cc с C99 и DejaVu Sans. Сравнение байтов требует одинакового окружения. Временный каталог должен позволять загрузку общей библиотеки. Запуск из корня репозитория.

~~~bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
R=docs/context/review
H=$R/atlas3
bash "$H/check.sh"                 # малые проверки
# Если D, T и U сохранены после Atlas-2, вместо подготовки запустить
# bash "$R/atlas2/check.sh" "$D" "$T" "$U" verify
D=$(mktemp -d)
T=$(mktemp -d)
U=$(mktemp -d)
for f in crust1.0.tar.gz crust1.0-addon.tar.gz; do
    curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$D/$f"
done
bash "$R/procedural/rebuild.sh" "$D" pre
for i in 0 1 2 3; do node "$R/procedural/lab.cjs" "$D/causal-slip" "$i" full; done
bash "$R/atlas2/check.sh" "$D" "$T" "$U" full
X=$(mktemp -d)
bash "$H/check.sh" "$D" "$T" "$U" "$X" full
# При наличии четырёх каталогов без повторного интегрирования
bash "$H/check.sh" "$D" "$T" "$U" "$X" verify
~~~

[check.sh](check.sh) не пишет в дерево контроля. В full запускаются четыре joint и четыре repeat по 12 сезонов. Только на первом корне выполняются off, half, warmFall и wind. В verify заново вычисляются источник, абляции, сеть и передачи обоих повторов, инверсия объёмов, [сравнение](contrast.py) и [PDF](pages.py). Повтор проверяется по шести файлам на мир. Версия и хеш состояния не позволяют выдавать такие данные за игровой пакет.

* [Происхождение](heritage.py) → [проверки](ancestors.py) → [бюджеты и контрасты](evidence/ancestors.json).
* [Сезонный расчёт](world.py) → [конвекция](convective.py) → [контроли](experiments.py) → [опыты](evidence/experiments.json) и [каскады](evidence/basins.json).
* [Опоры](identity.py) → [графы](links.py) → [контроль цены](evidence/contract.json).
* [Целостность](intake.py) → [событийная шкала](episodes.py) → [области](regions.cjs) → [интерпретация](observations.cjs) → [вызовы владельцев](observations.owners.cjs) → [отрицательные контроли](evidence/test.json).

В [evidence](evidence) для каждого корня сохранены сезонный журнал, -links.json с разделениями, графами и разрезами, -owners.json с прохождением данных и ошибками входа, -events.npz с масками активности каждого шага третьего года. Формат событий — исходные 32 768 бит и 4 × steps строк той же длины, порядок np.packbits по умолчанию. Полные пространственные поля и маски маршрутов воспроизводятся в X. [Показатели времени и памяти](evidence/runtime.txt) зависят от нагрузки и не входят в подпись.

[Методика и ограничения](METHODS.md) · [Назначение игровых каналов](INTERPRETATION.md)
