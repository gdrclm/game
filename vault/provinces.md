# 06-A2-K · наследование геологических тел

[[geology]] · [[macro]] · [[00_INDEX]]

Этап и следующая операция — `docs/context/06_A2_K_PROGRESS_LOG.md`.
Исследовательские файлы лежат в `docs/context/review/provinces/`.
Порядок запуска и зависимости — `docs/context/review/provinces/README.md`.

- `transfer.py` · `build(D, i, stream)` открывает закреплённые профили и создаёт реестры J, pairs, null. В `transfer` проверяются целые участки, общие грани и перестановка без потери материала.
- `links.py` · `check(D, stream, seed)` проверяет происхождение пары и отказы при подменах.
- `lab.cjs` · режим pre пересчитывает контакт и водную нагрузку. full вызывает закрытую сборку J, `fine.py` и `observe.cjs`. При ошибке сверить загрузку checks для своего seed и реестр.
- `study.py` · `study(i, stream)` сводит изменения поверхности, `regional` ищет фактические вклады в острова.
- `verify.py` проверяет комплект результатов и их исходные связи.
- `atlas.py` строит атлас, `preview.py` проверяет границы страниц и собирает листы визуальной проверки.

Для изменения геологической гипотезы начни с `docs/context/FOUNDATION_INHERITED_GEOLOGICAL_PROVINCES.md`. Смежность современной карты сама по себе недостаточна для установления общего предшественника.

[Итог K](../docs/context/FOUNDATION_GEOGRAPHIC_CONTINUITY_EXPERIMENT.md) · [28 страниц](../docs/context/review/provinces/atlas.pdf)
Для сверки девяти сборок используй `checkpoint.py` и `checkpoint.json`.

## K4 · проверка реконструкции

- `reconstruction-fetch.sh` загружает четыре источника из `reconstruction-inputs.json`. Для базовых файлов нужен `fetch.sh`.
- `reconstruction.py` · `cells(folder)` восстанавливает целые квадраты 7, 26, 28, 30. `coverage` проверяет границы, `survey(folder, root)` сопоставляет профили и цепочки движения. Результат в `reconstruction.json`. Тесты в `reconstruction_test.py`.
- [Выводы](../docs/context/FOUNDATION_PROVINCE_RECONSTRUCTION.md). Движение 7/28 неотличимо от 26/28 по группам. Ветвь 77021 → 5032 на 550 млн лет задана заранее.
- [Продолжение](../docs/context/NEXT_ENGINEERING_MILESTONE.md) · Johnson, источник [62], координаты и датировки образцов Kröner и Sassi. До независимых свидетельств генерацию не запускать.

## Активное задание Goal

[06-A2-K4 Goal](../docs/context/06_A2_K4_GOAL.md) — независимость первичных датировок, достаточность свидетельств и проверяемая граница исследования. K5–K10 не повторять без причины.
