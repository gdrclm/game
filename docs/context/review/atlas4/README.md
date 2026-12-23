# WorldGen · worldgen-v1-06a2m-atlas-4

[Задание](../../06_A2_M_ATLAS_4_GOAL.md) · [План](PLAN.md) · [Отчёт](../../FOUNDATION_ATLAS_4.md) · [Атлас](atlas.pdf) · [Контрольная точка](CHECKPOINT.md) · [Сводка](evidence/verified.json)

Стенд запускается отдельно от клиента. Данные прежнего мира участвуют только в сопоставлении и явных контрфактуалах. Поиск подходящего seed выключен. Строгий запуск на неполной опытной сборке должен зарегистрировать отказ. Все команды из корня ветки worldgen/v1-foundation-closure.

## Окружение

Linux, Node 22.23.5, Python 3.12.14 без оптимизации, NumPy 2.3.5, SciPy 1.17.0, Matplotlib 3.10.8, Shapely 2.1.2, pyshp 2.3.1, cc и c++ с загрузкой библиотек из TMPDIR, DejaVu Sans. Для побайтовой сверки использовать те же версии и число потоков. Источник CRUST1 и исторические входы подробно описаны в [Atlas-3](../atlas3/README.md). Папки D, X, Y задаются абсолютными путями. Y хранит объёмные промежуточные файлы за пределами репозитория.

~~~bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
unset L_VOLATILITY
R=docs/context/review
F=$R/atlas4
bash "$F/check.sh"                 # малые локальные проверки
~~~

## Подготовка сравнения

При сохранённых D и X пропустить этот блок. Для новой подготовки требуются исходные архивы. Контрольные суммы проверяются при чтении.

~~~bash
D=$(mktemp -d)
X=$(mktemp -d)
for f in crust1.0.tar.gz crust1.0-addon.tar.gz; do
    curl -fsSL "https://igppweb.ucsd.edu/~gabi/crust1/$f" -o "$D/$f"
done
bash "$R/procedural/rebuild.sh" "$D" pre
for i in 0 1 2 3; do node "$R/procedural/lab.cjs" "$D/causal-slip" "$i" full; done
PYTHONPATH="$R/atlas3:$R/atlas2:$R/planetary:$R/vertical-exchange:$R/air-balance:${PYTHONPATH:-}" python "$R/atlas3/world.py" "$D" "$X" joint 0 1 2 3
~~~

## Повтор и контроль

~~~bash
Y=$(mktemp -d)
bash "$F/check.sh" "$D" "$X" "$Y" full
# При наличии всех промежуточных файлов достаточно следующей проверки
bash "$F/check.sh" "$D" "$X" "$Y" verify
python "$F/atlas4.py" "$X" "$Y" "$Y/atlas4.pdf"
~~~

Full последовательно запускает подготовку и все сохранившиеся опыты, включая три года наблюдений и отдельный повтор. Требуется пустой каталог. Verify открывает результаты, сверяет географию и физические подписи, исходные и изменённые состояния, восстанавливает календарные окна, проверяет транспорт, детальную поверхность и публичных потребителей. Подробные команды для отдельных этапов и неизменяемые входы в [журнале](CHECKPOINT.md). В старой раскладке с исходной пробой до коррекции суммирования перенести её четыре комплекта из raw/joint в raw. При новом запуске simulation.py raw создаёт нужную раскладку сразу.

## Отдельный вход

~~~bash
out=$(mktemp -d)
seed=2027808484
python "$F/simulation.py" "$D" "$out" "$X" joint "$seed"
python "$F/simulation.py" "$D" "$out" "$X" repeat "$seed"
python "$F/proof4.py" "$D" "$out" "$seed"
python "$F/survey4.py" "$D" "$out" "$seed"
python "$F/extent4.py" "$out" "$seed"
python "$F/handoff4.py" "$out" "$seed"
python "$F/assay4.py" "$out" combined "$seed"
~~~

В режиме joint из D нужны только два архива. Каталог X читается в режимах climate и old. Проверка произвольного uint32 возможна для физического источника. Применимость всех последующих частных диагностик за пределами восьми проверенных входов не гарантируется. Если диагностика прекращается, исходный вход и точная причина сохраняются. Результаты не записываются в сохранения игры. Для чтения известных миров используются проверенные адреса и контрольные суммы, а не числовые подстановки.
