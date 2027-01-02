# Передача Phase 2 в область и ячейку

`root_planning_tests.py:evaluate` сопоставляет [пути и местные интервалы](../docs/context/review/phase2-lab/ROOT_PLANNING.md), `local` проверяет пары участков с тремя общими владельцами. Эти примеры читаются после допуска.

`root_import_receipt.py:delivery` проверяет [точный состав выдачи](../docs/context/review/phase2-lab/ROOT_DELIVERY.md) по ключам импорта. `root_delivery_tests.py:audit` проверяет отказы на смешанных каталогах и подменах.

`root_detail.py:site_units` расшифровывает `water.measured` для родителя. Проверка `root_resource_tests.py:check` сопоставляет [28 полей](../docs/context/review/phase2-lab/ROOT_RESOURCE_READ.md) с календарём. Делить `pathKmTicks` на `paths` можно только при наличии шагов.

`root_detail.py:Detail.wind_scope` даёт отсчёты и область калибровки для каждого уровня, маршруты предсказуемости для климатических записей. [Потребители и пределы](../docs/context/review/phase2-lab/WINDOW_SCOPE.md).

[[phase2]] → [[phase2_cost|Затраты и снимки]] → [[weather_sources]] · [[transport]] · [[macro]]

Сборка Paths только для эксперимента. Все пути ниже относительно
`docs/context/review/phase2-lab/`.

## От корня

- `run_candidate.py:execute` с `--handoff` — география, семь семейств, решение, запись.
- `import_candidate.py:restore` с тем же ключом — независимый расчёт и сравнение до публикации.
- `root_wire.cjs:open` — W, 14 потоков, 87 физических источников, две фазы и исходный профиль.
- `root_open.cjs:check` → `root_projection.cjs:write` → `root_places.cjs:write`.
- Для PIN использовать `places.sha256` из собственного заверенного запуска или строгого повтора.
- Точки входа и [команды](../docs/context/review/phase2-lab/ROOT_DETAIL.md).

## Выборка

- `root_detail.py:Detail(out,pin).region(x,y,width,height,step=0)` возвращает уникальные узлы.
- `Detail.records(type_id)` разрешает индексы Phase 1, давления и ритма в корневую запись.
- `overlapping(step,ticks)` перечисляет совпадения двух частот на едином календаре.
- `root_grid.py:Grid.token,decode,faces` различают карту, физический узел и предка.
- Ширина 2048, высота 1024, рельеф 8×8 или один исходный узел. Площадь хранится отдельно.
- Для береговой пары проверять обе маски. Для пути сверять все сегменты.
- Поля родителя не означают, что каждый его потомок лежит на линии.
- `root_projection.cjs:build` — четыре слоя, 24 оси, адресные каналы, пределы применимости.
- `root_windows.cjs:ledger` — совместное время открытия, ветер на морской части пути.

## Контроли

- `root_grid_tests.py` — размер, швы, порядок часов и отрицательные пробы.
- `root_detail_tests.py` — полный граф, водные маски, профиль, сезон и состояние после чтения.
- `root_iso_tests.py` → `root_iso.cjs` — только аудит реальных функций клиента.
- `root_detail_figure.py` — [карта и время на линии](../docs/context/review/phase2-lab/root-detail.png).
- Статусы [G1–G10](../docs/context/review/phase2-lab/GATES.md). Клиент не входит в физические зависимости.
