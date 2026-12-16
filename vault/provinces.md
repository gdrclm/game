# 06-A2-K · наследование геологических тел

**Активная цель:** [06-A2-L](../docs/context/06_A2_L_GOAL.md) — прямое процедурное происхождение; прежние операции реконструкции ниже архивные.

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

## K4 · первичные свидетельства

- [Результат](../docs/context/FOUNDATION_PROVINCE_PRIMARY_EVIDENCE.md) · [реестр](../docs/context/review/provinces/primary-observations.json). Возраст и геопривязка проверены на стороне 28. Для 7 и 26 не хватило ID проб и координат. Goal выполнен, K4 частичный.
- В `docs/context/review/provinces/` функция `primary-evidence.py::geolocate(folder)` привязывает координаты к полигону и профилю. `citation_paths(folder)` проверяет хеши и ссылки. `primary-checks.py` проверяет подмены, дубли и пограничный образец.
- [Точка продолжения](../docs/context/NEXT_ENGINEERING_MILESTONE.md) · при доступе к Kröner и Sassi (1996) сопоставить ID и координаты Mora / Qabri Bahar с пятью строками в `primary-reported.tsv`.
