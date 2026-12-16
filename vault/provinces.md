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
Для сверки девяти сборок используй `checkpoint.py` и `checkpoint.json`. Для продолжения K4 открой `audit.json` → `reciprocal` и источники записей 7 и 28 по [плану](../docs/context/NEXT_ENGINEERING_MILESTONE.md).
