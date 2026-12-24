# 06-A2-L / M · причинный водный цикл

[Столбы и ветер](../docs/context/review/phase2-lab/CHECKPOINT.md) · `docs/context/review/phase2-lab/forcing.py:support` проверяет предел конвекции и поток на каждой грани без шага водного цикла. Не смешивать постоянный ветер, массовый расход и погоду.

[Водосбор → Phase 2](../docs/context/review/atlas5/SUPPLY.md) · `supply5.py:hydrology` привязывает расход только у выхода. `verify_supply5.py:check_links` проверяет реальные устья и области по адресам. Потребитель в [[phase2]].

[Граница наблюдения](../docs/context/review/atlas5/TRANSFER.md) · `reach5.py:time_counts` исключает из выводов о новой подпитке первый шаг. `replay5.py:recover` перепроверяет записанные файлы после остановки. Морская связь в [[transport]].

В Atlas-5 · `ledger5.py:Recession` и `Ledger.record` измеряют избыток над местным начальным запасом. `replay5.py:replay` проверяет совпадение файлов. `reach5.py:observe` требует одновременного прохода к источнику. [Ограничения](../docs/context/review/atlas5/TRANSFER.md).

В `docs/context/review/atlas5/` использовать `run5.py:prepare` и `run` для полного опыта. `seasons5.py:advance` различает конечные запасы, экстремумы и интегралы. `fold5.py:test` проверяет независимость от группировки шагов. [Измерения](../docs/context/review/atlas5/CHECKPOINT.md).

[Совместная сверка](../docs/context/review/atlas4/README.md) · `docs/context/review/atlas4/check.sh`, `verify4.py:verify` и `atlas4.py:render`. [План следующего опыта](../docs/context/review/atlas5/PLAN.md).

Физический доступ к потоку и озеру измеряет `docs/context/review/atlas4/fresh4.py`, границы водосбора — `terrain4.py` и `curved4.py:lambert`. Проверки потока и интерпретации в [[phase2]].

[Atlas-4](../docs/context/review/atlas4/CHECKPOINT.md) · `docs/context/review/atlas4/simulation.py:run` получает проверенные источники [[geology]] без старого мира. `hydro4.py:integrate` связывает девять запасов, Basins и [[climate]]. `proof4.py:prove` сверяет подписи, события и поток W. `roundoff.py:compare` воспроизводит отказ сумм тепла. [Пределы измерений](../docs/context/review/atlas4/ATMOSPHERE.md).

21 декабря 2026 · AUTHOR: Paths остаётся двухмерной пошаговой игрой на регулярной изометрической клеточной сетке. Сферическая топология относится только к физическому макромиру WorldGen; не менять игровой рендер, камеру, сетку, спрайты или механики. Региональный и локальный handoff должен сохранять причинные свойства макромира и преобразовывать их в существующие 2D-контракты.

21 декабря 2026 · AUTHOR: утверждены пять направлений Atlas-3 в едином экспериментальном Goal: сферическое происхождение предков с сохранением наследования, физическая идентичность гор и островов, ограниченная влажная конвекция и достаточность климата, стратегическая сеть, причинная интерпретация пяти игровых оценок. Внедрение не утверждено. [Активный Goal](../docs/context/06_A2_M_ATLAS_3_GOAL.md).

[Atlas-3 · совместный результат](../docs/context/FOUNDATION_ATLAS_3.md) · [команды](../docs/context/review/atlas3/README.md) · [карты](../docs/context/review/atlas3/atlas.pdf). Строгий вход закрыт.
- `docs/context/review/atlas3/check.sh` · общий повтор. В этом каталоге `world.py` связывает [[geology]], [[climate]] и прежние Basins.route. `links.py` проверяет сеть, `intake.py` — [[phase2]]. `contrast.py` сравнивает корни.
- [Контроль Atlas-2](../docs/context/FOUNDATION_ATLAS_2.md) · `docs/context/review/atlas2/check.sh` и `basin.py`. [Решения и границы опытов](../docs/context/AUTHOR_REVIEW_QUEUE.md).

20 декабря 2026 · AUTHOR: утверждены все четыре направления доработки Atlas-2 в одном Goal: планетарная геология, гидрология впадин, уточнение климата, причинные потребители и стратегические маршруты. Atlas-1 сохраняется как контроль. [Активный Goal](../docs/context/06_A2_M_ATLAS_2_GOAL.md). Внедрение не утверждено.

20 декабря 2026 · AUTHOR: выполнить все три утверждённых направления C/B/B в одном экспериментальном проходе 06-A2-M. Не ждать окончательной приёмки отдельного направления для начала остальных. Получить совместную экспериментальную версию, остаточные дефекты и калибровку перенести на следующую итерацию. Не отменяет материальный баланс, честность результатов и запрет на внедрение. [Goal](../docs/context/06_A2_M_PLANETARY_PRECIPITATION_GOAL.md).

[Первый опыт 06-A2-M](../docs/context/FOUNDATION_PLANETARY_PRECIPITATION.md) завершён. [Атлас](../docs/context/review/planetary/atlas.pdf) · [версия и команды](../docs/context/review/planetary/README.md). Внедрение открыто.

## Планета M

- `docs/context/review/planetary/check.sh` · общий запуск четырёх корней. Пути ниже относительно этой папки.
- `sphere.py` · Planet, project, drainage и Flow.advance. `geography.py` · measure сверяет связность и проходы.
- `cloud.py` · Transfer.advance и integrate наследуют взвесь и падающие частицы. `ablation.py` · один день на первом входе.
- `planet_run.py` · inputs и run. `bind.py` связывает расчёт с `consumers.py` и `consumers.cjs` до [[phase2]].
- `compare.py`, `storage.py`, `atlas.py` · сверка, холод и карты. [Ограничения](../docs/context/AUTHOR_REVIEW_QUEUE.md) включают происхождение плит и замкнутые впадины.

[Вертикальный обмен A–D](../docs/context/FOUNDATION_VERTICAL_EXCHANGE.md) проверен на четырёх входах L. [Запуск](../docs/context/review/vertical-exchange/README.md) · [решения до внедрения](../docs/context/AUTHOR_REVIEW_QUEUE.md). Основная версия неизменна.

## Два слоя и физические наблюдения

- Каталог `docs/context/review/vertical-exchange/`. Быстрые тесты — `bash docs/context/review/vertical-exchange/check.sh`.
- `pin.py` · section восстанавливает поперечник 2027808484. `local.py` · measured сравнивает времена на фиксированном потоке.
- `vertical.py` · lower_fraction делит вместимость. Exchange.advance переносит два запаса пара. integrate наследует шесть запасов.
- `topology.py` · inspect проверяет грани, дренаж и морские пути. Шов X остаётся опытом.
- `worlds_lab.py` · run считает 12 сезонов. `publish.py` выпускает проверенные байты. `check_seasons.py` сверяет повтор.
- `interface.cjs` · validate, aggregate и inputs разделяют 12 полей, пропуски и покрытие. [Семантика](../docs/context/review/vertical-exchange/C.md).
- `handoff.cjs` · coverage и attach доставляют наблюдения к вызовам [[phase2]]. `audit.py` проверяет прежние пакеты. Новых игровых баллов нет.

[Баланс воздуха](../docs/context/FOUNDATION_AIR_BALANCE.md) проверен изолированно. [Команды](../docs/context/review/air-balance/README.md) · [Карты](../docs/context/review/air-balance/rain.png).

## Согласованный перенос и холод

- `docs/context/review/air-balance/carrier.py` · moving проверяет переменный слой. project возвращает согласованные потоки, columns задаёт опорную массу, cold возвращает отношение и маску.
- `docs/context/review/air-balance/controls.py` · slab, plane, ridge и storage проверяют границы применимости. Быстрый запуск — `bash docs/context/review/air-balance/check.sh`.
- `docs/context/review/air-balance/experiment.py` · run считает четыре режима. [Диагностика](../docs/context/review/air-balance/diagnose.py) измеряет внутренние пики.
- `docs/context/review/air-balance/partial.cjs` меняет два поля только при положительном спросе. [Сопоставление](../docs/context/review/air-balance/compare.py) проверяет передачу до [[phase2]].
- Снег не является доступной жидкостью. Рост запаса при конечном времени обмена сохраняется.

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
- `docs/context/review/water-cycle/convergence.py` · probe отделяет сходимость заданного ветра от охлаждения. Сохранён как отрицательный контроль.
- [Запасы](../docs/context/review/water-cycle/water.png) · [Безразмерные потребители](../docs/context/review/water-cycle/projection.png) · [Физические допущения](../docs/context/review/water-cycle/SCALE.md).
- Сохранять независимые потоки и W. Не суммировать признаки O/C/M. Не применять дополнительную тень. Не делать вывод о биомах из отношения осадков к спросу.
- Causal Streams и C3 не включают лабораторный цикл. Шов X не принят. Полная атмосфера E и Phase 3 вне задачи.
