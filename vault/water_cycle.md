# 06-A2-L · причинный водный цикл

**Активный Goal:** [баланс воздуха и холодные запасы](../docs/context/06_A2_L_AIR_BALANCE_GOAL.md). Начать с `docs/context/review/water-cycle/convergence.py`.

[[00_INDEX]] · [[climate]] · [[procedural]] · [[phase2]]
[Цель](../docs/context/06_A2_L_WATER_CYCLE_GOAL.md) · [Результат](../docs/context/FOUNDATION_WATER_CYCLE.md) · [Повтор](../docs/context/review/water-cycle/README.md)

## Прямые входы

- `docs/context/review/water-cycle/transport.py` · Flow.advance(q,dt) возвращает остаток пара на площадь и вынос за границу. Ограничение шага в Flow.limit.
- `docs/context/review/water-cycle/thermo.py` · Column(z,thermal,summer,speed) задаёт профиль, вместимость и обмен. air возвращает пар, испарение, осадки и вынос.
- `docs/context/review/water-cycle/cycle.py` · State.initial(water), clone и check. season(state,grid,col) изменяет пять запасов, возвращает потоки и невязку.
- `docs/context/review/water-cycle/worlds.py` · model(src,index) собирает входы L. allocate делит площадь, simulate сохраняет 12 состояний по хешам и проекцию третьего года.
- `docs/context/review/water-cycle/integrate.cjs` · bind проверяет итоговую поверхность и ветер, передаёт поля в [[code/js/worldgen/macro/climate-envelope-generator]]. Только отдельный процесс Node.
- `docs/context/review/water-cycle/report.py` · compare(src,tmp,i) сверяет климат, сток, статусы и профили Phase 2. Журнал в [integration.json](../docs/context/review/water-cycle/evidence/integration.json).

## Контроли и границы

- `bash docs/context/review/water-cycle/check.sh` без параметров проверяет B, C, D и ключи. Для интеграции нужны каталоги L и временных данных.
- `docs/context/review/water-cycle/stability.py` · run сравнивает половинный шаг, шов X и холодный спрос.
- `docs/context/review/water-cycle/convergence.py` · probe отделяет сходимость заданного ветра от охлаждения. Следующая точка проверки после решения о направлении.
- [Запасы](../docs/context/review/water-cycle/water.png) · [Безразмерные потребители](../docs/context/review/water-cycle/projection.png) · [Физические допущения](../docs/context/review/water-cycle/SCALE.md).
- Сохранять независимые потоки и W. Не суммировать признаки O/C/M. Не применять дополнительную тень. Не делать вывод о биомах из отношения осадков к спросу.
- Causal Streams и C3 не включают лабораторный цикл. Шов X не принят. Полная атмосфера E и Phase 3 вне задачи.
