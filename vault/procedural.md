# 06-A2-L · процедурное происхождение

[[00_INDEX]] · [[provinces]] · [[geology]] · [[macro]] · [[climate]] · [[phase2]]

[Задание](../docs/context/06_A2_L_GOAL.md) · [Результаты](../docs/context/FOUNDATION_PROCEDURAL_ANCESTRY.md) · [Атлас](../docs/context/review/procedural/atlas.pdf)

Эксперимент изолирован. В игре остаётся Causal Streams. C3 историческая.

## Откуда берутся тела

Все пути ниже от корня репозитория.

- `docs/context/review/procedural/precursor.py` · calibrate(folder) читает два архива UCSD, возвращает длину корреляции и обезличенные библиотеки слоёв.
- Там же generate(folder,i) создаёт родительские цепи, совместные профили и перестановку полуклеток. build(folder,i) пишет реестры для base и slip.
- `docs/context/review/procedural/verify.py` · verify(folder,index) проверяет цепи, связность, кратность переноса и запасы каждого источника.
- `docs/context/review/procedural/fragments.py` · replay(folder,i,entry,pools) изменяет свойство одного разделённого источника и восстанавливает его.
- `docs/context/review/procedural/check.py` · повторяет исходные массивы на четырёх корнях и пятом контроле происхождения.

## От геологии до Phase 2

- `docs/context/review/procedural/lab.cjs` · каталог, индекс, pre или full. Привязывает реестр к операторам [[provinces]].
- `docs/context/review/procedural/fine.py` · пересечение полуклеток с двойной сеткой через project из `docs/context/review/segmented/project.py`.
- `docs/context/review/procedural/axis.cjs` · меняет только environmentalVolatility при прежних подсеменах.
- `docs/context/review/procedural/observe.cjs` · в контексте сборки пишет климат, сток, свидетельство импорта и экспортированную Phase 2.
- `docs/context/review/procedural/results.py` · full, compare и summary собирают результаты, включая отказы и новые ID.
- `docs/context/review/procedural/atlas.py` · шесть листов из фактических полей. [Команды запуска](../docs/context/review/procedural/README.md).

## Следующая операция

Для измерения дальности влаги открыть [[code/js/worldgen/macro/climate-envelope-generator]].
В `js/worldgen/macro/climate-envelope-generator.js` нужны materializeHumidityTransportFields и materializeRainShadowEffect.
Сопоставить четыре реальные пробы, источники и затенение на фиксированных полях. Коэффициенты не подбирать.

[Активный Goal: диагностика переноса влаги](../docs/context/06_A2_L_HUMIDITY_GOAL.md).
